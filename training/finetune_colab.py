"""Fine-tune your own small model on the Ikiyando data and on your lessons.

In Google Colab: Runtime > Change runtime type > GPU. Upload this file, data/ikiyando_sft.jsonl.gz and, if you have it,
training.jsonl (Train > Backup > Download training.jsonl). Then run:
    !pip install -q -U transformers peft accelerate
    !python finetune_colab.py

The result is the folder bwiyando-model: a complete model that vLLM can serve, or that you can convert for Ollama.
Measure it with training/evaluate.py before you use it: a small model can learn the words and still reason worse.
The preference pairs in data/ikiyando_dpo.jsonl.gz are for a second round with the DPOTrainer of the trl library.
"""
import glob
import gzip
import json
import random

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE = "Qwen/Qwen2.5-1.5B-Instruct"  # a small open model that fits a free Colab GPU
EPOCHS, BATCH, RATE, MAX_LEN = 1, 4, 2e-4, 768  # use 3 epochs when you train only on a few hundred lessons

tok = AutoTokenizer.from_pretrained(BASE)
gpu = "cuda" if torch.cuda.is_available() else "cpu"
model = AutoModelForCausalLM.from_pretrained(BASE).to(gpu)
model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                                         target_modules=["q_proj", "k_proj", "v_proj", "o_proj"]))
model.print_trainable_parameters()

files = [f for f in glob.glob("*sft.jsonl*") + glob.glob("data/*sft.jsonl*") + glob.glob("training.jsonl*")]
if not files:
    raise SystemExit("Upload ikiyando_sft.jsonl.gz or training.jsonl next to this file first.")
print("Reading", files)
lines = [x for f in files for x in (gzip.open if f.endswith(".gz") else open)(f, "rt", encoding="utf-8") if x.strip()]
data = []
for line in lines:
    m = json.loads(line)["messages"]
    before = tok.apply_chat_template(m[:-1], tokenize=False, add_generation_prompt=True)
    a = tok(before, add_special_tokens=False)["input_ids"]
    b = tok(m[-1]["content"] + tok.eos_token, add_special_tokens=False)["input_ids"]
    # -100 hides the question from the loss: the model learns only to answer.
    data.append(((a + b)[:MAX_LEN], ([-100] * len(a) + b)[:MAX_LEN]))
print(len(data), "examples")

opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=RATE)
model.train()
for epoch in range(EPOCHS):
    random.shuffle(data)
    total = n = 0
    for i in range(0, len(data), BATCH):
        part = data[i:i + BATCH]
        w = max(len(x) for x, _ in part)
        ids = torch.tensor([x + [tok.pad_token_id] * (w - len(x)) for x, _ in part], device=gpu)
        lab = torch.tensor([y + [-100] * (w - len(y)) for _, y in part], device=gpu)
        mask = torch.tensor([[1] * len(x) + [0] * (w - len(x)) for x, _ in part], device=gpu)
        with torch.autocast(gpu, dtype=torch.float16 if gpu == "cuda" else torch.bfloat16):
            loss = model(input_ids=ids, attention_mask=mask, labels=lab).loss
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        opt.zero_grad()
        total, n = total + loss.item(), n + 1
    print(f"epoch {epoch + 1}: loss {total / max(n, 1):.3f}")

model.merge_and_unload().save_pretrained("bwiyando-model")
tok.save_pretrained("bwiyando-model")
print("Saved in bwiyando-model")

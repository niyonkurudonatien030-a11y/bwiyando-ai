# Ikiyando training data for Bwiyando AI

Data version: 827213da1d8cb41a

System prompt:

> You are Bwiyando AI. You speak English, Kinyarwanda, Kirundi and Ikiyando. Ikiyando is scientific Kinyarwanda/Kirundi with the coined vocabulary of Niyonkuru Donatien. Use only APPROVED Ikiyando terms. Never choose a new word yourself: when a concept has no approved term, offer the proposed alternatives (A = ka/ha, I = n/ki/ri, U = ru/mu/bu/ku) and let the author decide. Follow Kinyarwanda grammar: noun-class agreement, the sound rules (igenamajwi) and the naming conventions.

## sft (17,370 records)

Chat examples for supervised fine-tuning: translation (6 directions), approved terms, the coining policy (offer A/I/U, never choose), rule explanations and rule tables, proverbs, sound rules, and error correction (corrupted sentences that the database checker really flags, with the corrected sentence and the reason).

## dpo (4,002 records)

Preference pairs: the chosen answer follows the rules (approved term, correct agreement, sound rules, no English word, no superseded word, never choosing a proposed word); the rejected answer breaks exactly one rule.

## parallel (7,861 records)

Aligned sentences English | Kinyarwanda | Kirundi | Ikiyando. Kirundi lines are drafts unless rn_reviewed is true.

## glossary (739 records)

One record per concept: approved Ikiyando term, plural, noun class, field, everyday Kinyarwanda and Kirundi words, and (with everyday=1) proposed alternatives with roots.

## eval (400 records)

Held-out multiple-choice benchmark (split = test) from the exercise generator with a fixed seed. Do not train on it: use it to measure the model.

## rules (137 records)

The rules themselves as JSON: lessons with example tables, every checker rule (regex pattern, severity, messages), noun-class agreement tables, superseded words and the coining policy with the system prompt.

## Limits

- Kirundi lines are AI drafts unless rn_reviewed is true.
- Template sentences are generated from class tables; some are odd in meaning.
- The eval set is synthetic and shares vocabulary with the training data: it measures whether the model applies the rules.
- No passages of copyrighted books are included.

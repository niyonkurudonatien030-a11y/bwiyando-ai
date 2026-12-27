# Bwiyando AI

A chat assistant like ChatGPT that its owner can train. It answers questions, searches the web, reads articles and
PDFs, reads files you attach, and makes files you can download.

| It can make | How |
|---|---|
| Word, PDF, PowerPoint, Excel | real files with headings, tables and formulas |
| Web pages, code, CSV, JSON, text | web pages run in a live preview |
| Drawings, logos, charts | SVG |
| Music | WAV to play, MIDI for a music editor |
| Whole projects | ZIP |
| Realistic pictures | only when you set `IMAGE_MODEL` (usually paid) |

It cannot make video.

## What thinks inside

The app uses an existing language model through an API key (Google Gemini by default, which has a free tier). Your
training sits on top: every question is compared with your lessons and documents, and the best passages go to the model
with an instruction to follow them. That is why a new lesson works at once.

On Gemini's free tier, Google may use what is typed to improve its products. Tell your visitors not to send secrets.

## 1. Get a key

Sign in at https://aistudio.google.com, choose **Get API key** and copy it. Never put it in a file on GitHub.

## 2. Put it online with Render

1. Unzip the project, open its folder in Termux or a terminal, and push it to a new empty GitHub repository:

       git init
       git add .
       git commit -m "Bwiyando AI"
       git branch -M main
       git remote add origin https://github.com/YOUR-NAME/bwiyando-ai.git
       git push -u origin main

2. On Render choose **New > Blueprint** and pick the repository.
3. Fill in `LLM_API_KEY` and `ADMIN_PASSWORD` (long, and used nowhere else). Leave `DATABASE_URL` empty, or see step 3.

## 3. Keep the training safe

Render's free servers lose their files at every restart. Do one of these:

- Create a free PostgreSQL database (for example at neon.tech) and paste its address into `DATABASE_URL`. Recommended.
- Or use **Train > Backup > Download backup** after each training, and restore it after a restart.

## 4. Train it

Open the site, choose **Owner sign-in**, then **Train**.

- **Teach**: lessons, documents, web pages, and word lists (`English word = Kinyarwanda word`, one per line).
- **Knowledge**: see, test and delete what it knows.
- **Personality**: how it behaves in every answer.
- **Model**: change the language model.
- In a chat: write "Learn that ..." or press the graduation cap under an answer to correct it.

Scanned PDFs hold pictures, not text; run OCR on them first.

## Run it on a computer or in Termux

    pip install -r requirements.txt
    cp .env.example .env        # then write your key and password in .env
    python app.py

Open http://localhost:5000. In Termux use `requirements-termux.txt`; Word, PDF and PowerPoint files then need the online version.

## Settings

All of them are explained in `.env.example`. Useful ones: `ACCESS_CODE` (private site), `DAILY_LIMIT` (messages per
visitor), `TAVILY_API_KEY` (more reliable web search). `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` work with any
service compatible with OpenAI: Groq, OpenRouter, Ollama, or a model you trained.

## Your own model, later

`training/finetune_colab.py` turns your lessons into a small model of your own on a free Colab GPU. Hosting that model
needs more memory than Render's free plan has. Point `LLM_BASE_URL` at wherever you run it.

## Files

`app.py` pages and chat, `llm.py` model connection, `brain.py` training, `tools.py` web and tools, `filemaker.py` files,
`db.py` storage, `static/` the screen. Check everything with `python tests/test_app.py`.

Included libraries: marked (MIT), DOMPurify (Apache-2.0/MPL-2.0), KaTeX (MIT), DejaVu fonts (free licence).

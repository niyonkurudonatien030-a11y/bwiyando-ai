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

It cannot make video from nothing. It can edit an attached video (cut, speed, look, caption, resize, mute), up to 90 seconds.

## Learning
The owner opens **Learning** in the menu (`/static/learn.html`).
- **From you:** teach one pair or many. Used at once, also without a model key.
- **From visitors:** 👍 and 👎 send a question and answer to you, after they confirm. Nothing is used until you approve it. Alike questions are grouped, the most asked first, and an answer is suggested from similar approved ones.
- **From Gemini:** "Draft with Gemini" proposes an answer for you to check. Approved answers are also shown to the model as examples.
- **From ratings:** an approved answer that is mostly rated bad stops being used.
- **Your own model:** "Download my examples" holds only what you wrote yourself (see the model provider's terms before training on its words).
- **Reminders:** the daily, weekly and monthly checklist, a calendar file for your phone, and notifications while the page is open.

This is learning by looking up approved examples. It does not retrain Gemini. Training the weights of your own model still needs `training/finetune_colab.py` and a computer with a GPU.

## Bookshelf
`knowledge/books/` holds the books the assistant can search (`bookshelf.py`), with or without a model key. Add a `.md` file with `## ` headings to add one. The verified programs are in `pie_engine/data/library/` (`artofc.json`, `engineering.json`). Only put a book here if you may share it: this repository and the website are public.

## Working on its own

- **Shows its plan** and ticks off the steps; **Show the work** opens every tool call with what went in and out.
- **Corrections while it works:** type them in the box under the answer.
- **Circuits:** from a netlist, a description or a picture it can draw the schematic, simulate it, show the oscilloscope or Bode plot, check the result against the requirement, and make a PCB, Gerber files and a report (`designer.py`). A pasted netlist is solved even without an AI key. Planning, pictures and descriptions need the AI model.
- **Helpers:** it can hand at most two sub-tasks per answer to a second model conversation (uses more of the model's quota).
- **Teach it without code:** add a `.md` file to `knowledge/manuals/` or `knowledge/theory/`.
- **Self-knowledge:** it reads the manuals; only the signed-in owner can make it read the source code and recent failures.
- **Kiyando accounts and Ingoma songs** are copied into PostgreSQL (when `DATABASE_URL` is set) and restored after a restart.

## The tools inside

Press **Tools** to work by hand, or just ask: the chat uses the same engines and gives you a file with an **Open in ...** button.

| Tool | In the chat | On its own screen |
|---|---|---|
| Engineering calculator | algebra, calculus, ODE, PDE, matrices, statistics, 106 formulas, every step and a check | `/apps/calculator/` |
| Circuit simulator | solves a circuit in words, draws graphs, makes a circuit that opens in the simulator | `/apps/circuit/` |
| Indimi | runs code and shows what it prints | `/apps/indimi/`, 42 languages |
| Inyandiko | opens every Word, Excel, PowerPoint, PDF, CSV and text file from an answer | `/apps/inyandiko/`, edit, calculate, save as Word, Excel or PDF |
| Ifoto Studio | opens every picture and drawing from an answer | `/apps/ifoto/`, layers, masks, repair, filters, export |
| Kiyando Teacher | dictionary, text checker, grammar rules, proverbs | `/apps/kiyando/`, lessons, quizzes, exams |
| Reference dictionary | "how do you say voltage in Kinyarwanda?" | `/apps/inkoranya/`, 68,000 words, grammar rules, sentences, proverbs |
| Inganzo Studio | writes sheet music as picture, PDF, MusicXML and sound | `/apps/inganzo/`, poems, painting, scores |
| Ingoma Studio | makes beats | `/apps/ingoma/`, mixing, DJ, recording |
| Urubuga | web search and reading | `/apps/urubuga/`, plus the desktop browser to download |
| Bwiyando P61 | the owner can ask about the firmware code | `/apps/p61/` |

The Ikiyando rule stays: the chat uses only approved words, shows proposed words with their A, I and U forms, and never chooses for you.
Coined words and rules come from the Kiyando database. To change them, change the files in `apps/kiyando/data`.

Good to know:
- Programs are sent to Wandbox or Compiler Explorer, never run on your server.
- The calculator engine needs Node.js. Render has it. In Termux: `pkg install nodejs`.
- Songs saved in Ingoma Studio are shared by all visitors of your site. Only the owner can download or restore the whole store.
- Accounts of Kiyando Teacher and songs in Ingoma are files on the server. On Render's free plan they are lost at every restart, even with `DATABASE_URL`.
- Inyandiko keeps no files. What you do not change in a Word, Excel or PowerPoint file stays exactly as it was. Old `.doc`, `.xls` and `.ppt` files must be
  saved as `.docx`, `.xlsx` or `.pptx` first. A PDF can be read; **Edit the text** copies its words into a new document.
- A finished document or picture can go back to the chat: **Save > Send to the chat**, and in Ifoto **File > Send to the chat**.
- Ifoto needs no key. Only its AI pictures do: set `IMAGE_MODEL` to an image model of Google (paid). The owner can then use them after signing in. Give other people
  access with `STUDIO_PASSWORD`. `DAILY_PICTURES` (30) limits the whole site. The picture is sent to Google when AI changes it.
- PDF pages are drawn by pdf.js of Mozilla (Apache 2.0 licence, in `apps/inyandiko/web/pdf`).
- Circuits drawn by the chat join parts with name labels instead of long wires.

## Your websites, the help and Kinyarwanda

**Ingazi, AmataShield, Akera, Rusha School and IMPANZI** stand under Tools too, and open when someone writes "open Ingazi" or "fungura Ingazi".
They keep their own accounts, so they open in a new tab. Ingazi, AmataShield and Rusha already have their address. For Akera and IMPANZI sign in as
the owner, open **Tools** and press **Add the address**.

**Without any AI key** Bwiyando AI still answers about every app, opens apps, looks up words, explains grammar rules and calculates (`local.py`).
With a key, the same texts go to the model, which says them better. When the free limit of the model is used up, the app answers by itself again.

- `knowledge/apps_qa.txt`: questions and answers in English and Kinyarwanda, written by hand. Correct or add them there.
- `knowledge/apps_pages.json`: the public pages, terms, tips and FAQ of the five websites. Make it again with `training/build_app_knowledge.py`.
  It reads only what visitors see. The Founding Book of IMPANZI and the answers for school staff are not in it.

**Help** (`static/help.js`) is a button in every tool and in the five websites. Each website has a copy with its own questions, so it works while this server
sleeps. Harder questions come here, to `/api/help`: no account, no cookie, nothing stored. When the own texts are not enough, the model answers, at most
`HELP_DAILY_LIMIT` (150) times a day. "Contact the help desk" opens the contact page of the app; for the tools it opens `HELP_CONTACT`.

**Ikinyarwanda** in the side menu changes the buttons and texts of the chat and the tools. The words are in `static/rw.json`: `"English": "Kinyarwanda"`.
Technical words use your approved Ikiyando words, with the English word in brackets. It is a draft: a fluent speaker should read it.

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

Open http://localhost:5000. In Termux use `requirements-termux.txt`; Word, PDF and PowerPoint files, scores and beats then need the online version.

## Settings

All of them are explained in `.env.example`. Useful ones: `ACCESS_CODE` (private site), `DAILY_LIMIT` (messages per
visitor), `TAVILY_API_KEY` (more reliable web search). `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` work with any
service compatible with OpenAI: Groq, OpenRouter, Ollama, or a model you trained.

Limits for visitors (the owner has none):

| Setting | Default | What it limits |
|---|---|---|
| `DAILY_LIMIT` | 40 | messages a day for one visitor (one browser) |
| `IP_DAILY_LIMIT` | 200 | messages a day from one internet address. A campus can share one address, so raise it if students are blocked |
| `SITE_DAILY_LIMIT` | 400 | messages a day for the whole site |
| `USER_STORAGE_MB` | 200 | files kept for one visitor, with the files the assistant makes |

Addresses are never stored, only a keyed code that changes every day. Uploads that were not sent with a message are deleted after 24 hours.
A free PostgreSQL database can be smaller than 200 MB for each visitor: lower `USER_STORAGE_MB` if yours fills up.

## Sharing a chat

The **Share** button at the top of a chat makes a read-only copy of its text under a new secret link. Files are not copied, and later
messages are not added. The person who made a link can remove it with the same button. Deleting the chat removes its links too.
When `ACCESS_CODE` is set, readers need the code as well. Normal chat links stay private.

## The Android app

People download it from the menu (**Get the Android app**) or straight from `/bwiyando-ai.apk`.
For a new version, replace `android/bwiyando-ai.apk`. `android/assetlinks.json` proves that the app and the site belong together,
so the app opens without an address bar. If you publish on Google Play, Play signs the app again: add Play's SHA-256
fingerprint (Play Console, App signing) to the list in that file. Never put `signing.keystore` or its passwords in GitHub.

## Your own model, later

`training/data` holds your Ikiyando data: 17,370 examples, 4,002 preference pairs and a 400-question exam.

1. `training/finetune_colab.py` trains a small model of your own on a free Colab GPU with this data and your lessons.
2. `python training/evaluate.py` gives any model the 320 multiple-choice questions of the exam. Run it on the model you use now and on the new one, and compare.
3. Hosting your own model needs more memory than Render's free plan has. Point `LLM_BASE_URL` at wherever you run it.

## Files

`app.py` pages and chat, `llm.py` model connection, `brain.py` training, `local.py` answers without a model, `tools.py` web and tools, `filemaker.py` files,
`db.py` storage, `static/` the screen. For the tools: `hub.py` opens them, `skills.py` gives them to the model,
`ikiyando.py` dictionary and rules, `compilers.py` programs, `engine/engine.js` calculator and circuits, `apps/` their screens.

To test PostgreSQL too, set `TEST_DATABASE_URL` to an **empty** test database, never to your real one, and run `python tests/test_app.py`.

Check everything with `python tests/test_app.py`, `python tests/test_tools.py`, `python tests/test_docs.py`, `python tests/test_local.py`, `python tests/test_help.py`, `node tests/engine_test.js` and `node tests/calculator_test.js`.

Included libraries: marked (MIT), DOMPurify (Apache-2.0/MPL-2.0), KaTeX (MIT), DejaVu fonts (free licence).

## Programs, media and accounts

- **Python that the assistant writes** runs in the visitor's browser (Pyodide, from cdn.jsdelivr.net) in a sealed frame at `/lab`. Nothing runs on the server. The chat shows the code, the output and the files it made, including plots and tkinter pictures (Canvas, Label and Button only).
- **Video editing** (cut, speed, look, caption, resize, mute) is done by the browser, at most 90 seconds per result.
- **Attached video** becomes a few still pictures plus its sound. Set `LLM_AUDIO=1` or `0` to say whether your model can hear (on by default for Gemini).
- **Accounts** hold a name and a password hash. There is no email reset. Each person can see, add and delete what is remembered about them, and delete the account.
- Set `DATABASE_URL` (PostgreSQL) on Render, or accounts and memory are lost when the server restarts.
- **Kubara Lab** (`apps/kubara/`) is a tool under Tools. It runs wholly in the browser; `.m` files made or attached in the chat open in it.
- **Kubara Circuits** (`apps/kubarac/` pages, `circuit_engine/`) solves netlists on the server, each in a short-lived process with time and memory limits. ngspice is not needed.

**Bwiyando PIE** (`pie_app.py`, `pie_engine/`, `apps/pie/`): programming help without a model key. It never runs programs on the server.

## APEC (programming core)
`pie_engine/pie/apec` writes a program to the request's own numbers without a model key. On the website it is never run, and the answer says so.
Routes are under `/apps/pie/api/v1/apec/`. Tests: `python3 tests/test_apec.py`. Training data builders: `training/apec_*.py`.

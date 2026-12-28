# Kiyando Teacher

An online teacher for the grammar and vocabulary of **Ikiyando** — Kinyarwanda and Kirundi with the coined scientific vocabulary of Niyonkuru Donatien ("the man from Bwiyando"). It teaches in **English, Kinyarwanda, Kirundi and Ikiyando**, checks students' writing, and gives exercises, quizzes and exams.

Built with Claude (Anthropic) as AI assistant.

## What is inside

| Part | What it does |
|---|---|
| **Lessons** | 9 core grammar lessons (noun classes, demonstratives, connectives, adjectives, numbers, verbs, ni/si, coining rule v6, Kinyarwanda–Kirundi spelling) + the 60 naming conventions (F, S, E, I, O, B, T, G, M) + the author's rules A1–A3, each with its examples table and sentences. |
| **Kinyarwanda grammar (REB S4–S6)** | 11 lessons R1–R11 following the Rwandan secondary syllabus: noun structure (indomo, indanganteko, igicumbi), sound rules (igenamajwi), compound nouns (amazina y'urusobe — the model for coining), adjectives (ntera), pronouns (ibinyazina), verb parts, tenses, moods, invariable words, sentence parts, oral-literature genres. Statements in English and Kinyarwanda. |
| **Proverbs and readings** | 22 proverbs (imigani migufi) with meanings, 99 insigamigani, and the author's poem "Urwacu" and play "Ninde utetse ijabiro?". |
| **Vocabulary** | 68,546 English headwords with Kinyarwanda and Kirundi words, 739 approved Ikiyando terms, 62,730 proposed alternatives (A/I/U) with definitions, roots and fields. Search in any of the four languages. |
| **Sentences** | 150 curated sentences in four languages across 20 fields (51 of them on the REB themes: culture, peace, gender equality, environment, development, settlement, transport, technology, health, education, language, agriculture), plus about 7,700 sentences generated from templates with correct class agreement for every approved noun. |
| **Practice** | 10 skills: vocabulary, noun classes, agreement, naming conventions, Kinyarwanda grammar (class prefix, sound rules, grammar tables), proverbs, translation, sound rules, find the error, word order — or "practise this rule" from any lesson. Instant feedback with the rule. |
| **Quiz** | 10 mixed questions, feedback after each. |
| **Exam** | 30 questions, 40 minutes, no feedback until submitted, then a report by skill. |
| **Checker** | Paste a text: every word is checked for approved / proposed / superseded / English words, demonstrative–noun, noun–connective and noun–number agreement, the augment rule, sound rule A2, the igenamajwi rules (nb, np, nf, nv, nh, nr, ky, u/i before a vowel, double vowels) and foreign-word signals. It recognises conjugated verbs (4,800 verb roots) and 12,000 word forms from the Kinyarwanda sources. |
| **Dashboards** | Students: points, streak, mastery per skill, history, "practise your weakest skill". Teacher: all students, class mastery, hardest rules, each student's details. |

**All language data and all checks are in the database** (SQLite): `entries`, `rw_words`, `rn_words`, `alts`, `word_index`, `superseded`, `noun_classes` (agreement forms for Kinyarwanda and Kirundi), `rules` (lessons and conventions), `sentences`, `templates`, `check_rules` (every check's pattern, severity and message), `ui_strings` (interface in 4 languages), `proverbs`, `readings`, `sound_items`, `verb_roots`, `sources`.

## Demo accounts

| User | Password | Role |
|---|---|---|
| uwase, ndayishimiye, mugisha, irakoze, ishimwe, habimana | `demo2026` | students (with a month of practice history) |
| mwarimu | `mwarimu2026` (or the value of `KIYANDO_TEACHER_PASSWORD`) | teacher |

The login page also has one-click demo buttons. **Change the teacher password on Render** by setting `KIYANDO_TEACHER_PASSWORD`.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python seed.py          # builds instance/kiyando.db (about 4 seconds)
python app.py           # http://127.0.0.1:5000
python tests/test_smoke.py   # checks every page and every exercise type
```

## Deploy on Render

1. Put this folder in a GitHub repository (e.g. `kiyando-teacher`).
2. On Render: **New → Blueprint**, pick the repository. Render reads `render.yaml`.
3. Set `KIYANDO_TEACHER_PASSWORD` when asked. `SECRET_KEY` is generated for you.
4. Deploy. The build runs `python seed.py`; the app starts with gunicorn.

**Keeping student progress.** On the free plan the file system is temporary: accounts and progress disappear when the service redeploys or restarts. To keep them, use a paid instance with a disk: uncomment the `disk` block and `KIYANDO_DB` in `render.yaml`. On every start the app compares the data version; when `data/` changes it rebuilds the language tables and keeps the users.

## Updating the language data

The seed files in `data/` were produced from the project files (kit, approved words, dictionaries) by `tools/prepare_data.py`, `tools/core_data.py`, `tools/sentences_data.py` and `tools/ui_data.py`. To add words or sentences:

- new approved words → add them to the project's approved list and re-run `tools/prepare_data.py` (needs the project files), or edit `data/vocab.json.gz` directly;
- new curated sentences → add lines to `tools/sentences_data.py` and run `tools/build_all.py`;
- new checks → add a row to `check_rules` in `tools/core_data.py` (regex rules work without code changes).

- Kinyarwanda sources → `tools/rw_sources.py` (word list from the REB books and literature) and `tools/reb_data.py` (grammar lessons R1–R11, proverbs, readings, theme sentences, sound-rule items and checks).

Commit the new `data/*.json.gz`; the next deploy rebuilds the database.

## Honest limits

- **Kirundi sentences are drafts.** They were written by the AI assistant and are marked RN* until a native speaker reviews them.
- **Generated sentences** follow the class tables; a few may sound odd in meaning (e.g. abstract nouns in "where is…?" were filtered, but not perfectly).
- **Noun classes** of approved words are detected from their prefix and plural; words whose class is uncertain are left out of class and agreement exercises.
- **Convention statements** are in English (with Kinyarwanda examples); the 9 core lessons have Kinyarwanda statements too.
- **The checker** knows the database, not all of Kinyarwanda: it recognises most conjugated verbs, but unusual forms can still show as "not in the database" (info), not as errors.
- **Copyright:** from the REB books, Inganji Karinga and Insigamigani nyarwanda only grammar facts and a word list are used; no passages are copied. The S4 and S6 books could be read only in part (the connector returns the first pages of large PDFs).
- **Kinyarwanda grammar lessons** were written by the AI assistant from the REB books and should be reviewed by a Kinyarwanda teacher.
- Proposed words are never presented as correct answers; only the author's approved words are.

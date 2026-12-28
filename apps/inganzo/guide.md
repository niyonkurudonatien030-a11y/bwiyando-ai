# Inganzo Studio on Render (Free plan)

Inganzo Studio (a WPS-style writer, a paint canvas and a MuseScore-style score editor with piano playback) as a website.

You need: a free **GitHub** account, a free **Render** account (render.com, sign in with GitHub), and this zip.
Time: about 15 minutes the first time.

## Step 1 - Put the code on GitHub

Render deploys from a Git repository. Pick **one** of these two ways.

**A. With the GitHub website (no command line).**
1. Go to github.com, press **New repository**, name it `inganzo-studio`, keep it **Public** or **Private** (both work with Render), press **Create repository**.
2. On the empty repository page press **uploading an existing file**.
3. Unzip this zip on your computer, open the folder `inganzo-studio`, select **everything inside it** (not the folder itself) and drag it into the browser. Wait for the upload, then press **Commit changes**.

**B. With git (Termux, Git Bash, a terminal).**
```bash
unzip inganzo-studio-render.zip
cd inganzo-studio
git init
git add .
git commit -m "First deploy of Inganzo Studio"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/inganzo-studio.git
git push -u origin main
```
The files `render.yaml` and `guide.md` must be at the **top** of the repository, next to `server.py`.

## Step 2 - Create the web service on Render

In the Render dashboard press **New +** then **Web Service**, choose **Git Provider: GitHub**, allow Render to see the
repository `inganzo-studio`, select it and press **Connect**. Fill in the form exactly like this:

| Field in the Render form | What to type or choose |
|---|---|
| **Name** | `inganzo-studio` (this becomes `https://inganzo-studio.onrender.com`; if the name is taken Render adds letters) |
| **Project** | leave empty, or make one called `Bwiyando` to keep all apps together |
| **Language** | `Python 3` |
| **Branch** | `main` |
| **Region** | `Frankfurt (EU Central)` - the closest Render region to Kigali |
| **Root Directory** | leave **empty** |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `python server.py` |
| **Instance Type** | `Free` |

### Environment Variables

Press **Add Environment Variable** once for each row. Type the **Key** and the **Value** exactly.

| Key | Value | Why |
|---|---|---|
| `PYTHON_VERSION` | `3.12.8` | Python with ready-made wheels for OpenCV, NumPy, ReportLab and PyMuPDF. |
| `MAX_UPLOAD_MB` | `40` | Largest file you can open (PDF scores for OMR, DOCX, MusicXML). |

### Advanced (press **Advanced** under the form)

| Field | Value |
|---|---|
| **Health Check Path** | `/healthz` |
| **Auto-Deploy** | `On Commit` (every push to GitHub redeploys) |

Press **Deploy Web Service**. The log shows the build (`pip install ...`) and then a line like
`... is running at http://127.0.0.1:...`. When the top of the page says **Live**, open the address shown under the name.

### The one-click alternative: Blueprint

Instead of the form you can press **New +** then **Blueprint**, select the repository, and Render reads `render.yaml`
(it is in this zip) and fills everything in. You are still asked for the values marked `sync: false`.

## What the Free plan means (read once)

| Fact | Number | What Ingoma/Bwiyando code does about it |
|---|---|---|
| A free web service sleeps | after 15 minutes without visitors | The first visit after a sleep shows Render's loading page for about **one minute**. Normal. |
| Free hours per month | 750 for your whole Render workspace, shared by all free web services | One service awake all month uses about 744 h. Two always-awake services cannot both stay awake: keep only one service that devices wake up every few minutes, or combine the four dashboards in one service (`PROJECT=all`). Static sites do not use these hours. |
| Disk | files written by the app are lost on redeploy, restart or sleep | Nothing important is stored on the server: all your work is downloaded to your device. |
| E-mail | outgoing ports 25, 465, 587 are blocked | Alerts are sent over HTTPS (webhook or Africa's Talking SMS API), never by e-mail. |
| Custom domain | not on free web services | Use the `https://NAME.onrender.com` address. Static sites can have a domain. |

## Your files stay with you

Inganzo Studio keeps nothing on the server: every document, painting and score is sent back to your browser to
download (DOCX, PDF, PNG, MusicXML, MIDI, ABC, the `.inganzo` project). That is exactly right for the Free plan,
where server files would vanish anyway. Save often with **File -> Save project**.

## Limits worth knowing

* **Score from PDF (OMR)** uses OpenCV on a small shared CPU and 512 MB of memory: a clean one-page score takes
  10-30 seconds; scans of many pages may run out of memory. Split them into pages.
* The P61 C engine (`native/`) is not compiled on Render; the Python synthesizer plays the scores instead. The
  sound is the same design, slightly simplified (see the Inganzo book).
* The build installs OpenCV and PyMuPDF; the first build takes 3-5 minutes.

## Updating the app

Change a file, commit and push (or upload the changed file on GitHub). Render rebuilds by itself in 1-3 minutes.
To undo a bad change: **Events** tab, find the last good deploy, press **Rollback**.

## Troubleshooting

| What you see | Cause | Fix |
|---|---|---|
| Build fails at `pip install` | a package has no wheel for Render's newest Python | Check that `PYTHON_VERSION` = `3.12.8` is set (it must include the last number). |
| `Port scan timeout, no open ports detected` | the app did not start | Open **Logs**; the last Python error says why. The Start Command must be exactly `python server.py`. |
| The page loads for a minute, then works | the free service was asleep | Normal on Free. |
| The page says "Service Suspended" | the 750 free hours ran out | Wait for the 1st of the month or suspend other free services. |

## Run it on your own computer

```bash
pip install -r requirements.txt
python server.py
```
Then open the address it prints. On your computer the app listens only on 127.0.0.1 (nobody else can reach it);
on Render it listens on `0.0.0.0` and the port Render gives in the `PORT` variable - the code switches by itself.

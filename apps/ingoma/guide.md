# Ingoma Studio on Render (Free plan)

Ingoma Studio (make beats, DJ with two decks, record over the beat, play music and videos, publish and fork songs) as a website anyone can open on a phone or laptop.

You need: a free **GitHub** account, a free **Render** account (render.com, sign in with GitHub), and this zip.
Time: about 15 minutes the first time.

## Step 1 - Put the code on GitHub

Render deploys from a Git repository. Pick **one** of these two ways.

**A. With the GitHub website (no command line).**
1. Go to github.com, press **New repository**, name it `ingoma-studio`, keep it **Public** or **Private** (both work with Render), press **Create repository**.
2. On the empty repository page press **uploading an existing file**.
3. Unzip this zip on your computer, open the folder `ingoma-studio`, select **everything inside it** (not the folder itself) and drag it into the browser. Wait for the upload, then press **Commit changes**.

**B. With git (Termux, Git Bash, a terminal).**
```bash
unzip ingoma-studio-render.zip
cd ingoma-studio
git init
git add .
git commit -m "First deploy of Ingoma Studio"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/ingoma-studio.git
git push -u origin main
```
The files `render.yaml` and `guide.md` must be at the **top** of the repository, next to `server.py`.

## Step 2 - Create the web service on Render

In the Render dashboard press **New +** then **Web Service**, choose **Git Provider: GitHub**, allow Render to see the
repository `ingoma-studio`, select it and press **Connect**. Fill in the form exactly like this:

| Field in the Render form | What to type or choose |
|---|---|
| **Name** | `ingoma-studio` (this becomes `https://ingoma-studio.onrender.com`; if the name is taken Render adds letters) |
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
| `PYTHON_VERSION` | `3.12.8` | Python with ready-made NumPy/SciPy wheels (the patch number is required). |
| `MAX_UPLOAD_MB` | `60` | Largest single upload (a 4-minute WAV is about 40 MB; MP3/video much less). |
| `STORE_MAX_MB` | `400` | Total storage the app may use before it refuses uploads (free disk is small and temporary). |
| `STORAGE_NOTICE` | `1` | Shows visitors the reminder to download a backup. |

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
| Disk | files written by the app are lost on redeploy, restart or sleep | The library, projects and feed live in `ingoma_data/` and vanish on sleep. Use **Export -> Download backup** and **Restore** (below). |
| E-mail | outgoing ports 25, 465, 587 are blocked | Alerts are sent over HTTPS (webhook or Africa's Talking SMS API), never by e-mail. |
| Custom domain | not on free web services | Use the `https://NAME.onrender.com` address. Static sites can have a domain. |

## Keeping your songs on the Free plan

Render Free forgets every uploaded file and saved project when the service sleeps or restarts. Ingoma Studio therefore has:

* **Export -> Download backup of everything (.zip)**: the whole library (audio by SHA-256 name), every project with its
  version history and the feed, in one zip on your phone or laptop.
* **Export -> Restore a backup...**: upload that zip after the server wakes up; everything comes back with the same names.
  The restore only accepts the store's own file names, so a zip cannot write anywhere else on the server.
* **Save project file (.ingoma.json)** for a single song (the JSON holds no audio, only hashes; keep the backup too).

If you want storage that survives, the paid **Starter** instance can have a persistent disk: add a Disk with mount path
`/var/data` and set `INGOMA_STORE` = `/var/data/ingoma`. Nothing else changes.

## Using it from a phone

The page adapts to small screens (rooms stack vertically). Recording needs **HTTPS** for the microphone, which Render
gives you automatically. Use headphones when recording. iPhone Safari plays and records; key lock and the DJ video mix work
best in Chrome.

## Limits worth knowing

Analysis and rendering run on a small shared CPU: analysing a 4-minute song can take 20-40 seconds on Free, a 27-second
demo renders in a few seconds. Very large videos are refused above `MAX_UPLOAD_MB`.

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

"""Small web projects: semantic HTML, responsive CSS and JavaScript only where it is needed."""
import html
import io
import re
import zipfile

KINDS = ("landing", "portfolio", "business", "education", "dashboard", "login", "register")

CSS = """:root { --brand: #1d4ed8; --ink: #17202e; --bg: #f7f8fc; --card: #fff; --line: #d9deea; }
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; font-family: system-ui, sans-serif; line-height: 1.6; color: var(--ink); background: var(--bg); }
.skip { position: absolute; left: -999px; } .skip:focus { left: 1rem; top: 1rem; }
header { display: flex; flex-wrap: wrap; gap: 1rem; justify-content: space-between; align-items: center; padding: 1rem; background: var(--card); border-bottom: 1px solid var(--line); }
nav a { margin-right: 1rem; color: var(--brand); }
main { max-width: 64rem; margin: 0 auto; padding: 1rem; }
.grid { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 1rem; }
label { display: block; font-weight: 600; }
input, textarea { width: 100%; padding: .7rem; border: 1px solid var(--line); border-radius: 8px; font: inherit; margin-bottom: .75rem; }
button { border: 0; border-radius: 8px; padding: .75rem 1.25rem; background: var(--brand); color: #fff; font: inherit; }
table { width: 100%; border-collapse: collapse; } th, td { border-bottom: 1px solid var(--line); padding: .5rem; text-align: left; }
.error { color: #b91c1c; min-height: 1.5rem; }
footer { text-align: center; padding: 2rem 1rem; }
a:focus-visible, button:focus-visible, input:focus-visible, textarea:focus-visible { outline: 3px solid #f59e0b; }
"""


def _cards(items):
    return '<div class="grid">\n' + "\n".join(f'      <article class="card"><h3>{a}</h3><p>{b}</p></article>' for a, b in items) + "\n    </div>"


def _fields(register):
    rows = ([("name", "text", "Full name", "name")] if register else []) + [("email", "email", "Email", "email"),
            ("password", "password", "Password", "new-password" if register else "current-password")]
    return "".join(f'\n      <label for="{i}">{label}</label><input id="{i}" name="{i}" type="{t}" autocomplete="{a}" required'
                   f'{" minlength=8" if t == "password" else ""}>' for i, t, label, a in rows)


def _sections(kind):
    if kind in ("login", "register"):
        reg = kind == "register"
        verb = "Create account" if reg else "Sign in"
        return f'''<section class="card">
      <h2>{verb}</h2>
      <form id="form" novalidate>{_fields(reg)}
      <p class="error" id="error" role="alert"></p>
      <button>{verb}</button>
      </form>
      <p><small>This page only checks the fields. A real sign-in needs a server that hashes passwords.</small></p>
    </section>'''
    if kind == "dashboard":
        return '''<section><h2>Overview</h2>''' + _cards([("Users", "120"), ("Orders", "45"), ("Messages", "8")]) + '''</section>
    <section class="card"><h2>Records</h2>
      <label for="filter">Filter by name</label><input id="filter" type="search">
      <table><thead><tr><th scope="col">Name</th><th scope="col">Status</th></tr></thead>
      <tbody id="rows"><tr><td>Aline</td><td>Active</td></tr><tr><td>Eric</td><td>Pending</td></tr></tbody></table>
    </section>'''
    titles = {"portfolio": ("About me", "Projects", [("Project one", "What it does."), ("Project two", "What it does.")]),
              "business": ("What we do", "Services", [("Design", "Describe it."), ("Delivery", "Describe it.")]),
              "education": ("About the school", "Courses", [("Programming", "Beginner course."), ("Electronics", "Beginner course.")]),
              "landing": ("Why it matters", "Features", [("Fast", "Say how."), ("Simple", "Say how."), ("Local", "Say how.")])}[kind]
    return f'''<section id="about"><h2>{titles[0]}</h2><p>Replace this with your own words.</p></section>
    <section id="items"><h2>{titles[1]}</h2>{_cards(titles[2])}</section>
    <section id="contact" class="card"><h2>Contact</h2>
      <form id="form" novalidate>
      <label for="name">Name</label><input id="name" name="name" autocomplete="name" required>
      <label for="email">Email</label><input id="email" name="email" type="email" autocomplete="email" required>
      <label for="message">Message</label><textarea id="message" name="message" rows="4" required></textarea>
      <p class="error" id="error" role="alert"></p>
      <button>Send</button>
      </form>
    </section>'''


FORM_JS = """const form = document.querySelector("#form");
const error = document.querySelector("#error");
form.addEventListener("submit", (event) => {
  event.preventDefault();
  const bad = [...form.elements].find((field) => field.willValidate && !field.checkValidity());
  if (bad) {
    error.textContent = `${bad.labels[0].textContent}: ${bad.validationMessage}`;
    bad.focus();
    return;
  }
  error.textContent = "The fields are valid. Connect this form to your server to use it.";
});
"""
FILTER_JS = """const filter = document.querySelector("#filter");
filter.addEventListener("input", () => {
  const wanted = filter.value.trim().toLowerCase();
  for (const row of document.querySelectorAll("#rows tr")) {
    row.hidden = !row.cells[0].textContent.toLowerCase().includes(wanted);
  }
});
"""


def kind_of(text):
    for kind, pattern in (("register", r"regist|sign ?up"), ("login", r"log ?in|sign ?in"), ("dashboard", r"dashboard|admin"),
                          ("portfolio", r"portfolio|cv|resume"), ("business", r"business|shop|company"),
                          ("education", r"school|educat|course|university"), ("landing", r"landing|website|web page|webpage|web site|home ?page")):
        if re.search(rf"\b({pattern})", text.lower()):
            return kind
    return None


def generate(kind="landing", title="My website"):
    """{path: text} for a complete project."""
    if kind not in KINDS:
        raise ValueError("kind must be one of: " + ", ".join(KINDS))
    title = html.escape((title or "My website").strip()[:80])
    nav = "" if kind in ("login", "register", "dashboard") else \
        '\n    <nav aria-label="Main"><a href="#about">About</a><a href="#items">More</a><a href="#contact">Contact</a></nav>'
    page = f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{title}">
  <title>{title}</title>
  <link rel="stylesheet" href="css/style.css">
</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
  <header>
    <h1>{title}</h1>{nav}
  </header>
  <main id="main">
    {_sections(kind)}
  </main>
  <footer><small>{title}</small></footer>
  <script src="js/app.js"></script>
</body>
</html>
'''
    readme = f"# {title}\n\nOpen `index.html` in a browser. No installation.\n\n- `index.html` structure\n- `css/style.css` look\n" \
             "- `js/app.js` behaviour\n- `assets/` your pictures\n"
    return {"index.html": page, "css/style.css": CSS, "js/app.js": FILTER_JS if kind == "dashboard" else FORM_JS,
            "README.md": readme, "assets/README.txt": "Put images here.\n"}


def zip_bytes(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(name, text)
    return buf.getvalue()

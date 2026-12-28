"""Collects the public texts of the five sister apps into knowledge/apps_pages.json, in English and Kinyarwanda,
and gives each of these apps the help button (help.js) with its own questions (help-data.json).

    python training/build_app_knowledge.py <folder of Ingazi> <AmataShield> <Akera> <IMPANZI> <Rusha>

Run it again when the texts of an app change. It reads only what a visitor without an account can see, so the
Founding Book of IMPANZI, the answers for staff and the installation guides never enter. The hand-written answers
are in knowledge/apps_qa.txt; correct those by hand.
"""
import csv
import importlib
import importlib.util
import json
import os
import re
import sys
import tempfile
from html import unescape
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAQ = {     # titles for the questions of AmataShield and Akera
    "what": ("What is {0}?", "{0} ni iki? | {0} ikora iki?"),
    "pay": ("How does payment work in {0}?", "Kwishyura muri {0} bikorwa bite? | Nishyura nte?"),
    "booking": ("How do bookings work in {0}? | My booking expired", "Gutumiza muri {0} bikorwa bite? | Itumiza ryanjye ryarangiye"),
    "sell": ("How do I sell in {0}? | post a product", "Nagurisha nte muri {0}? | gushyiraho ikigurishwa"),
    "animals": ("How do I sell or move animals? | movement permit", "Nagurisha nte amatungo? | uruhushya rwo kwimura amatungo"),
    "services": ("How do I find a vet or an agronomist? | my cow is sick", "Nabona nte veterineri cyangwa agoronome? | inka yanjye irarwaye"),
    "licence": ("Which sales and services need a licence?", "Ni ibiki bisaba uruhushya?"),
    "sell_after_booking": ("May the seller sell to someone else after a booking?", "Ugurisha yemerewe kugurisha undi nyuma yo gutumizwa?"),
    "reject": ("What if the goods are not good on arrival? | reject the milk or goods | quality check", "Bigenda bite iyo ibicuruzwa bitameze neza? | kwanga amata"),
    "password": ("I forgot my {0} password", "Nibagiwe ijambo ry'ibanga rya {0}"),
    "driver": ("How do drivers find jobs in {0}? | I am a driver", "Abashoferi babona akazi bate muri {0}? | ndi umushoferi"),
    "verify": ("How do I get the Verified badge in {0}? | verify my account", "Nabona nte ikimenyetso cya Verified muri {0}? | kwemeza konti"),
    "delete": ("How do I delete or deactivate my {0} account?", "Nasiba nte konti yanjye ya {0}?"),
    "suspended": ("My {0} account is suspended or banned", "Konti yanjye ya {0} yahagaritswe"),
    "free": ("Is {0} free? | price of {0}", "{0} ni ubuntu? | {0} igura angahe?"),
    "privacy": ("Who sees my phone number and data in {0}?", "Ni nde ubona nimero yanjye n'amakuru yanjye muri {0}?"),
    "report": ("How do I report a person or a scam in {0}?", "Natanga nte ikirego ku muntu cyangwa uburiganya muri {0}?"),
    "follow": ("How do I follow a person in {0}?", "Nakurikira nte umuntu muri {0}?"),
    "setup": ("What must I do before my first post in {0}? | add a way to be paid", "Ngomba gukora iki mbere yo gushyiraho itangazo muri {0}?"),
    "login": ("How do I log in to {0}?", "Ninjira nte muri {0}?"),
    "alerts": ("How do I turn on alerts in {0}? | notifications sound", "Nafungura nte impuruza muri {0}?"),
    "phone_change": ("How do I change my phone number in {0}?", "Nahindura nte nimero ya telefoni muri {0}?"),
    "one_account": ("May I have two accounts in {0}?", "Nshobora kugira konti ebyiri muri {0}?"),
    "export": ("How do I download a deal as PDF in {0}?", "Namanura nte isezerano nka PDF muri {0}?"),
    "sms": ("Does {0} work without internet? | SMS", "{0} ikora nta interineti? | SMS"),
    "authorities": ("When do I call the police about a deal in {0}?", "Ni ryari mpamagara polisi ku isezerano muri {0}?"),
    "inka_corner": ("How do I share a photo or tip with the community in {0}?", "Nasangiza nte ifoto cyangwa inama abandi muri {0}?")}


class Text(HTMLParser):
    """The page cut at its headings: [(heading, [paragraphs])]."""
    BREAK = {"p", "li", "tr", "div", "section", "article", "summary", "dt", "dd", "td", "th", "details", "form", "label", "button"}

    def __init__(self, say=lambda t: t):
        super().__init__()
        self.say, self.out, self.head, self.skip, self.line = say, [["", []]], False, 0, []

    def flush(self):
        t = " ".join(" ".join(self.line).split())
        self.line = []
        if t and self.head:
            self.out.append([t, []])
        elif t:
            self.out[-1][1].append(t)

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "svg", "nav", "footer", "header", "noscript", "template", "select", "form"):
            self.skip += 1
        if tag in ("h1", "h2", "h3"):
            self.flush()
            self.head = True
        elif tag in self.BREAK:
            self.flush()

    def handle_endtag(self, tag):
        if tag in ("h1", "h2", "h3"):
            self.flush()
            self.head = False
        elif tag in self.BREAK:
            self.flush()
        if tag in ("script", "style", "svg", "nav", "footer", "header", "noscript", "template", "select", "form"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.line.append(self.say(" ".join(data.split())))


def cut(html, say=lambda t: t):
    p = Text(say)
    p.feed(html)
    p.flush()
    return p.out


def flask_pages(app, name, folder, paths):
    """The pages of a Flask app as a visitor sees them, first in English and then in Kinyarwanda."""
    sys.path.insert(0, folder)
    os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "a.db")
    m = importlib.import_module(name).create_app(TESTING=True, DATABASE_URL=os.environ["DATABASE_URL"], SECRET_KEY="x" * 40,
                                                 ADMIN_PASSWORD="Only-for-reading-1", DEMO_DATA=False)
    out = []
    for path in paths:
        both = []
        for lang in ("en", "rw"):
            c = m.test_client()
            with c.session_transaction() as s:
                s["lang"] = lang
            r = c.get(path)
            both.append(cut(r.get_data(as_text=True)) if r.status_code == 200 else None)
        if both[0] is None or both[1] is None:
            print("  left out:", app, path, r.status_code)
            continue
        title = next((h for h, _ in both[0] if h), path)
        for (h1, p1), (h2, p2) in zip(*both):
            if h1 and len(" ".join(p1)) > 60:        # before the first heading there are only menus
                out.append({"app": app, "q": [h1 or title, h2] if h2 and h2 != h1 else [h1 or title], "page": title, "en": "\n".join(p1), "rw": "\n".join(p2), "go": path})
    sys.path.remove(folder)
    return out


def module(path, name, package=""):
    text = open(path, encoding="utf-8").read()
    text = re.sub(r"^from \.\S* import .*$", "", text, flags=re.M)
    space = {"__name__": name}
    exec(compile(text, path, "exec"), space)        # only the lists FAQ and TIPS are used
    return space


def farm(app, title, folder):
    """AmataShield and Akera keep their answers, tips and legal page in files."""
    out = []
    for x in module(os.path.join(folder, "backend/services/faq.py"), "faq")["FAQ"]:
        en, rw = FAQ[x["id"]]
        q = [t.strip() for t in (en + " | " + rw).format(title).split("|")]
        out.append({"app": app, "q": q, "keys": x["keys"], "en": x["en"], "rw": x["rw"]})
    for x in module(os.path.join(folder, "backend/services/tips.py"), "tips")["TIPS"]:
        out.append({"app": app, "q": ["tip", "inama"], "page": "Tips", "en": x[2], "rw": x[3]})
    rows = [r for r in csv.reader(open(os.path.join(folder, "documentation/translations_rw.csv"), encoding="utf-8-sig")) if len(r) > 1]
    words = {}
    for r in rows:
        a = [c for c in r if c.strip()]
        if len(a) >= 2:
            words[" ".join(a[-2].split())] = a[-1]
            words.setdefault(" ".join(a[0].split()), a[1])
    for page in ("index.html", "legal.html"):
        html = open(os.path.join(folder, "frontend", page), encoding="utf-8").read()
        en, rw = cut(html), cut(html, lambda t: words.get(t, t))
        for (h1, p1), (h2, p2) in zip(en, rw):
            if len(" ".join(p1)) > 60:
                same = sum(a == b for a, b in zip(p1, p2)) > len(p1) / 2
                out.append({"app": app, "q": [h1 or title] + ([h2] if h2 != h1 else []), "page": "Terms and privacy" if page == "legal.html" else title,
                            "en": "\n".join(p1), "rw": "" if same else "\n".join(p2), "go": "/" + page})
    return out


def main(ingazi, amata, akera, impanzi, rusha):
    out = farm("amatashield", "AmataShield", amata) + farm("akera", "Akera", akera)
    out += flask_pages("ingazi", "ingazi", ingazi, ["/", "/rules", "/terms", "/privacy", "/app", "/help"])
    out += flask_pages("impanzi", "impanzi", impanzi, ["/", "/about", "/join", "/care", "/privacy", "/standards", "/contact"])
    out += flask_pages("rusha", "rusha", rusha, ["/", "/apply", "/privacy", "/contact", "/calculator", "/alumni/join", "/verify"])
    for line in open(os.path.join(rusha, "rusha/tips.txt"), encoding="utf-8"):
        en, bar, rw = line.strip().partition(" | ")
        if bar:
            out.append({"app": "rusha", "q": ["tip", "inama"], "page": "Tips", "en": en, "rw": rw})
    for x in out:
        for k in ("en", "rw"):
            x[k] = unescape(x[k])[:6000]
    path = os.path.join(HERE, "knowledge", "apps_pages.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(len(out), "texts,", os.path.getsize(path) // 1024, "KB")
    # Every sister app gets help.js and its own questions, so its Help works while Bwiyando AI sleeps.
    import shutil
    sys.path.insert(0, HERE)
    os.environ["DB_PATH"], os.environ["DATABASE_URL"] = os.path.join(tempfile.mkdtemp(), "b.db"), ""
    import db
    db.init()
    import local
    for app, folder in (("ingazi", ingazi + "/ingazi/static/"), ("impanzi", impanzi + "/impanzi/static/"), ("rusha", rusha + "/rusha/static/"), ("amatashield", amata + "/frontend/"), ("akera", akera + "/frontend/")):
        shutil.copyfile(os.path.join(HERE, "static", "help.js"), folder + "js/help.js")
        json.dump({**local.pack(app), "contact": ""}, open(folder + ("js/" if folder.endswith("frontend/") else "") + "help-data.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    main(*map(os.path.abspath, sys.argv[1:]))

"""Bwiyando AI must know the apps, the dictionary and simple mathematics without any language model."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.environ.update(DATABASE_URL="", DB_PATH=os.path.join(tempfile.mkdtemp(), "t.db"), LLM_API_KEY="")
for k in [k for k in os.environ if k.endswith("_URL") and k.startswith(("AKERA", "INGAZI", "RUSHA", "IMPANZI", "AMATA"))]:
    del os.environ[k]
import db  # noqa: E402

db.init()
import hub  # noqa: E402
import local  # noqa: E402

# question, app that must answer, words that must be in the answer
CASES = [line.split(" => ") for line in """
what is ingazi => ingazi => network
Ingazi ikora iki? => ingazi => abanyamwuga
tell me about akera => akera => market
Akera ni iki => akera => isoko
explain amatashield to me => amatashield => milk
amatashield ikora iki => amatashield => amata
tell me about bwiyando p61 => p61 => piano
i forgot my akera password => akera => Forgot password
nibagiwe ijambo ry'ibanga rya amatashield => amatashield => ibanga
I lost my ingazi pasword and can not log in => ingazi => recovery
someone stole my ingazi account => ingazi => Protect
konti yanjye ya ingazi yibwe => ingazi => Rinda
how can i get a job => ingazi => Opportunities
ndashaka akazi => ingazi => Amahirwe
where can I find a scholarship? => ingazi => Opportunities
an employer wants money before the interview, opportunity asks me for money => ingazi => Do not pay
how do i connect with people on ingazi => ingazi => code
how do I become a deliverer => ingazi => identity
my cow is sick => akera => Services
inka yanjye irarwaye => akera => Serivisi
how do I sell my goats on akera => akera => animal
is akera free => akera => free
amatashield ni ubuntu? => amatashield => ubuntu
who sees my phone number in akera => akera => phone
how do i pay on amatashield => amatashield => MoMo
nishyura nte muri akera => akera => MoMo
my akera account was suspended => akera => suspended
delete my amatashield account => amatashield => delete
how do I join impanzi => impanzi => Join
nigute ninjira mu impanzi => impanzi => Injira
is impanzi a church => impanzi => No
who founded impanzi => impanzi => Donatien
how do I apply for my child at rusha school => rusha => Apply
umwana wanjye arashaka kwiga ku ishuri rya rusha => rusha => Gusaba
how do parents log in at rusha => rusha => phone
is this school certificate real => rusha => code
where do I pay school fees => rusha => account
how to make a beat => ingoma => Channel rack
nakora nte beat => ingoma => Channel rack
my song disappeared => ingoma => project file
how do i add text to a photo => ifoto => Text
edit excel file => inyandiko => Excel
my word document does not open => inyandiko => docx
how do I run python code in indimi => indimi => Run
my circuit does not work => circuit => ground
circuit yanjye ntikora => circuit => ground
write a poem or a song => inganzo => Writer
learn kinyarwanda => kiyando => lessons
who made you => bwiyando => Donatien
ni nde wagukoze => bwiyando => Donatien
who is niyonkuru donatien => bwiyando => University
what can you do => bwiyando => open
ushobora gukora iki => bwiyando => gufungura
which apps do you have => bwiyando => AmataShield
ufite izihe porogaramu => bwiyando => AmataShield
do you work without gemini => bwiyando => dictionary
the website is slow => bwiyando => sleep
""".strip().splitlines()]
bad = []
for q, app, word in CASES:
    a = local.answer(q)
    got = (a["found"] or [{"app": "-"}])[0]["app"]
    if got != app or word.lower() not in a["text"].lower() or not a["sure"]:
        bad.append((q, got, a["sure"], a["text"][:90]))
for b in bad:
    print("  missed:", b)
print(f"questions about the apps: {len(CASES) - len(bad)} of {len(CASES)}")
assert len(bad) <= 2

for q, ids in {"open ingazi": ["ingazi"], "fungura calculator": ["calculator"], "Mfungurira Akera": ["akera"], "open Ingazi and AmataShield": ["ingazi", "amatashield"],
               "please open the circuit simulator": ["kubarac"], "open the circuit animator": ["circuit"], "ndashaka gufungura ingoma": ["ingoma"], "open calculater": ["calculator"], "ifoto": ["ifoto"],
               "open my dictionary": ["inkoranya"], "nyereka impanzi": ["impanzi"]}.items():
    assert local.answer(q)["apps"] == ids and local.answer(q)["kind"] == "open", (q, local.answer(q))
for q in ("how do I open an account in ingazi", "open a page for my company", "I want to sell milk", "what is a circuit", "ndashaka indimi nyinshi zo kwiga"):
    assert local.answer(q)["kind"] != "open", q
for q, v in {"12*(3+4)": "84", "what is 15% of 24000": "3600", "bara 45 x 3": "135", "2^10": "1024", "1,200 / 8": "150", "how much is 7 plus 5": "12"}.items():
    assert f"**{v}**" in local.answer(q)["text"], (q, local.answer(q)["text"])
assert not local.arithmetic("2026-12-28 meeting") and not local.arithmetic("9**9**9**9")
assert "inyimirizi" in local.answer("how do you say voltage in Kinyarwanda?")["text"]
assert "voltage" in local.answer("inyimirizi bisobanura iki")["text"]
assert "amazi" in local.answer("hindura water mu kinyarwanda")["text"]
assert "do not invent" in local.answer("how do you say blorptastic in kinyarwanda")["text"]
assert "umwana" in local.answer("explain noun classes in kinyarwanda")["text"]
assert local.answer("umugani")["kind"] == "language"
assert "words" in local.answer("suzuma inyandiko: Uyu mwana ni munini.")["text"]
for q in ("what is the capital of France", "explain quantum entanglement", "who won the football match"):
    a = local.answer(q)
    assert not a["sure"], (q, a["text"])
# How people really write, inside the help of an app.
for q, app, want, lang in [("Bwiyandai urayizi se", "ingazi", "Ndi Bwiyando AI", "rw"), ("Ingazi urayizi?", "", "abanyamwuga", "rw"), ("waba uzi amatashield", "", "amata", "rw"),
                           ("iyi app ikora iki", "ingazi", "abanyamwuga", "rw"), ("ni gute nakoresha iyi porogaramu", "akera", "isoko", "rw"), ("what is this app", "ingazi", "professional network", "en"),
                           ("uri nde", "akera", "Ndi Bwiyando AI", "rw"), ("who are you", "ingazi", "I am Bwiyando AI", "en"), ("umeze ute", "", "Meze neza", "rw"), ("urakora iki", "", "gufungura", "rw"),
                           ("mfite ikibazo", "ingazi", "Mbwira", "rw"), ("i need help", "ingazi", "what happened", "en"), ("ninde wakoze ingazi", "", "Donatien", "rw"), ("who made akera", "", "student-led", "en"),
                           ("nshaka kugura amata", "", "litiro", "rw"), ("sinzi uko ninjira", "ingazi", "Injira", "rw"), ("nshaka akazi mbigenze nte", "", "Amahirwe", "rw"),
                           ("Good morning, I want to know about akera", "", "market", "en")]:
    a = local.answer(q, app=app)
    assert a["sure"] and a["lang"] == lang and want.lower() in a["text"].lower(), (q, a)
a = local.answer("murakora saa ngahe", app="rusha")
assert not a["sure"] and a["lang"] == "rw"
a = local.answer("how do I sign up?", before="ingazi")
assert a["apps"] == ["ingazi"], a
assert local.answer("I forgot my password", app="rusha")["apps"] == ["rusha"]
# Nothing private may be in the public knowledge.
import json  # noqa: E402

both = open(os.path.join(HERE, "knowledge", "apps_pages.json"), encoding="utf-8").read() + open(os.path.join(HERE, "knowledge", "apps_qa.txt"), encoding="utf-8").read()
for secret in ("ADMIN_PASSWORD", "API_KEY", "DEMO_PASSWORD", "SECRET_KEY", "Only-for-reading", "render.yaml", "DATABASE_URL"):
    assert secret not in both, secret
assert all(x["en"] for x in json.loads(open(os.path.join(HERE, "knowledge", "apps_pages.json"), encoding="utf-8").read()))
print("local answers: all good")

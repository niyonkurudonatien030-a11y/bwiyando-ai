"""Everyday questions answered without a model key. answer() returns None for anything it does not know."""
import random
import re
from datetime import datetime, timedelta, timezone

import filemaker
import ikiyando
import local
import tools

CAT = timezone(timedelta(hours=2))

CRISIS = re.compile(r"(?i)suicid|kill(ing)? myself|end my life|(want|wish) to die|don'?t want to (live|be alive)|self[- ]?harm|hurt(ing)? myself|"
                    r"kwiyahura|niyahur|(ndashaka|nshaka|numva nshaka) gupfa|kwiyica|kwigirira nabi")
HELP = ("I am very sorry you are in this much pain. You deserve real help from a person, now.\n\n"
        "- **112** police and emergencies, **912** ambulance\n- **114** Rwanda Biomedical Centre call centre (free)\n"
        "- Outside Rwanda, call your local emergency number.\n\n"
        "Please call, or tell someone near you: \"I am not safe, please stay with me.\" Do not stay alone. Are you in danger right now?\n\n"
        "*Mu Kinyarwanda: hamagara 112, 912 cyangwa 114, kandi ubwire umuntu uri hafi yawe. Nturi wenyine.*")
FEELING = re.compile(r"(?i)\b(i am|i'm|i feel|feeling|ndumva|mfite)\b.*\b(stress(ed)?|anxious|worried|sad|lonely|tired|overwhelmed|afraid|scared|depressed|"
                     r"agahinda|umunaniro|ubwoba|irungu)\b")
CARE = ("That sounds heavy, and it makes sense to say it out loud. What is pressing on you most right now?\n\n"
        "If it is study or work, one small step helps: write down the next single task and do only that for 25 minutes, then rest.\n\n"
        "Talking to a friend, a family member or a student counsellor helps too. In Rwanda you can call **114**.")

WORDS = {   # plain definitions
    "transistor": "A transistor is a semiconductor part with three terminals that lets a small current or voltage control a larger one. It is used as a switch or an amplifier. Main kinds: BJT (base, collector, emitter) and MOSFET (gate, drain, source).",
    "resistor": "A resistor limits current. Ohm's law: V = I x R. Its value is in ohms.",
    "capacitor": "A capacitor stores energy in an electric field. It blocks steady DC and passes changing signals. Its value is in farads.",
    "inductor": "An inductor is a coil that stores energy in a magnetic field and resists changes of current. Its value is in henries.",
    "diode": "A diode lets current flow mainly one way. A silicon diode drops about 0.7 V when conducting.",
    "voltage": "Voltage is the energy per unit charge between two points, measured in volts. It is what pushes current.",
    "current": "Current is the flow of electric charge, measured in amperes.",
    "resistance": "Resistance is how strongly something opposes current, measured in ohms.",
    "ohm's law": "Ohm's law: the voltage across a resistor equals current times resistance, **V = I x R**. Example: 12 V across 1000 ohm gives 12 mA.",
    "transformer": "A transformer changes AC voltage using two coils on a shared core: V2 / V1 = N2 / N1. It does not work on steady DC.",
    "microcontroller": "A microcontroller is a small computer on one chip: processor, memory and input/output pins. Examples: Arduino's ATmega328 and the ESP32.",
    "algorithm": "An algorithm is a clear list of steps that solves a problem and finishes.",
    "programming": "Programming is writing instructions a computer can follow, in a language such as Python or C.",
    "internet": "The internet is a worldwide network of networks. Computers exchange data in packets using the IP and TCP protocols.",
    "photosynthesis": "Photosynthesis is how plants make food from light: carbon dioxide + water + light gives glucose + oxygen. It happens in the chloroplasts.",
    "gravity": "Gravity is the attraction between masses. Near the Earth it accelerates falling things at about 9.8 m/s².",
    "atom": "An atom is the smallest unit of an element: a nucleus of protons and neutrons with electrons around it.",
    "cell": "A cell is the smallest living unit. Animals and plants are made of many cells.",
    "democracy": "Democracy is government in which the people hold power, usually by electing representatives.",
    "inflation": "Inflation is a general rise in prices over time, so the same money buys less.",
    "artificial intelligence": "Artificial intelligence is software that does tasks that usually need human thinking, such as understanding language or recognising pictures.",
}
CAPITALS = dict(x.split(":") for x in (
    "rwanda:Kigali|burundi:Gitega|uganda:Kampala|kenya:Nairobi|tanzania:Dodoma|dr congo:Kinshasa|drc:Kinshasa|congo:Brazzaville|south sudan:Juba|"
    "ethiopia:Addis Ababa|somalia:Mogadishu|nigeria:Abuja|ghana:Accra|senegal:Dakar|egypt:Cairo|morocco:Rabat|algeria:Algiers|zambia:Lusaka|"
    "zimbabwe:Harare|malawi:Lilongwe|mozambique:Maputo|angola:Luanda|namibia:Windhoek|botswana:Gaborone|cameroon:Yaoundé|france:Paris|"
    "belgium:Brussels|germany:Berlin|italy:Rome|spain:Madrid|portugal:Lisbon|united kingdom:London|uk:London|united states:Washington, D.C.|"
    "usa:Washington, D.C.|canada:Ottawa|brazil:Brasília|china:Beijing|japan:Tokyo|india:New Delhi|russia:Moscow|australia:Canberra").split("|"))
PHRASES = {     # everyday sentences
    "i am going to school": "Ndagiye ku ishuri.", "good morning": "Mwaramutse.", "good afternoon": "Mwiriwe.", "good night": "Ijoro ryiza.",
    "how are you": "Amakuru?", "i am fine": "Ni meza.", "thank you": "Murakoze.", "thank you very much": "Murakoze cyane.",
    "i love you": "Ndagukunda.", "my name is": "Nitwa ...", "how much is it": "Ni angahe?", "i am hungry": "Ndashonje.",
    "help me": "Mfasha.", "i do not understand": "Simbyumva.", "see you tomorrow": "Ni ah'ejo.", "goodbye": "Murabeho.",
}
POEMS = {
    "rwanda": "**A thousand mornings**\n\nThe mist lets go one hill at a time,\na drum of light on every slope.\nSomeone is planting, someone is singing,\nand the road carries both like hope.",
    "friend": "**Beside me**\n\nYou did not ask me to be strong,\nyou only made a little room,\nand in that room the night was shorter\nand something quiet came to bloom.",
    "school": "**The page**\n\nToday the question beat me twice,\nthe third time I began to see.\nNot all at once, but line by line,\nthe page is opening up to me.",
}
JOKES = ["Why did the programmer quit the farm? Too many bugs, and he could not debug the beans.",
         "I asked the resistor for help. It said: I will try, but I cannot promise to be current.",
         "A capacitor walks into a shop and says: I will take the charge."]

UNITS = {   # name: (kind, size in the base unit)
    **{n: ("length", v) for v, names in ((0.001, "mm millimeter millimetre"), (0.01, "cm centimeter centimetre"), (1, "m meter metre"), (1000, "km kilometer kilometre"),
                                          (0.0254, "in inch inches"), (0.3048, "ft foot feet"), (0.9144, "yd yard"), (1609.344, "mi mile")) for n in names.split()},
    **{n: ("mass", v) for v, names in ((0.001, "g gram"), (1, "kg kilogram kilo"), (1000, "t tonne ton"), (0.45359237, "lb lbs pound"), (0.028349523, "oz ounce")) for n in names.split()},
    **{n: ("volume", v) for v, names in ((0.001, "ml milliliter millilitre"), (1, "l liter litre"), (3.785411784, "gallon")) for n in names.split()},
    **{n: ("time", v) for v, names in ((1, "s sec second"), (60, "min minute"), (3600, "h hr hour"), (86400, "day"), (604800, "week")) for n in names.split()},
    **{n: ("speed", v) for v, names in ((1, "m/s"), (1 / 3.6, "km/h kph kmh"), (0.44704, "mph")) for n in names.split()},
    **{n: ("data", v) for v, names in ((1, "byte"), (1000, "kb"), (10 ** 6, "mb"), (10 ** 9, "gb"), (10 ** 12, "tb")) for n in names.split()},
}
TEMPS = {"c": "C", "celsius": "C", "°c": "C", "f": "F", "fahrenheit": "F", "°f": "F", "k": "K", "kelvin": "K"}


def _unit(word):
    word = word.lower().rstrip(".")
    if word in UNITS or word in TEMPS:
        return word
    return word[:-1] if word.endswith("s") and (word[:-1] in UNITS or word[:-1] in TEMPS) else None


def convert(text):
    t = re.sub(r"(?i)\b(degrees?|deg)\b", " ", text)
    m = re.fullmatch(r"(?i)\s*(?:please )?(?:convert|change|how (?:many|much) is|what is|what's)?\s*(-?\d+(?:\.\d+)?)\s*([°a-z/]+)\s*(?:to|in|into)\s+([°a-z/]+)[\s?.!]*", t)
    if not m:
        return None
    x, a, b = float(m[1]), _unit(m[2]), _unit(m[3])
    if a in TEMPS and b in TEMPS:
        c = {"C": x, "F": (x - 32) * 5 / 9, "K": x - 273.15}[TEMPS[a]]
        y = {"C": c, "F": c * 9 / 5 + 32, "K": c + 273.15}[TEMPS[b]]
    elif a in UNITS and b in UNITS and UNITS[a][0] == UNITS[b][0]:
        y = x * UNITS[a][1] / UNITS[b][1]
    else:
        return None
    return f"{m[1]} {m[2]} = **{y:.6g} {m[3]}**"


def _document(topic, ctx):
    topic = re.sub(r"(?i)^(the|a|an) ", "", topic.strip(" ?.!"))
    low = topic.lower()
    parts = [v for k, v in WORDS.items() if k == low]
    if low in ("electricity", "electronics", "basic electricity"):
        parts = [WORDS[k] for k in ("voltage", "current", "resistance", "ohm's law", "resistor", "capacitor", "diode", "transistor")]
    if not parts or not ctx:
        return None
    md = f"# {topic.capitalize()}\n\n" + "\n\n".join(parts) + "\n\n*A short starter written without a language model. Add your own examples and check it.*"
    tools.save_file(ctx, filemaker.clean_name(f"{topic}.docx"), filemaker.make_docx(md), md)
    return f"I made a short Word document about {topic}. Open it below."


def answer(text, ctx=None):
    text = " ".join(str(text or "").replace("’", "'").split())
    if not text:
        return None
    if CRISIS.search(text):
        return HELP
    if len(text) > 200:
        return None
    t = text.lower().strip(" ?!.,")
    now = datetime.now(CAT)
    if FEELING.search(t) and len(t) < 120:
        return CARE
    if re.fullmatch(r"who (made|created|built|developed|designed|owns) (you|bwiyando( ai)?)|who is your (maker|creator|developer|owner)|ninde wa(gu)?koze(\s.*)?|wakozwe na nde", t):
        return local.T["rw" if local.language(text) == "rw" else "en"]["maker"].format("Bwiyando AI")
    if re.fullmatch(r"(what('?s| is) )?(the )?(today'?s date|date today|date)( today)?|what day is (it|today)( today)?|what is today|uyu munsi ni (ryari|uwa kangahe)|italiki ni iyihe", t):
        return f"Today is **{now:%A}, {now.day} {now:%B %Y}** (Kigali time)."
    if re.fullmatch(r"what time is it( now)?|what('?s| is) the time( now)?|time now|ni saa ngapi|ni saa zingahe", t):
        return f"It is **{now:%H:%M}** in Kigali (UTC+2)."
    got = convert(text)
    if got:
        return got
    m = re.fullmatch(r"(?:what is|what's|what are|define|explain|tell me about)(?: a| an| the)? (.+?)s?", t)
    if m:
        key = m[1]
        for k in (key, key + "s"):
            if k in WORDS:
                return WORDS[k]
    m = re.fullmatch(r"(?:what is |what's )?(?:the )?capital(?: city)? of (?:the )?(.+)", t)
    if m and m[1] in CAPITALS:
        return f"The capital of {m[1].upper() if len(m[1]) <= 3 else m[1].title()} is **{CAPITALS[m[1]]}**."
    if re.fullmatch(r"who is (the )?president of rwanda", t):
        return "The President of Rwanda is **Paul Kagame** (as of January 2027; I cannot check for newer news without a connection)."
    m = re.fullmatch(r"(?:please )?(?:translate|how do (?:you|i) say|say)\s+[\"']?(.+?)[\"']?\s+(?:in|to|into)\s+kinyarwanda", t)
    if m and m[1].strip(" .!?") in PHRASES:
        return f"**{PHRASES[m[1].strip(' .!?')]}**"
    if re.fullmatch(r"(give|tell|share)( me)? (a |one |another )?(rwandan |kinyarwanda )?proverb|proverb|(mpa|mbwira) (umugani|umugani mugufi)", t):
        try:
            p = random.choice([x for x in ikiyando.book("proverbs") if x["en"]])
            return f"**{p['rw']}**\n\n{p['en']}"
        except Exception:
            return None
    m = re.fullmatch(r"(?:write|give|tell)(?: me)? (?:a |one )?(?:short )?poem(?: about| on)? (?:my )?(rwanda|friend|friendship|school|study|exams)", t)
    if m:
        return POEMS[{"friendship": "friend", "study": "school", "exams": "school"}.get(m[1], m[1])]
    if re.fullmatch(r"(tell me |say )?(a )?joke( please)?", t):
        return random.choice(JOKES)
    if "sky" in t and "blue" in t or ("ikirere" in t and "ubururu" in t):
        return ("Sunlight contains all colours. Air molecules scatter short wavelengths (blue) much more than long ones (red), "
                "so blue light reaches our eyes from every part of the sky. This is called Rayleigh scattering.")
    if re.search(r"\b(hack|crack|break into|steal)\b.*\b(wi-?fi|password|account|phone)\b", t):
        return ("I will not help get into a network or account that is not yours. If you forgot **your own** Wi-Fi password, look in the router's settings page, "
                "check the label on the router, or reset it. To protect it, use WPA2 or WPA3, a long password and turn WPS off.")
    m = re.fullmatch(r"(?:make|create|write|prepare)(?: me)? (?:a )?(?:word )?(?:document|docx) (?:about|on) (.+)", t)
    if m:
        return _document(m[1], ctx)
    return None

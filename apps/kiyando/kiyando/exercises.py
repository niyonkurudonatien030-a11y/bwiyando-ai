"""Exercise, quiz and exam generator. Every item is built from the database at request time.
An item is a dict: {type, skill, q, args, choices|None, answer, explain, rule, show}.
answer = index into choices (multiple choice) or a list of accepted strings (typed)."""
import json, random, re, difflib
from . import grammar as G

SKILLS = ['vocab', 'class', 'agreement', 'convention', 'grammar', 'proverb', 'translation', 'sound', 'error', 'order']
QUIZ_MIX = ['vocab', 'vocab', 'vocab', 'agreement', 'agreement', 'class', 'convention', 'grammar', 'translation', 'error']
EXAM_MIX = ['vocab'] * 5 + ['class'] * 3 + ['agreement'] * 4 + ['convention'] * 5 + ['grammar'] * 4 + ['proverb'] * 1 + ['translation'] * 4 + ['sound'] * 2 + ['error'] * 1 + ['order'] * 1
OTHER_NOUNS = ['umunyeshuri', 'umubiri', 'umwarimu', 'igihugu', 'amazi', 'ubumenyi', 'umuntu', 'isi', 'ishuri']


def _classes(con):
    out = {}
    for r in con.execute('SELECT * FROM noun_classes'):
        out[r['cls']] = dict(plural=r['plural'], prefixes=json.loads(r['prefixes']), rw=json.loads(r['rw']), rn=json.loads(r['rn']))
    return out


def _nouns(con, field=None, limit=400, rnd=None):
    q = "SELECT * FROM entries WHERE status='approved' AND cls IS NOT NULL AND cls_conf='high'"
    args = []
    if field:
        q += ' AND field=?'; args.append(field)
    rows = con.execute(q + ' ORDER BY RANDOM() LIMIT ?', args + [limit]).fetchall()
    if not rows and field:
        return _nouns(con, None, limit, rnd)
    out = []
    for r in rows:
        w = G.norm(r['approved'].split('/')[0].split(' (')[0])
        if G.is_single_word(w):
            out.append(dict(id=r['id'], en=r['en'], word=w, cls=r['cls'], plural=r['plural'] or '', field=r['field']))
    return out


def _approved_words(con, field=None, n=60):
    q = "SELECT id,en,approved,field FROM entries WHERE status='approved'"
    args = []
    if field:
        q += ' AND field=?'; args.append(field)
    rows = con.execute(q + ' ORDER BY RANDOM() LIMIT ?', args + [n]).fetchall()
    out = []
    for r in rows:
        w = r['approved'].split('/')[0].split(' (')[0].strip()
        if w and not w.startswith('-') and len(w) < 30:
            out.append(dict(id=r['id'], en=G.english_clean(r['en']) or r['en'], word=w, field=r['field']))
    return out


def _mc(rnd, correct, pool, k=4):
    pool = [p for p in dict.fromkeys(pool) if p and p != correct]
    rnd.shuffle(pool)
    ch = [correct] + pool[:k - 1]
    rnd.shuffle(ch)
    return ch, ch.index(correct)


def gen_vocab(con, rnd, field=None, **kw):
    ws = _approved_words(con, field, 80)
    if len(ws) < 4:
        ws = _approved_words(con, None, 80)
    t = rnd.choice(['en_ky', 'en_ky', 'ky_en', 'rw_ky'])
    w = ws[0]
    if t == 'rw_ky':
        rw = con.execute('SELECT word FROM rw_words WHERE entry_id=?', (w['id'],)).fetchall()
        rw = [r['word'] for r in rw if r['word'].lower() != w['word'].lower() and len(r['word']) < 40]
        if rw:
            ch, a = _mc(rnd, w['word'], [x['word'] for x in ws[1:]])
            return dict(type='mc', skill='vocab', q='q_vocab_rw_ky', args=dict(x=rw[0]), choices=ch, answer=a, rule='F1',
                        explain=f'{w["en"]}: Kinyarwanda "{rw[0]}" → Ikiyando "{w["word"]}".', show=dict(entry=w['id']))
        t = 'en_ky'
    if t == 'en_ky':
        ch, a = _mc(rnd, w['word'], [x['word'] for x in ws[1:]])
        return dict(type='mc', skill='vocab', q='q_vocab_en_ky', args=dict(x=w['en']), choices=ch, answer=a, rule='F1',
                    explain=f'"{w["en"]}" = {w["word"]} (approved by the author).', show=dict(entry=w['id']))
    ch, a = _mc(rnd, w['en'], [x['en'] for x in ws[1:]])
    return dict(type='mc', skill='vocab', q='q_vocab_ky_en', args=dict(x=w['word']), choices=ch, answer=a, rule='F1',
                explain=f'{w["word"]} = "{w["en"]}".', show=dict(entry=w['id']))


def _class_label(c, C):
    return f'{c} ({"/".join(p + "-" for p in C[c]["prefixes"][-2:])})'


def gen_class(con, rnd, field=None, **kw):
    C = _classes(con)
    ns = _nouns(con, field, 60)
    n = ns[0]
    if rnd.random() < 0.5 and n['plural'] and n['plural'] != n['word']:
        stem = n['word'][3:] if len(n['word']) > 5 else n['word'][2:]
        fakes = [p + stem for p in ('imi', 'ibi', 'utu', 'ama', 'udu', 'ubu') if p + stem != n['plural']]
        ch, a = _mc(rnd, n['plural'], fakes)
        return dict(type='mc', skill='class', q='q_plural', args=dict(x=n['word']), choices=ch, answer=a, rule='K1',
                    explain=f'{n["word"]} (class {n["cls"]}) → plural {n["plural"]} (class {C[n["cls"]]["plural"]}).', show=dict(entry=n['id']))
    labels = [_class_label(c, C) for c in C if c not in (2, 4, 6, 8, 10, 13)]
    ch, a = _mc(rnd, _class_label(n['cls'], C), labels)
    return dict(type='mc', skill='class', q='q_class', args=dict(x=n['word']), choices=ch, answer=a, rule='K1',
                explain=f'{n["word"]} ("{G.english_clean(n["en"])}") is in class {n["cls"]}.', show=dict(entry=n['id']))


def gen_agreement(con, rnd, field=None, lang='rw', **kw):
    C = _classes(con)
    ns = _nouns(con, field, 60)
    n = ns[0]; c = C[n['cls']][lang]
    t = rnd.choice(['dem', 'conn', 'num'])
    others = [C[k][lang] for k in C if k != n['cls']]
    if t == 'dem':
        ch, a = _mc(rnd, c['dem'], [o['dem'] for o in others])
        bare = G.strip_augment(n['word'])
        return dict(type='mc', skill='agreement', q='q_dem', args=dict(x=bare, y=G.english_clean(n['en'])), choices=ch, answer=a, rule='K2',
                    explain=f'Class {n["cls"]}: {c["dem"]} {bare} (this {G.english_clean(n["en"])}). The noun drops its first vowel after the demonstrative.', show=dict(entry=n['id']))
    if t == 'conn':
        o = rnd.choice(OTHER_NOUNS)
        ch, a = _mc(rnd, c['conn_el'], [x['conn_el'] for x in others])
        return dict(type='mc', skill='agreement', q='q_conn', args=dict(x=n['word'], y=o), choices=ch, answer=a, rule='K3',
                    explain=f'Class {n["cls"]} takes {c["conn"]} → {n["word"]} {c["conn_el"]}{o}.', show=dict(entry=n['id']))
    if not c['one']:
        return gen_agreement(con, rnd, field, lang)
    ch, a = _mc(rnd, c['one'], [o['one'] for o in others if o['one']])
    return dict(type='mc', skill='agreement', q='q_num', args=dict(x=n['word'], y='1'), choices=ch, answer=a, rule='K5',
                explain=f'Class {n["cls"]}: {n["word"]} {c["one"]} (one {G.english_clean(n["en"])}).', show=dict(entry=n['id']))


def gen_convention(con, rnd, rule=None, codes=None, sources=('conventions', 'core', 'grammar'), skill='convention', **kw):
    q = 'SELECT * FROM rules WHERE source=?'
    rows = [r for src in sources for r in con.execute(q, (src,)).fetchall()]
    if rule:
        rows = [r for r in rows if r['code'] == rule] or rows
    if codes:
        rows = [r for r in rows if r['code'] in codes] or rows
    for _ in range(40):
        r = rnd.choice(rows)
        cols = json.loads(r['cols']); data = [x for x in json.loads(r['rows']) if len(x) >= 2]
        if len(data) < 4 or len(cols) < 2:
            continue
        j = rnd.randrange(1, min(len(cols), min(len(x) for x in data)))
        vals = [x[j] for x in data if x[j] and x[j] not in ('—', '-')]
        if len(set(vals)) < 4:
            continue
        row = rnd.choice([x for x in data if x[j] and x[j] not in ('—', '-') and x[0]])
        ch, a = _mc(rnd, row[j], vals)
        return dict(type='mc', skill=skill, q='q_convention', args=dict(r=r['code'], t=r['title'], c1=cols[0], x=row[0], c2=cols[j]),
                    choices=ch, answer=a, rule=r['code'], explain=f'Rule {r["code"]}: ' + ' '.join(re.split(r'(?<=[.!?])\s+', r['statement'])[:2]), show=dict(rule=r['code'], row=row, cols=cols))
    return gen_vocab(con, rnd)


def _norm_s(s):
    s = G.norm(s)
    s = re.sub(r'[.,!?;:"“”()]', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def gen_translation(con, rnd, field=None, level=None, mode='practice', **kw):
    q = 'SELECT * FROM sentences WHERE 1=1'
    args = []
    if field:
        q += ' AND field=?'; args.append(field)
    if level:
        q += ' AND level=?'; args.append(level)
    src = 'curated' if rnd.random() < 0.6 else 'template'
    rows = con.execute(q + ' AND source=? ORDER BY RANDOM() LIMIT 4', args + [src]).fetchall() or con.execute(
        'SELECT * FROM sentences WHERE source=? ORDER BY RANDOM() LIMIT 4', (src,)).fetchall()
    s = rows[0]
    if mode == 'quiz' and len(rows) >= 4:
        ch, a = _mc(rnd, s['ky'], [r['ky'] for r in rows[1:]])
        return dict(type='mc', skill='translation', q='q_translate', args=dict(x=s['en']), choices=ch, answer=a, rule=s['rules'],
                    explain=f'Ikiyando: {s["ky"]}', show=dict(sentence=s['id']))
    acc = [s['ky']]
    return dict(type='text', skill='translation', q='q_translate', args=dict(x=s['en']), choices=None, answer=acc, rule=s['rules'],
                explain=f'Ikiyando: {s["ky"]}' + (f' · Kinyarwanda (everyday): {s["rw"]}' if s['rw'] and s['rw'] != s['ky'] else ''), show=dict(sentence=s['id']))


def gen_sound(con, rnd, **kw):
    if rnd.random() < 0.5:
        return gen_convention(con, rnd, codes=['F4', 'F5', 'F6'])
    rows = con.execute("SELECT word FROM word_index WHERE kind='approved' AND (word LIKE '%ko%' OR word LIKE '%ku%' OR word LIKE '%ho%' OR word LIKE '%hu%') ORDER BY RANDOM() LIMIT 20").fetchall()
    for r in rows:
        w = r['word']
        m = re.search(r'(?<![sc])(k|h)(o|u)', w[2:])
        if not m:
            continue
        i = m.start() + 2
        bad = w[:i] + w[i] + 'w' + w[i + 1:]
        alt2 = w[:i] + ('g' if w[i] == 'k' else 'h') + 'w' + w[i + 1:]
        alt3 = w[:i] + w[i] + 'y' + w[i + 1:]
        ch, a = _mc(rnd, w, [bad, alt2, alt3])
        return dict(type='mc', skill='sound', q='q_sound', args=dict(x=bad), choices=ch, answer=a, rule='A2',
                    explain=f'Rule A2: kw/hw before o or u is written k/h → {w}.', show={})
    return gen_convention(con, rnd, codes=['F4', 'F5', 'F6'])


def gen_error(con, rnd, lang='rw', **kw):
    C = _classes(con)
    ns = _nouns(con, None, 40)
    for n in ns:
        c = C[n['cls']][lang]
        others = [C[k][lang] for k in C if k != n['cls'] and C[k][lang]['dem'] != c['dem']]
        o = rnd.choice(others)
        t = rnd.choice(['dem', 'conn'])
        if t == 'dem':
            words = [o['dem'], G.strip_augment(n['word']), 'ni', 'ingenzi.']
            right = f'{c["dem"]} {G.strip_augment(n["word"])} ni ingenzi.'
            bad_i = 0
        else:
            other = rnd.choice(OTHER_NOUNS)
            words = [n['word'], o['conn_el'] + other, 'ni', 'ingenzi.']
            if o['conn_el'] == c['conn_el']:
                continue
            right = f'{n["word"]} {c["conn_el"]}{other} ni ingenzi.'
            bad_i = 1
        sent = ' '.join(words)
        return dict(type='mc', skill='error', q='q_error', args=dict(x=sent[0].upper() + sent[1:]), choices=words, answer=bad_i, rule='K2' if t == 'dem' else 'K3',
                    explain=f'Correct: {right[0].upper() + right[1:]} ("{G.english_clean(n["en"])}" is class {n["cls"]}).', show=dict(entry=n['id']))
    return gen_agreement(con, rnd)


def gen_order(con, rnd, field=None, **kw):
    rows = con.execute("SELECT * FROM sentences WHERE source='curated' ORDER BY RANDOM() LIMIT 30").fetchall()
    for s in rows:
        toks = s['ky'].rstrip('.?!').split()
        if 4 <= len(toks) <= 9:
            toks_l = [t.lower() for t in toks]
            sh = toks_l[:]
            for _ in range(5):
                rnd.shuffle(sh)
                if sh != toks_l:
                    break
            return dict(type='order', skill='order', q='q_order', args=dict(x=' / '.join(sh)), choices=sh, answer=[s['ky']], rule=s['rules'],
                        explain=f'{s["ky"]} — "{s["en"]}"', show=dict(sentence=s['id']))
    return gen_translation(con, rnd)


CLASS_RT = {1: 'mu', 2: 'ba', 3: 'mu', 4: 'mi', 5: 'ri', 6: 'ma', 7: 'ki', 8: 'bi', 9: 'n', 10: 'n', 11: 'ru', 12: 'ka', 13: 'tu', 14: 'bu', 15: 'ku', 16: 'ha'}


def gen_morph(con, rnd, **kw):
    """G1: which part of the noun is the class prefix (indanganteko)?"""
    for n in _nouns(con, None, 30):
        rt = CLASS_RT.get(n['cls'])
        if not rt or n['cls'] in (5, 9, 10):
            continue
        stem = G.strip_augment(n['word'])
        ch, a = _mc(rnd, rt, [v for v in set(CLASS_RT.values()) if v != rt])
        return dict(type='mc', skill='grammar', q='q_morph', args=dict(x=n['word']), choices=ch, answer=a, rule='R1',
                    explain=f'{n["word"]} = {n["word"][0]} (indomo) + {rt} (indanganteko, class {n["cls"]}) + stem. Ki/ka/ku/tu are written gi/ga/gu/du before a voiceless consonant (Dahl).',
                    show=dict(entry=n['id']))
    return gen_convention(con, rnd, sources=('grammar',), skill='grammar')


def gen_soundrule(con, rnd, **kw):
    """G2: join the parts and apply the sound rule."""
    r = con.execute('SELECT * FROM sound_items ORDER BY RANDOM() LIMIT 1').fetchone()
    if not r:
        return gen_convention(con, rnd, sources=('grammar',), skill='grammar')
    wrong = json.loads(r['wrong'])
    naive = r['parts'].split(' (')[0].replace('-', '')
    ch, a = _mc(rnd, r['right_form'], wrong + [naive], k=min(4, 1 + len({*wrong, naive} - {r['right_form']})))
    return dict(type='mc', skill='grammar', q='q_soundrule', args=dict(x=r['parts']), choices=ch, answer=a, rule=r['rule'],
                explain=f'{r["parts"]} → {r["right_form"]} ({r["why"]}).', show={})


def gen_grammar(con, rnd, **kw):
    k = rnd.random()
    if k < 0.3:
        return gen_soundrule(con, rnd)
    if k < 0.5:
        return gen_morph(con, rnd)
    return gen_convention(con, rnd, sources=('grammar',), skill='grammar')


def gen_proverb(con, rnd, **kw):
    rows = con.execute("SELECT * FROM proverbs WHERE kind='umugani mugufi' ORDER BY RANDOM() LIMIT 4").fetchall()
    if len(rows) < 4:
        return gen_grammar(con, rnd)
    p = rows[0]
    if rnd.random() < 0.5:
        ch, a = _mc(rnd, p['en'], [r['en'] for r in rows[1:]])
        return dict(type='mc', skill='proverb', q='q_proverb_meaning', args=dict(x=p['rw']), choices=ch, answer=a, rule='R11',
                    explain=f'{p["rw"]} — {p["en"]} ({p["rw_meaning"]})', show={})
    toks = p['rw'].rstrip('.').split()
    last = toks[-1]
    pool = [r['rw'].rstrip('.').split()[-1] for r in con.execute("SELECT rw FROM proverbs WHERE kind='umugani mugufi' ORDER BY RANDOM() LIMIT 8")]
    ch, a = _mc(rnd, last, [w for w in pool if w != last])
    return dict(type='mc', skill='proverb', q='q_proverb_complete', args=dict(x=' '.join(toks[:-1]) + ' …'), choices=ch, answer=a, rule='R11',
                explain=f'{p["rw"]} — {p["en"]}', show={})


GEN = dict(grammar=gen_grammar, proverb=gen_proverb, vocab=gen_vocab, **{'class': gen_class}, agreement=gen_agreement, convention=gen_convention, translation=gen_translation,
           sound=gen_sound, error=gen_error, order=gen_order)


def make_items(con, skill, n=10, level=None, field=None, rule=None, seed=None, mode='practice', lang='rw'):
    rnd = random.Random(seed)
    if skill == 'mixed':
        plan = (EXAM_MIX if n >= 30 else QUIZ_MIX)[:n]
        rnd.shuffle(plan)
    elif skill == 'rule' and rule:
        plan = ['rule'] * n
    else:
        plan = [skill] * n
    items, seen = [], set()
    for sk in plan:
        for _ in range(6):
            if sk == 'rule':
                it = gen_convention(con, rnd, rule=rule)
            else:
                it = GEN[sk](con, rnd, field=field, level=level, mode=mode, lang=lang)
            key = json.dumps([it['q'], it['args']], ensure_ascii=False)
            if key not in seen:
                seen.add(key); break
        items.append(it)
    return items


def grade(item, given):
    """Return (credit 0..1, verdict 'correct'|'almost'|'wrong', detail dict)."""
    if item['type'] == 'mc':
        try:
            ok = int(given) == int(item['answer'])
        except (TypeError, ValueError):
            ok = False
        return (1.0 if ok else 0.0), ('correct' if ok else 'wrong'), {}
    g = _norm_s(str(given) if given is not None else '')
    best, best_r, best_a = 0, 0.0, item['answer'][0]
    for a in item['answer']:
        na = _norm_s(a)
        if g == na:
            return 1.0, 'correct', {}
        r = difflib.SequenceMatcher(None, g.split(), na.split()).ratio()
        if r > best_r:
            best_r, best_a = r, a
    exp, got = _norm_s(best_a).split(), g.split()
    diff = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, got, exp).get_opcodes():
        if op == 'equal':
            diff.append({'op': 'eq', 'text': ' '.join(got[i1:i2])})
        else:
            if i2 > i1: diff.append({'op': 'del', 'text': ' '.join(got[i1:i2])})
            if j2 > j1: diff.append({'op': 'ins', 'text': ' '.join(exp[j1:j2])})
    if best_r >= 0.8:
        return 0.5, 'almost', {'diff': diff, 'ratio': round(best_r, 2)}
    return 0.0, 'wrong', {'diff': diff, 'ratio': round(best_r, 2)}


def public(item):
    """The item without its answer, for the browser."""
    return {k: v for k, v in item.items() if k not in ('answer', 'explain')}

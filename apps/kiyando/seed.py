"""Build the Kiyando Teacher database from data/*.json.gz.
Content tables are rebuilt every time; user tables are kept. Demo users are (re)created.
Usage: python seed.py [--no-demo]"""
import secrets, gzip, json, os, sys, random, datetime, re
from werkzeug.security import generate_password_hash
from kiyando.db import connect, CONTENT_SCHEMA, CONTENT_TABLES, USER_SCHEMA, DB_PATH
from kiyando import grammar as G

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')


def load(name):
    with gzip.open(os.path.join(DATA, name), 'rt', encoding='utf-8') as f:
        return json.load(f)


def data_version():
    import hashlib
    h = hashlib.sha1()
    for f in sorted(os.listdir(DATA)):
        if f.endswith('.gz'):
            with open(os.path.join(DATA, f), 'rb') as fh:
                h.update(fh.read())
    return h.hexdigest()[:16]


def build_content(con):
    cur = con.cursor()
    for t in CONTENT_TABLES:
        cur.execute(f'DROP TABLE IF EXISTS {t}')
    cur.executescript(CONTENT_SCHEMA)

    # noun classes
    NC = load('noun_classes.json.gz')
    for c in NC:
        cur.execute('INSERT INTO noun_classes VALUES (?,?,?,?,?,?,?)', (c['cls'], c['plural'], json.dumps(c['prefixes']), c['example'], c['gloss'],
                                                                         json.dumps(c['rw'], ensure_ascii=False), json.dumps(c['rn'], ensure_ascii=False)))
    ncls = {c['cls']: c for c in NC}

    # vocabulary
    V = load('vocab.json.gz')
    sup = load('superseded.json.gz')
    supw = {s['word'] for s in sup}
    idx = []
    for i, e in enumerate(V, 1):
        ap = e['approved']
        status = 'approved' if ap else ('proposed' if e['co'] else 'everyday')
        cls_all, conf, plural = (), 'none', ''
        main = ap.split('/')[0].strip() if ap else ''
        if main and G.is_single_word(main):
            cls_all, conf = G.classify(main, e['ap_plural'])
            if cls_all:
                pl = G.norm(e['ap_plural']).split('/')[0].strip()
                plural = pl if G.is_single_word(pl) else G.derive_plural(main, cls_all[0])
        cur.execute('INSERT INTO entries VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                    (i, e['en'], e['en'].lower(), e['field'] or 'General', status, ap, e['ap_plural'], e['ap_source'],
                     cls_all[0] if cls_all else None, ','.join(map(str, cls_all)), conf, plural))
        for w in e['rw']:
            cur.execute('INSERT INTO rw_words VALUES (?,?)', (i, w))
            if G.is_single_word(w): idx.append((G.norm(w), 'everyday_rw', i, ''))
        for w in e['rn']:
            cur.execute('INSERT INTO rn_words VALUES (?,?)', (i, w))
            if G.is_single_word(w): idx.append((G.norm(w), 'everyday_rn', i, ''))
        for c in e['co']:
            cur.execute('INSERT INTO alts(entry_id,alt,word,plural,def,root,field) VALUES (?,?,?,?,?,?,?)',
                        (i, c['alt'], c['word'], c['plural'], c['def'], c['root'], c['field']))
            if c['word'] not in supw:
                idx.append((G.norm(c['word']), 'proposed', i, c['alt']))
                if c['plural'] and G.is_single_word(c['plural']): idx.append((G.norm(c['plural']), 'proposed', i, c['alt'] + ' plural'))
        if ap:
            for form in re.split(r'\s*/\s*|\s*\|\s*', ap):
                form = form.strip()
                if not form: continue
                base = form.split(' (')[0].strip()
                if G.is_single_word(base): idx.append((G.norm(base), 'approved', i, ''))
                elif base.startswith('-'): idx.append((G.norm(base), 'approved_stem', i, ''))
            if plural: idx.append((plural, 'approved', i, 'plural'))
        en1 = e['en'].lower()
        if re.fullmatch(r'[a-z]{3,}', en1): idx.append((en1, 'english', i, ''))
    for s in sup:
        cur.execute('INSERT INTO superseded VALUES (?,?,?,?)', (s['word'], s['concept'], s['now'], s['date']))
        idx.append((s['word'], 'superseded', None, s['now']))
    cur.executemany('INSERT INTO word_index VALUES (?,?,?,?)', idx)

    # rules: core lessons + conventions
    ordn = 0
    for r in load('core_lessons.json.gz'):
        ordn += 1
        cur.execute('INSERT INTO rules VALUES (?,?,?,?,?,?,?,?,?,?,?)', (r['code'], r['part'], r['part_name'], r['title'], r['statement'], r.get('statement_rw', ''),
                    json.dumps(r['notes'], ensure_ascii=False), json.dumps(r['cols'], ensure_ascii=False), json.dumps(r['rows'], ensure_ascii=False), ordn, 'core'))
    for r in load('conventions.json.gz'):
        ordn += 1
        cur.execute('INSERT INTO rules VALUES (?,?,?,?,?,?,?,?,?,?,?)', (r['code'], r['part'], r['part_name'], r['title'], r['statement'], '',
                    json.dumps(r['notes'], ensure_ascii=False), json.dumps(r['cols'], ensure_ascii=False), json.dumps(r['rows'], ensure_ascii=False), ordn, 'conventions'))
    for r in load('grammar_reb.json.gz'):
        ordn += 1
        cur.execute('INSERT INTO rules VALUES (?,?,?,?,?,?,?,?,?,?,?)', (r['code'], r['part'], r['part_name'], r['title'], r['statement'], r.get('statement_rw', ''),
                    json.dumps(r['notes'], ensure_ascii=False), json.dumps(r['cols'], ensure_ascii=False), json.dumps(r['rows'], ensure_ascii=False), ordn, 'grammar'))

    # check rules, ui strings, templates
    for r in load('check_rules.json.gz') + load('check_rules_reb.json.gz'):
        cur.execute('INSERT INTO check_rules VALUES (?,?,?,?,?,?,?,?)', (r['code'], r['kind'], r['pattern'], r['severity'], r['rule_ref'], r['msg_en'], r['msg_rw'], r['fix']))
    for k, v in load('ui_strings.json.gz').items():
        for lang, txt in zip(('en', 'rw', 'rn', 'ky'), v):
            cur.execute('INSERT INTO ui_strings VALUES (?,?,?)', (k, lang, txt))
    T = load('templates.json.gz')
    for t in T:
        cur.execute('INSERT INTO templates VALUES (?,?,?,?,?,?,?)', (t['id'], t['level'], t['rule'], t['en'], t['rw'], t['rn'], t.get('needs', '')))

    # curated sentences
    n = 0
    for s in load('sentences.json.gz') + load('sentences_reb.json.gz'):
        cur.execute('INSERT INTO sentences(field,level,rules,en,rw,rn,ky,source,rn_reviewed,entry_id,template) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                    (s['field'], s['level'], s['rules'], s['en'], s['rw'], s['rn'], s['ky'], 'curated', 0, None, ''))
        n += 1

    # template sentences for every approved noun with a known class
    rows = cur.execute("SELECT id,en,approved,plural,cls,cls_all,cls_conf,field FROM entries WHERE status='approved' AND cls IS NOT NULL AND cls_conf IN ('high','medium')").fetchall()
    gen = 0
    for (eid, en, ap, pl, cls, call, conf, field) in rows:
        noun = G.norm(ap.split('/')[0].split(' (')[0])
        c = ncls[cls]; pc = ncls.get(c['plural']) if c['plural'] else None
        E = G.english_clean(en)
        abstract = field == 'Mathematics' or re.search(r'(ism|osis|emia|aemia|tion|ity|ness|ence|ance|ology|sis|ment|ing|ure|cy|ics)$', E.lower()) is not None
        for t in T:
            if abstract and t['id'] in ('where', 'here', 'see', 'thisbig', 'these'): continue
            if t.get('needs') == 'plural' and not (pl and pc): continue
            vals = {}
            ok = True
            for lang in ('rw', 'rn'):
                a = c[lang]; pa = pc[lang] if pc else {}
                if t['id'] == 'one' and not a['one']: ok = False
                vals[lang] = dict(N=noun, n=G.strip_augment(noun), P=pl, p=G.strip_augment(pl) if pl else '', dem=a['dem'], conn_el=a['conn_el'],
                                  big=G.adj_form(a['adj']), sp=a['sp'], poss=a['poss'], one=a['one'], pdem=pa.get('dem', ''), ptwo=pa.get('two', ''), E=E)
            if not ok: continue
            def fill(tpl, v):
                out = tpl
                for k, val in v.items():
                    out = out.replace('{' + k + '}', val)
                return out[0].upper() + out[1:] if out and out[0].islower() and t['id'] not in ('one', 'two', 'of_teacher', 'of_student', 'ours', 'every') else out
            en_s = t['en'].replace('{E}', E).replace('{Ep}', G.english_plural(en)).replace('{N}', noun)
            if t['id'] == 'this': en_s = 'This is ' + G.article(en) + '.'
            rw_s, rn_s = fill(t['rw'], vals['rw']), fill(t['rn'], vals['rn'])
            cur.execute('INSERT INTO sentences(field,level,rules,en,rw,rn,ky,source,rn_reviewed,entry_id,template) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                        (field, t['level'], t['rule'], en_s, '', rn_s, rw_s, 'template', 0, eid, t['id']))
            gen += 1
    # proverbs, readings, sound-rule items, sources, Kinyarwanda corpus word list
    PV = load('proverbs.json.gz')
    for p in PV['proverbs'] + PV['insigamigani']:
        cur.execute('INSERT INTO proverbs(rw,en,rw_meaning,kind,source) VALUES (?,?,?,?,?)', (p['rw'], p.get('en', ''), p.get('rw_meaning', ''), p['kind'], p['source']))
    for r in load('readings.json.gz'):
        cur.execute('INSERT INTO readings VALUES (?,?,?,?,?,?,?)', (r['code'], r['title'], r['kind'], r['author'], r['intro_en'], r['intro_rw'], r['text']))
    for it in load('sound_items.json.gz'):
        cur.execute('INSERT INTO sound_items(parts,right_form,wrong,rule,why) VALUES (?,?,?,?,?)', (it['parts'], it['right'], json.dumps(it['wrong'], ensure_ascii=False), it['rule'], it['why']))
    CO = load('rw_corpus.json.gz')
    for f, title in CO['sources'].items():
        cur.execute('INSERT INTO sources(file,title,used_for) VALUES (?,?,?)', (f, title, 'word list (spell-check), grammar topics' if 'REB' in title else 'word list (spell-check)'))
    # function words that look English (connective + o: two, wo, yo ...) or are short grammar words
    FW = ['wo', 'bo', 'yo', 'ryo', 'cyo', 'byo', 'zo', 'rwo', 'ko', 'two', 'bwo', 'kwo', 'ho', 'mo', 'co', 'vyo', 'nde', 'iki', 'ese', 'nta', 'buri', 'kandi', 'ariko', 'cyangwa', 'kuko', 'ngo', 'naho', 'ndetse', 'nka', 'nk', 'mbere', 'nyuma', 'hano', 'ngaha', 'cane', 'cyane', 'vuba', 'kare', 'ejo', 'none', 'uyu', 'uwo', 'uriya']
    cur.executemany('INSERT INTO word_index VALUES (?,?,?,?)', [(w, 'everyday_rw', None, 'function') for w in FW])
    # verb roots from infinitives (ku-/gu-/kw-) in the dictionary and the corpus: lets the checker recognise conjugated verbs
    inf = set()
    for (w,) in cur.execute("SELECT word FROM rw_words UNION SELECT word FROM rn_words"):
        w = G.norm(w)
        if G.is_single_word(w): inf.add(w)
    inf |= set(CO['words'])
    roots = set()
    for w in inf:
        if re.fullmatch(r'(ku|gu|kw)[a-z]{2,}a', w):
            r = w[2:-1]
            if len(r) >= 2: roots.add(r)
    cur.executemany('INSERT INTO verb_roots VALUES (?)', [(r,) for r in sorted(roots)])
    have = {r[0] for r in cur.execute('SELECT DISTINCT word FROM word_index')}
    corp = [(w, 'everyday_rw', None, 'corpus') for w in CO['words'] if w not in have]
    cur.executemany('INSERT INTO word_index VALUES (?,?,?,?)', corp)
    stats = dict(entries=len(V), approved=cur.execute("SELECT COUNT(*) FROM entries WHERE status='approved'").fetchone()[0],
                 proposed=cur.execute("SELECT COUNT(*) FROM entries WHERE status='proposed'").fetchone()[0],
                 alts=cur.execute('SELECT COUNT(*) FROM alts').fetchone()[0], rules=ordn, sentences=n + gen, proverbs=len(PV['proverbs']), insigamigani=len(PV['insigamigani']), corpus_words=len(CO['words']), corpus_new=len(corp), verb_roots=len(roots), curated=n, generated=gen,
                 data_version=data_version(), built=datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).isoformat(timespec='seconds'))
    for k, v in stats.items():
        cur.execute('INSERT INTO meta VALUES (?,?)', (k, str(v)))
    con.commit()
    return stats


DEMO = [
    ('uwase', 'Uwase Aline (demo)', 'Rwanda', 'rw', 0.82),
    ('ndayishimiye', 'Ndayishimiye Eric (demo)', 'Burundi', 'rn', 0.74),
    ('mugisha', 'Mugisha Jean de Dieu (demo)', 'Rwanda', 'en', 0.63),
    ('irakoze', 'Irakoze Divine (demo)', 'Burundi', 'rn', 0.88),
    ('ishimwe', 'Ishimwe Claudine (demo)', 'Rwanda', 'ky', 0.55),
    ('habimana', 'Habimana Patrick (demo)', 'Rwanda', 'en', 0.69),
]


def build_users(con, demo=True):
    con.executescript(USER_SCHEMA)
    if not demo:
        return
    from kiyando import exercises as X
    cur = con.cursor()
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    ids = [r[0] for r in cur.execute('SELECT id FROM users WHERE is_demo=1')]
    if ids:
        q = ','.join('?' * len(ids))
        att = [r[0] for r in cur.execute(f'SELECT id FROM attempts WHERE user_id IN ({q})', ids)]
        if att:
            cur.execute(f"DELETE FROM attempt_items WHERE attempt_id IN ({','.join('?' * len(att))})", att)
        cur.execute(f'DELETE FROM attempts WHERE user_id IN ({q})', ids)
        cur.execute(f'DELETE FROM mastery WHERE user_id IN ({q})', ids)
        cur.execute(f'DELETE FROM users WHERE id IN ({q})', ids)
    t_pw = os.environ.get('KIYANDO_TEACHER_PASSWORD') or secrets.token_urlsafe(16)
    cur.execute('INSERT INTO users(username,full_name,role,pw_hash,lang,country,created,is_demo) VALUES (?,?,?,?,?,?,?,1)',
                ('mwarimu', 'Mwarimu (demo teacher)', 'teacher', generate_password_hash(t_pw), 'en', 'Rwanda', now.isoformat()))
    rnd = random.Random(2026)
    for uname, name, country, lang, skill in DEMO:
        cur.execute('INSERT INTO users(username,full_name,role,pw_hash,lang,country,created,is_demo) VALUES (?,?,?,?,?,?,?,1)',
                    (uname, name, 'student', generate_password_hash('demo2026'), lang, country, (now - datetime.timedelta(days=30)).isoformat()))
        uid = cur.lastrowid
        xp = 0
        for d in range(rnd.randint(8, 18)):
            day = now - datetime.timedelta(days=rnd.randint(0, 28), hours=rnd.randint(0, 12))
            kind = rnd.choice(['practice', 'practice', 'quiz', 'quiz', 'exam'])
            sk = rnd.choice(X.SKILLS) if kind == 'practice' else 'mixed'
            n = {'practice': 10, 'quiz': 10, 'exam': 30}[kind]
            items = X.make_items(con, sk, n, level=None, seed=rnd.randint(0, 10 ** 9))
            cur.execute('INSERT INTO attempts(user_id,kind,skill,level,field,started,finished,score,total) VALUES (?,?,?,?,?,?,?,?,?)',
                        (uid, kind, sk, '', '', day.isoformat(), (day + datetime.timedelta(minutes=n)).isoformat(), 0, len(items)))
            aid = cur.lastrowid; score = 0
            for k, it in enumerate(items):
                p = skill + (0.1 if it['skill'] in ('vocab', 'class') else -0.08 if it['skill'] in ('translation', 'convention') else 0)
                ok = rnd.random() < p
                score += 1 if ok else 0
                cur.execute('INSERT INTO attempt_items(attempt_id,n,item,given,is_correct,credit,skill,rule_ref,answered) VALUES (?,?,?,?,?,?,?,?,?)',
                            (aid, k, json.dumps(it, ensure_ascii=False), '(demo)', 1 if ok else 0, 1.0 if ok else 0.0, it['skill'], it.get('rule', ''), day.isoformat()))
                cur.execute('INSERT INTO mastery VALUES (?,?,?,?) ON CONFLICT(user_id,skill) DO UPDATE SET correct=correct+excluded.correct, total=total+1',
                            (uid, it['skill'], 1.0 if ok else 0.0, 1))
            cur.execute('UPDATE attempts SET score=? WHERE id=?', (score, aid))
            xp += score * 10
        cur.execute('UPDATE users SET xp=?, streak=?, last_day=? WHERE id=?', (xp, rnd.randint(1, 9), now.date().isoformat(), uid))
    con.commit()


if __name__ == '__main__':
    con = connect()
    print('Database:', DB_PATH)
    print(build_content(con))
    build_users(con, demo='--no-demo' not in sys.argv)
    print('users:', con.execute('SELECT COUNT(*) FROM users').fetchone()[0])

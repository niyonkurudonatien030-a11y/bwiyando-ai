"""Kiyando Teacher — an online teacher for the grammar and vocabulary of Ikiyando.
Flask + SQLite. All language data and all checks live in the database (see seed.py)."""
import os, json, random, secrets, datetime, math, functools
from flask import Flask, render_template, request, redirect, url_for, session, abort, jsonify, flash, g
from werkzeug.security import generate_password_hash, check_password_hash
from kiyando.db import get_db, close_db, jl, connect, DB_PATH
from kiyando import exercises as X
from kiyando.checker import Checker
from kiyando import grammar as G

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.teardown_appcontext(close_db)
LANGS = [('en', 'English'), ('rw', 'Kinyarwanda'), ('rn', 'Kirundi'), ('ky', 'Ikiyando')]
PER_PAGE = 40


def now():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


# ------------------------------------------------------------------ helpers
@app.before_request
def load_user():
    g.user = None
    uid = session.get('uid')
    if uid:
        g.user = get_db().execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    g.lang = session.get('lang') or (g.user['lang'] if g.user else 'en')
    if 'csrf' not in session:
        session['csrf'] = secrets.token_hex(16)
    if request.method == 'POST':
        tok = request.form.get('csrf') or request.headers.get('X-CSRF')
        if tok != session.get('csrf'):
            abort(400, 'Invalid form token. Reload the page and try again.')


_ui_cache = {}


def t(key, **kw):
    lang = g.get('lang', 'en')
    if (key, lang) not in _ui_cache:
        r = get_db().execute('SELECT text FROM ui_strings WHERE key=? AND lang=?', (key, lang)).fetchone()
        if not r and lang != 'en':
            r = get_db().execute("SELECT text FROM ui_strings WHERE key=? AND lang='en'", (key,)).fetchone()
        _ui_cache[(key, lang)] = r['text'] if r else key
    s = _ui_cache[(key, lang)]
    for k, v in kw.items():
        s = s.replace('{' + k + '}', str(v))
    return s


@app.context_processor
def inject():
    return dict(t=t, LANGS=LANGS, user=g.get('user'), lang=g.get('lang', 'en'), csrf=session.get('csrf'), jl=jl)


def login_required(f):
    @functools.wraps(f)
    def w(*a, **k):
        if not g.user:
            flash(t('login_needed'))
            return redirect(url_for('login', next=request.script_root + request.path))
        return f(*a, **k)
    return w


def teacher_required(f):
    @functools.wraps(f)
    def w(*a, **k):
        if not g.user or g.user['role'] != 'teacher':
            abort(403)
        return f(*a, **k)
    return w


def meta():
    return {r['key']: r['value'] for r in get_db().execute('SELECT * FROM meta')}


def fields():
    return [r['field'] for r in get_db().execute("SELECT field, COUNT(*) c FROM entries WHERE status='approved' GROUP BY field ORDER BY c DESC")]


# ------------------------------------------------------------------ pages
@app.route('/')
def home():
    db = get_db()
    m = meta()
    sample = db.execute("SELECT * FROM sentences WHERE source='curated' ORDER BY RANDOM() LIMIT 3").fetchall()
    word = db.execute("SELECT * FROM entries WHERE status='approved' AND cls IS NOT NULL ORDER BY RANDOM() LIMIT 1").fetchone()
    return render_template('home.html', m=m, sample=sample, word=word)


@app.route('/lang/<code>')
def set_lang(code):
    if code in dict(LANGS):
        session['lang'] = code
        if g.user:
            db = get_db(); db.execute('UPDATE users SET lang=? WHERE id=?', (code, g.user['id'])); db.commit()
    return redirect(request.referrer or url_for('home'))


@app.route('/about')
def about():
    return render_template('about.html', m=meta(), sources=get_db().execute('SELECT * FROM sources ORDER BY id').fetchall())


# ------------------------------------------------------------------ auth
@app.route('/login', methods=['GET', 'POST'])
def login():
    db = get_db()
    if request.method == 'POST':
        u = db.execute('SELECT * FROM users WHERE username=?', (request.form.get('username', '').strip().lower(),)).fetchone()
        if u and check_password_hash(u['pw_hash'], request.form.get('password', '')):
            session.clear(); session['uid'] = u['id']; session['lang'] = u['lang']; session['csrf'] = secrets.token_hex(16)
            nxt = request.args.get('next') or ''
            if not nxt.startswith(request.script_root + '/') or nxt.startswith('//') or '\\' in nxt:   # only pages of this app
                nxt = url_for('dashboard' if u['role'] == 'student' else 'teacher')
            return redirect(nxt)
        flash(t('bad_login'))
    demos = [d for d in db.execute('SELECT username, full_name, role, country FROM users WHERE is_demo=1 ORDER BY role DESC, id') if may_open_demo(d)]
    return render_template('login.html', demos=demos)


def may_open_demo(u):
    """The teacher page shows every student's results, so inside Bwiyando AI only the owner opens it with one click."""
    return u['role'] != 'teacher' or request.environ.get('bwiyando.owner', True)


@app.route('/demo/<username>', methods=['POST'])
def demo_login(username):
    u = get_db().execute('SELECT * FROM users WHERE username=? AND is_demo=1', (username,)).fetchone()
    if not u or not may_open_demo(u):
        abort(404)
    session.clear(); session['uid'] = u['id']; session['lang'] = u['lang']; session['csrf'] = secrets.token_hex(16)
    return redirect(url_for('dashboard' if u['role'] == 'student' else 'teacher'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        un = request.form.get('username', '').strip().lower()
        pw = request.form.get('password', '')
        name = request.form.get('full_name', '').strip()[:80]
        if not (3 <= len(un) <= 30 and un.isalnum() and len(pw) >= 6 and name):
            flash('Username: 3–30 letters/digits; password: at least 6 characters; name required.')
            return render_template('register.html')
        db = get_db()
        try:
            db.execute('INSERT INTO users(username,full_name,role,pw_hash,lang,country,created) VALUES (?,?,?,?,?,?,?)',
                       (un, name, 'student', generate_password_hash(pw), g.lang, request.form.get('country', '')[:40], now().isoformat()))
            db.commit()
        except Exception:
            flash('That username is taken.')
            return render_template('register.html')
        u = db.execute('SELECT * FROM users WHERE username=?', (un,)).fetchone()
        session['uid'] = u['id']
        return redirect(url_for('dashboard'))
    return render_template('register.html')


@app.route('/logout', methods=['POST'])
def logout():
    lang = session.get('lang')
    session.clear(); session['lang'] = lang
    return redirect(url_for('home'))


# ------------------------------------------------------------------ lessons
@app.route('/learn')
def learn():
    rows = get_db().execute('SELECT code, part, part_name, title FROM rules ORDER BY ord').fetchall()
    parts = []
    for r in rows:
        if not parts or parts[-1]['part'] != r['part']:
            parts.append(dict(part=r['part'], name=r['part_name'], rules=[]))
        parts[-1]['rules'].append(r)
    return render_template('learn.html', parts=parts)


@app.route('/learn/<code>')
def lesson(code):
    db = get_db()
    r = db.execute('SELECT * FROM rules WHERE code=?', (code,)).fetchone()
    if not r:
        abort(404)
    sents = db.execute("SELECT * FROM sentences WHERE (','||rules||',') LIKE ? ORDER BY source, RANDOM() LIMIT 12", (f'%,{code},%',)).fetchall()
    order = [x['code'] for x in db.execute('SELECT code FROM rules ORDER BY ord')]
    i = order.index(code)
    nc = db.execute('SELECT * FROM noun_classes ORDER BY cls').fetchall() if code in ('K1', 'K2', 'K3', 'K4', 'K5') else []
    return render_template('lesson.html', r=r, cols=jl(r['cols'], []), rows=jl(r['rows'], []), notes=jl(r['notes'], []), sents=sents,
                           prev=order[i - 1] if i else None, nxt=order[i + 1] if i + 1 < len(order) else None, nc=nc)


# ------------------------------------------------------------------ vocabulary
@app.route('/vocab')
def vocab():
    db = get_db()
    q = request.args.get('q', '').strip().lower()
    field = request.args.get('field', '')
    status = request.args.get('status', 'approved')
    page = max(1, int(request.args.get('page', 1) or 1))
    where, args = [], []
    if status in ('approved', 'proposed', 'everyday'):
        where.append('e.status=?'); args.append(status)
    if field:
        where.append('e.field=?'); args.append(field)
    if q:
        where.append('(e.en_lc LIKE ? OR e.id IN (SELECT entry_id FROM word_index WHERE word LIKE ?))'); args += [q + '%', q + '%']
    sql = ' WHERE ' + ' AND '.join(where) if where else ''
    total = db.execute('SELECT COUNT(*) FROM entries e' + sql, args).fetchone()[0]
    rows = db.execute('SELECT e.* FROM entries e' + sql + ' ORDER BY (e.en_lc=?) DESC, e.en_lc LIMIT ? OFFSET ?', args + [q, PER_PAGE, (page - 1) * PER_PAGE]).fetchall()
    extra = {}
    for r in rows:
        extra[r['id']] = dict(rw=[x['word'] for x in db.execute('SELECT word FROM rw_words WHERE entry_id=? LIMIT 3', (r['id'],))],
                              rn=[x['word'] for x in db.execute('SELECT word FROM rn_words WHERE entry_id=? LIMIT 3', (r['id'],))],
                              alts=db.execute('SELECT alt, word FROM alts WHERE entry_id=? LIMIT 3', (r['id'],)).fetchall())
    return render_template('vocab.html', rows=rows, extra=extra, total=total, page=page, pages=max(1, math.ceil(total / PER_PAGE)),
                           q=q, field=field, status=status, fields=fields())


@app.route('/vocab/<int:eid>')
def entry(eid):
    db = get_db()
    e = db.execute('SELECT * FROM entries WHERE id=?', (eid,)).fetchone()
    if not e:
        abort(404)
    alts = db.execute('SELECT * FROM alts WHERE entry_id=? ORDER BY field, alt', (eid,)).fetchall()
    rw = db.execute('SELECT word FROM rw_words WHERE entry_id=?', (eid,)).fetchall()
    rn = db.execute('SELECT word FROM rn_words WHERE entry_id=?', (eid,)).fetchall()
    sents = db.execute('SELECT * FROM sentences WHERE entry_id=? ORDER BY level LIMIT 14', (eid,)).fetchall()
    if e['approved']:
        w = G.norm(e['approved'].split('/')[0].split(' (')[0])
        sents = list(sents) + list(db.execute("SELECT * FROM sentences WHERE source='curated' AND (' '||lower(ky)||' ') LIKE ? LIMIT 6", (f'% {w}%',)))
    nc = db.execute('SELECT * FROM noun_classes WHERE cls=?', (e['cls'],)).fetchone() if e['cls'] else None
    return render_template('entry.html', e=e, alts=alts, rw=rw, rn=rn, sents=sents, nc=nc)


# ------------------------------------------------------------------ sentences
@app.route('/proverbs')
def proverbs():
    db = get_db()
    pv = db.execute("SELECT * FROM proverbs WHERE kind='umugani mugufi' ORDER BY id").fetchall()
    ins = db.execute("SELECT * FROM proverbs WHERE kind='insigamigani' ORDER BY rw").fetchall()
    return render_template('proverbs.html', pv=pv, ins=ins)


@app.route('/readings')
@app.route('/readings/<code>')
def readings(code=None):
    db = get_db()
    rows = db.execute('SELECT * FROM readings ORDER BY rowid').fetchall()
    cur = None
    if code:
        cur = db.execute('SELECT * FROM readings WHERE code=?', (code,)).fetchone()
        if not cur:
            abort(404)
    return render_template('readings.html', rows=rows, cur=cur)


@app.route('/sentences')
def sentences():
    db = get_db()
    field = request.args.get('field', ''); level = request.args.get('level', ''); source = request.args.get('source', 'curated')
    q = request.args.get('q', '').strip()
    page = max(1, int(request.args.get('page', 1) or 1))
    where, args = [], []
    if field: where.append('field=?'); args.append(field)
    if level: where.append('level=?'); args.append(level)
    if source in ('curated', 'template'): where.append('source=?'); args.append(source)
    if q: where.append('(en LIKE ? OR ky LIKE ? OR rw LIKE ? OR rn LIKE ?)'); args += [f'%{q}%'] * 4
    sql = ' WHERE ' + ' AND '.join(where) if where else ''
    total = db.execute('SELECT COUNT(*) FROM sentences' + sql, args).fetchone()[0]
    rows = db.execute('SELECT * FROM sentences' + sql + ' ORDER BY level, field, id LIMIT ? OFFSET ?', args + [PER_PAGE, (page - 1) * PER_PAGE]).fetchall()
    sfields = [r['field'] for r in db.execute('SELECT DISTINCT field FROM sentences ORDER BY field')]
    return render_template('sentences.html', rows=rows, total=total, page=page, pages=max(1, math.ceil(total / PER_PAGE)),
                           field=field, level=level, source=source, q=q, sfields=sfields)


# ------------------------------------------------------------------ checker
@app.route('/checker', methods=['GET', 'POST'])
def checker():
    text = request.form.get('text', '') if request.method == 'POST' else request.args.get('text', '')
    res = Checker(get_db(), g.lang).check(text[:5000]) if text else None
    return render_template('checker.html', text=text, res=res)


@app.route('/api/check', methods=['POST'])
def api_check():
    data = request.get_json(silent=True) or {}
    return jsonify(Checker(get_db(), g.lang).check((data.get('text') or '')[:5000]))


# ------------------------------------------------------------------ practice / quiz / exam
def new_attempt(kind, skill, n, level='', field='', rule='', minutes=None):
    db = get_db()
    mode = 'quiz' if kind == 'quiz' else 'practice'
    items = X.make_items(db, skill, n, level=level or None, field=field or None, rule=rule or None, seed=secrets.randbits(48), mode=mode,
                         lang='rn' if g.lang == 'rn' else 'rw')
    started = now()
    deadline = (started + datetime.timedelta(minutes=minutes)).isoformat() if minutes else None
    cur = db.execute('INSERT INTO attempts(user_id,kind,skill,level,field,rule,started,score,total,deadline) VALUES (?,?,?,?,?,?,?,?,?,?)',
                     (g.user['id'], kind, skill, level, field, rule, started.isoformat(), 0, len(items), deadline))
    aid = cur.lastrowid
    for i, it in enumerate(items):
        db.execute('INSERT INTO attempt_items(attempt_id,n,item,skill,rule_ref) VALUES (?,?,?,?,?)', (aid, i, json.dumps(it, ensure_ascii=False), it['skill'], it.get('rule', '')))
    db.commit()
    return aid


@app.route('/practice', methods=['GET', 'POST'])
@login_required
def practice():
    if request.method == 'POST':
        skill = request.form.get('skill', 'vocab')
        rule = request.form.get('rule', '')
        if skill not in X.SKILLS + ['mixed', 'rule']:
            skill = 'vocab'
        aid = new_attempt('practice', skill, 10, request.form.get('level', ''), request.form.get('field', ''), rule)
        return redirect(url_for('attempt', aid=aid))
    rule = request.args.get('rule', '')
    return render_template('practice.html', skills=X.SKILLS, fields=fields(), rule=rule)


@app.route('/quiz', methods=['GET', 'POST'])
@login_required
def quiz():
    if request.method == 'POST':
        return redirect(url_for('attempt', aid=new_attempt('quiz', 'mixed', 10, field=request.form.get('field', ''))))
    return render_template('start.html', kind='quiz', fields=fields())


@app.route('/exam', methods=['GET', 'POST'])
@login_required
def exam():
    if request.method == 'POST':
        return redirect(url_for('attempt', aid=new_attempt('exam', 'mixed', 30, minutes=40)))
    return render_template('start.html', kind='exam', fields=fields())


def own_attempt(aid):
    a = get_db().execute('SELECT * FROM attempts WHERE id=?', (aid,)).fetchone()
    if not a or (a['user_id'] != g.user['id'] and g.user['role'] != 'teacher'):
        abort(404)
    return a


@app.route('/attempt/<int:aid>')
@login_required
def attempt(aid):
    a = own_attempt(aid)
    if a['finished']:
        return redirect(url_for('result', aid=aid))
    items = get_db().execute('SELECT n, item, given, is_correct FROM attempt_items WHERE attempt_id=? ORDER BY n', (aid,)).fetchall()
    pub = []
    for r in items:
        it = json.loads(r['item'])
        p = X.public(it)
        p['prompt'] = t(it['q'], **{k: v for k, v in it['args'].items()})
        p['answered'] = r['given'] is not None
        pub.append(p)
    return render_template('attempt.html', a=a, items=pub)


def _bump_user(db, uid, credit, skill):
    db.execute('INSERT INTO mastery VALUES (?,?,?,?) ON CONFLICT(user_id,skill) DO UPDATE SET correct=correct+excluded.correct, total=total+1', (uid, skill, credit, 1))
    u = db.execute('SELECT last_day, streak FROM users WHERE id=?', (uid,)).fetchone()
    today = now().date()
    streak = u['streak'] or 0
    if u['last_day'] != today.isoformat():
        streak = streak + 1 if u['last_day'] == (today - datetime.timedelta(days=1)).isoformat() else 1
    db.execute('UPDATE users SET xp=xp+?, streak=?, last_day=? WHERE id=?', (int(round(credit * 10)), streak, today.isoformat(), uid))


@app.route('/api/attempt/<int:aid>/answer', methods=['POST'])
@login_required
def api_answer(aid):
    a = own_attempt(aid)
    if a['finished']:
        return jsonify(error='finished'), 400
    data = request.get_json(silent=True) or {}
    n = int(data.get('n', -1)); given = data.get('given')
    db = get_db()
    row = db.execute('SELECT * FROM attempt_items WHERE attempt_id=? AND n=?', (aid, n)).fetchone()
    if not row:
        abort(404)
    it = json.loads(row['item'])
    late = a['deadline'] and now().isoformat() > a['deadline']
    credit, verdict, detail = X.grade(it, given)
    if late:
        credit, verdict = 0.0, 'wrong'
    if row['given'] is None:
        db.execute('UPDATE attempt_items SET given=?, is_correct=?, credit=?, answered=? WHERE id=?',
                   (json.dumps(given, ensure_ascii=False), 1 if verdict == 'correct' else 0, credit, now().isoformat(), row['id']))
        _bump_user(db, g.user['id'], credit, it['skill'])
        db.commit()
    if a['kind'] == 'exam':
        return jsonify(saved=True)
    resp = dict(verdict=verdict, credit=credit, explain=it['explain'], label=t(verdict if verdict != 'almost' else 'almost'), detail=detail, rule=it.get('rule', ''))
    if it['type'] == 'mc':
        resp['answer'] = it['answer']
    else:
        resp['answer_text'] = it['answer'][0]
        if verdict != 'correct' and given:
            chk = Checker(db, g.lang).check(given)
            resp['checks'] = [i for i in chk['issues'] if i['severity'] in ('error', 'warning')][:6]
    return jsonify(resp)


@app.route('/attempt/<int:aid>/finish', methods=['POST'])
@login_required
def finish(aid):
    a = own_attempt(aid)
    db = get_db()
    if not a['finished']:
        score = db.execute('SELECT COALESCE(SUM(credit),0) FROM attempt_items WHERE attempt_id=?', (aid,)).fetchone()[0]
        db.execute('UPDATE attempts SET finished=?, score=? WHERE id=?', (now().isoformat(), score, aid))
        db.commit()
    return redirect(url_for('result', aid=aid))


@app.route('/result/<int:aid>')
@login_required
def result(aid):
    a = own_attempt(aid)
    rows = get_db().execute('SELECT * FROM attempt_items WHERE attempt_id=? ORDER BY n', (aid,)).fetchall()
    items, by = [], {}
    for r in rows:
        it = json.loads(r['item'])
        given = jl(r['given'])
        if it['type'] == 'mc':
            gv = it['choices'][int(given)] if given is not None and str(given).lstrip('-').isdigit() and 0 <= int(given) < len(it['choices']) else '—'
            right = it['choices'][it['answer']]
        else:
            gv, right = given or '—', it['answer'][0]
        items.append(dict(prompt=t(it['q'], **it['args']), given=gv, right=right, credit=r['credit'] or 0, explain=it['explain'], skill=it['skill'], rule=it.get('rule', '')))
        s = by.setdefault(it['skill'], [0, 0]); s[0] += r['credit'] or 0; s[1] += 1
    return render_template('result.html', a=a, items=items, by=by)


# ------------------------------------------------------------------ dashboards
def student_stats(uid):
    db = get_db()
    mastery = db.execute('SELECT * FROM mastery WHERE user_id=? ORDER BY skill', (uid,)).fetchall()
    attempts = db.execute('SELECT * FROM attempts WHERE user_id=? ORDER BY started DESC LIMIT 25', (uid,)).fetchall()
    weak = sorted([m for m in mastery if m['total'] >= 3], key=lambda m: m['correct'] / m['total'])[:3]
    return mastery, attempts, weak


@app.route('/dashboard')
@login_required
def dashboard():
    if g.user['role'] == 'teacher':
        return redirect(url_for('teacher'))
    mastery, attempts, weak = student_stats(g.user['id'])
    return render_template('dashboard.html', u=g.user, mastery=mastery, attempts=attempts, weak=weak)


@app.route('/teacher')
@login_required
@teacher_required
def teacher():
    db = get_db()
    studs = db.execute('''SELECT u.*, (SELECT COUNT(*) FROM attempts a WHERE a.user_id=u.id) n_att,
        (SELECT AVG(CASE WHEN a.total>0 THEN a.score*1.0/a.total END) FROM attempts a WHERE a.user_id=u.id AND a.finished IS NOT NULL) avg_score,
        (SELECT MAX(started) FROM attempts a WHERE a.user_id=u.id) last_att FROM users u WHERE role='student' ORDER BY xp DESC''').fetchall()
    skills = db.execute('''SELECT skill, SUM(correct) c, SUM(total) n FROM mastery m JOIN users u ON u.id=m.user_id WHERE u.role='student' GROUP BY skill ORDER BY c*1.0/n''').fetchall()
    rules = db.execute('''SELECT rule_ref, SUM(credit) c, COUNT(*) n FROM attempt_items WHERE given IS NOT NULL AND rule_ref<>'' GROUP BY rule_ref HAVING n>=5 ORDER BY c*1.0/n LIMIT 10''').fetchall()
    return render_template('teacher.html', studs=studs, skills=skills, rules=rules)


@app.route('/teacher/student/<int:uid>')
@login_required
@teacher_required
def teacher_student(uid):
    u = get_db().execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    if not u:
        abort(404)
    mastery, attempts, weak = student_stats(uid)
    return render_template('dashboard.html', u=u, mastery=mastery, attempts=attempts, weak=weak, teacher_view=True)


@app.errorhandler(404)
def nf(e):
    return render_template('error.html', code=404, msg='Not found / Ntibibonetse'), 404


@app.errorhandler(403)
def fb(e):
    return render_template('error.html', code=403, msg='Not allowed / Ntibyemewe'), 403


@app.errorhandler(400)
def br(e):
    return render_template('error.html', code=400, msg=str(getattr(e, 'description', 'Bad request'))), 400


def ensure_db():
    """Build the database on first start, and rebuild the content tables (keeping users) when data/ has changed.
    A file lock stops two workers from building at the same time."""
    import fcntl, seed
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with open(DB_PATH + '.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        con = connect()
        try:
            try:
                cur = con.execute("SELECT value FROM meta WHERE key='data_version'").fetchone()
            except Exception:
                cur = None
            if not cur or cur[0] != seed.data_version():
                seed.build_content(con)
                fresh = con.execute("SELECT name FROM sqlite_master WHERE name='users'").fetchone() is None
                seed.build_users(con, demo=True) if fresh or os.environ.get('KIYANDO_RESET_DEMO') else seed.build_users(con, demo=False)
        finally:
            con.close()
            fcntl.flock(lock, fcntl.LOCK_UN)


ensure_db()

if __name__ == '__main__':
    app.run(debug=True, port=int(os.environ.get('PORT', 5000)))

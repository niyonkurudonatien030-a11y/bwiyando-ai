"""Ikiyando text checker. Every rule it applies is read from the database:
check_rules (messages, regex patterns, severities), word_index (vocabulary status),
superseded, entries (noun classes) and noun_classes (agreement forms)."""
import json, re
from . import grammar as G

TOKEN = re.compile(r"[A-Za-zÀ-ÿ]+(?:['’][A-Za-zÀ-ÿ]+)?|[A-Za-zÀ-ÿ]+['’]")
SEV_ORDER = {'error': 0, 'warning': 1, 'info': 2, 'ok': 3}
# verb analysis (REB lesson R6): [negative] subject marker [tense] [object] [reflexive] root [extensions] final vowel
V_PRE = re.compile(r'^(?:nti|si|nt)?(?:n|m|u|w|a|y|tu|tw|mu|mw|ba|b|ri|ry|ki|cy|bi|by|i|zi|z|ru|rw|ka|k|bu|bw|ku|kw|ha|h|ga|gu|du|tu)?'
                   r'(?:ra|a|za|zo|ki|raka|aka|ka|rara|ari|ri|ta|zaba|re)?(?:mu|mw|ba|bi|by|ki|cy|ri|ry|ka|tu|tw|bu|bw|ku|kw|zi|z|yi|y|wu|w|ru|rw|n|m|ha|h|ga|di|ku)?(?:i|y)?$')
V_END = sorted(['a', 'e', 'ye', 'aga', 'ga', 'ze', 'she', 'je', 'we', 'wa', 'ana', 'anye', 'era', 'ira', 'ere', 'ire', 'esha', 'isha', 'eshe', 'ishe', 'ishije', 'esheje',
                'eshwa', 'ishwa', 'ijwe', 'ejwe', 'wa', 'iwe', 'ewe', 'yeho', 'aho', 'ho', 'mo', 'yo', 'iye', 'eye', 'agaho', 'ana', 'ura', 'uye', 'iza', 'eza', 'ije', 'eje',
                'irwa', 'erwa', 'irana', 'erana', 'ishaga', 'eshaga', 'iraga', 'eraga', 'anaga', 'ga'], key=len, reverse=True)
_ROOTS = {}


def verb_roots(con):
    key = con.execute("SELECT value FROM meta WHERE key='data_version'").fetchone()
    key = key[0] if key else ''
    if key not in _ROOTS:
        try:
            _ROOTS.clear(); _ROOTS[key] = {r[0] for r in con.execute('SELECT root FROM verb_roots')}
        except Exception:
            _ROOTS[key] = set()
    return _ROOTS[key]


def is_verb_form(w, roots):
    if len(w) < 4 or not roots:
        return False
    for i in range(0, min(9, len(w) - 2)):
        if not V_PRE.match(w[:i]):
            continue
        rest = w[i:]
        for end in V_END:
            if rest.endswith(end) and len(rest) - len(end) >= 2 and rest[:len(rest) - len(end)] in roots:
                return True
    return False


class Checker:
    def __init__(self, con, lang='en'):
        self.con = con
        self.lang = 'rw' if lang in ('rw', 'rn', 'ky') else 'en'
        self.rules = {r['code']: dict(r) for r in con.execute('SELECT * FROM check_rules')}
        self.regex = [(r, re.compile(r['pattern'])) for r in self.rules.values() if r['kind'] == 'regex']
        self.roots = verb_roots(con)
        self.cls = {}
        for r in con.execute('SELECT * FROM noun_classes'):
            self.cls[r['cls']] = dict(rw=json.loads(r['rw']), rn=json.loads(r['rn']), prefixes=json.loads(r['prefixes']))
        self.dems, self.conns, self.conn_el, self.nums = {}, {}, {}, {}
        for c, d in self.cls.items():
            for lg in ('rw', 'rn'):
                a = d[lg]
                self.dems.setdefault(a['dem'], set()).add(c)
                self.conns.setdefault(a['conn'], set()).add(c)
                self.conn_el.setdefault(a['conn_el'], set()).add(c)
                for k in ('one', 'two'):
                    if a[k]: self.nums.setdefault(a[k], set()).add(c)

    def msg(self, code, **kw):
        r = self.rules[code]
        m = r['msg_rw'] if self.lang == 'rw' else r['msg_en']
        for k, v in kw.items():
            m = m.replace('{' + k + '}', str(v))
        return m

    def lookup(self, words):
        words = list({w for w in words if w})
        out = {w: [] for w in words}
        for i in range(0, len(words), 500):
            chunk = words[i:i + 500]
            q = ','.join('?' * len(chunk))
            for r in self.con.execute(f'''SELECT w.word, w.kind, w.entry_id, w.extra, e.en, e.approved, e.cls, e.cls_all
                                          FROM word_index w LEFT JOIN entries e ON e.id=w.entry_id WHERE w.word IN ({q})''', chunk):
                out[r['word']].append(dict(r))
        return out

    def noun_classes_of(self, word, hits):
        """Possible classes of a noun: stored class of an approved entry first, then the prefix rule."""
        for h in hits.get(word, []):
            if h['kind'] == 'approved' and h['cls_all']:
                if h['extra'] == 'plural':
                    pcs = set()
                    for c in map(int, h['cls_all'].split(',')):
                        pc = {1: 2, 3: 4, 5: 6, 7: 8, 9: 10, 11: 10, 12: 13, 14: 6, 15: 6}.get(c)
                        if pc: pcs.add(pc)
                    return pcs
                return set(map(int, h['cls_all'].split(',')))
        cs, conf = G.classify(word)
        if conf in ('high', 'medium'):
            s = set(cs)
            if 9 in s: s.add(10)
            for c in list(s):
                pass
            return s
        return set()

    def check(self, text):
        toks = [(m.group(0), m.start(), m.end()) for m in TOKEN.finditer(text or '')]
        words = []
        for t, s, e in toks:
            w = G.norm(t)
            el = ''
            m = re.match(r"^([a-z]+')([a-z]+)$", w)
            if m and m.group(1) in self.conn_el:
                el, w = m.group(1), m.group(2)
            elif m and m.group(1) in ("n'", "nk'", "mw'", "kw'"):      # na, nka (and, like) + elided vowel
                w = m.group(2)
            words.append(dict(text=t, start=s, end=e, w=w, el=el))
        cand = set()
        for x in words:
            w = x['w']; cand.add(w)
            for a in G.AUG: cand.add(a + w)
        hits = self.lookup(cand)
        issues, marks = [], []
        for i, x in enumerate(words):
            w = x['w']; hs = hits.get(w, [])
            if not hs and w[:1] not in G.AUG:
                for a in G.AUG:
                    if hits.get(a + w):
                        hs = [h for h in hits[a + w] if h['kind'] != 'english']
                        if hs: break
            kinds = {h['kind'] for h in hs}
            status = 'unknown'
            if 'superseded' in kinds:
                h = next(h for h in hs if h['kind'] == 'superseded')
                sup = self.con.execute('SELECT * FROM superseded WHERE word=?', (w,)).fetchone()
                issues.append(self._issue(x, 'CH-VOCAB-SUPERSEDED', word=w, concept=sup['concept'], expected=sup['now'] or '(new word not chosen yet)'))
                status = 'error'
            elif 'approved' in kinds or 'approved_stem' in kinds:
                h = next(h for h in hs if h['kind'] in ('approved', 'approved_stem'))
                status = 'approved'
                marks.append(dict(start=x['start'], end=x['end'], status=status, concept=h['en'], message=self.msg('CH-VOCAB-APPROVED', concept=h['en'])))
            elif kinds & {'everyday_rw', 'everyday_rn'}:
                status = 'everyday'
            elif 'proposed' in kinds:
                h = next(h for h in hs if h['kind'] == 'proposed')
                issues.append(self._issue(x, 'CH-VOCAB-PROPOSED', word=w, concept=h['en']))
                status = 'proposed'
            elif not kinds and is_verb_form(w, self.roots):
                status = 'everyday'
            elif 'english' in kinds:
                h = next(h for h in hs if h['kind'] == 'english')
                exp = h['approved'] or self._alts(h['entry_id'])
                issues.append(self._issue(x, 'CH-VOCAB-ENGLISH', word=w, expected=exp))
                status = 'english'
            if status in ('unknown', 'proposed', 'english'):
                for r, rx in self.regex:
                    if r['code'].startswith(('CH-A2', 'CH-R2')) or status == 'unknown':
                        if rx.search(w):
                            issues.append(self._issue(x, r['code']))
            elif status == 'approved':
                for r, rx in self.regex:
                    if r['code'].startswith('CH-A2') and rx.search(w):
                        issues.append(self._issue(x, r['code']))
            if status == 'unknown' and len(w) > 2 and w not in self.dems and w not in self.conns and w not in self.nums:
                issues.append(self._issue(x, 'CH-VOCAB-UNKNOWN', word=w))
            if status not in ('approved',):
                marks.append(dict(start=x['start'], end=x['end'], status=status))
        # agreement
        for i, x in enumerate(words):
            w = x['w']
            nxt = words[i + 1] if i + 1 < len(words) else None
            if w in self.dems and nxt and not nxt['el']:
                n = nxt['w']
                cs = set()
                for a in G.AUG:
                    if hits.get(a + n):
                        cs = self.noun_classes_of(a + n, hits)
                        if cs: break
                with_aug = False
                if not cs and n[:1] in G.AUG:
                    cs = self.noun_classes_of(n, hits); with_aug = bool(cs)
                if cs:
                    if not (self.dems[w] & cs):
                        exp = ' / '.join(sorted({self.cls[c]['rw']['dem'] for c in cs}))
                        issues.append(self._issue(x, 'CH-AGREE-DEM', expected=exp))
                    elif with_aug and len(n) > 3:
                        issues.append(self._issue(nxt, 'CH-AUGMENT', expected=f'{w} {G.strip_augment(n)}'))
            if nxt and (nxt['el'] or nxt['w'] in self.conns or nxt['w'] in self.nums):
                cs = self.noun_classes_of(w, hits) if (hits.get(w) or G.classify(w)[1] == 'high') else set()
                if not cs:
                    continue
                if nxt['el']:
                    if not (self.conn_el[nxt['el']] & cs):
                        exp = ' / '.join(sorted({self.cls[c][l]['conn_el'] for c in cs for l in ('rw',)}))
                        issues.append(self._issue(nxt, 'CH-AGREE-CONN', expected=exp))
                elif nxt['w'] in self.conns and len(nxt['w']) <= 3:
                    if not (self.conns[nxt['w']] & cs):
                        exp = ' / '.join(sorted({self.cls[c]['rw']['conn'] for c in cs}))
                        issues.append(self._issue(nxt, 'CH-AGREE-CONN', expected=exp))
                elif nxt['w'] in self.nums:
                    if not (self.nums[nxt['w']] & cs):
                        kind = 'one' if 'mwe' in nxt['w'] else 'two'
                        exp = ' / '.join(sorted({self.cls[c][l][kind] for c in cs for l in ('rw', 'rn') if self.cls[c][l][kind]}))
                        if exp:
                            issues.append(self._issue(nxt, 'CH-AGREE-NUM', expected=exp))
        issues.sort(key=lambda z: (z['start'], SEV_ORDER.get(z['severity'], 9)))
        counts = {}
        for z in issues:
            counts[z['severity']] = counts.get(z['severity'], 0) + 1
        return dict(issues=issues, marks=marks, counts=counts, words=len(words),
                    approved=sum(1 for m in marks if m['status'] == 'approved'))

    def _alts(self, entry_id):
        rows = self.con.execute('SELECT alt, word FROM alts WHERE entry_id=? LIMIT 3', (entry_id,)).fetchall()
        return ('not yet chosen — ' + ', '.join(f'{r["alt"]}: {r["word"]}' for r in rows)) if rows else '(no Ikiyando term yet)'

    def _issue(self, x, code, **kw):
        r = self.rules[code]
        return dict(start=x['start'], end=x['end'], word=x['text'], code=code, severity=r['severity'], rule_ref=r['rule_ref'], message=self.msg(code, **kw))

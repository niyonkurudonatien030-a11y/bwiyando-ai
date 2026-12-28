"""Grammar helpers: noun-class detection, plurals, augment, agreement forms.
The agreement forms themselves live in the noun_classes table; these helpers only read them."""
import re

AUG = ('a', 'i', 'u')
VOWELS = 'aeiou'


def norm(w):
    return (w or '').strip().lower().replace('’', "'").replace('`', "'")


def is_single_word(w):
    w = norm(w)
    return bool(w) and ' ' not in w and '/' not in w and not w.startswith('-') and re.fullmatch(r"[a-z']+", w) is not None


def is_verb(w):
    w = norm(w)
    return w.startswith(('gu', 'ku', 'kw', 'gw', 'kur', 'kuy')) and not w.startswith(('ugu', 'uku'))


def classify(word, plural=''):
    """Return (classes, confidence). classes is a tuple of possible class numbers."""
    w, p = norm(word), norm(plural).split('/')[0].strip()
    if not is_single_word(w) or is_verb(w):
        return (), 'none'
    def has(*pre):
        return w.startswith(pre)
    if has('umw', 'umu'):
        if p.startswith(('ab', 'aba')):
            return (1,), 'high'
        if p.startswith(('imi', 'imy')):
            return (3,), 'high'
        return (3, 1), 'medium'
    if has('icy', 'igi', 'iki', 'igy'):
        return (7,), 'high'
    if has('aka', 'aga') or re.match(r'ak[aeiou]', w):
        return (12,), 'high'
    if has('aha') or re.match(r'ah[aeiou]', w):
        return (16,), 'high'
    if has('uru', 'urw'):
        return (11,), 'high'
    if has('ubu', 'ubw'):
        return (14,), 'high'
    if has('uku', 'ugu', 'ukw', 'ugw'):
        return (15,), 'high'
    if has('iri', 'iry'):
        return (5,), 'high'
    if has('imi', 'imy'):
        return (4,), 'high'
    if has('ama'):
        return (6,), 'high'
    if has('ibi', 'iby'):
        return (8,), 'high'
    if has('utu', 'udu', 'utw'):
        return (13,), 'high'
    if has('aba'):
        return (2,), 'medium'
    if re.match(r'i[nm][^aeiou]', w) or re.match(r'i[nm][aeiou]', w):
        if p.startswith('ama'):
            return (5,), 'high'
        return (9,), 'high' if (not p or p == w or p.startswith(('in', 'im'))) else 'medium'
    if re.match(r'i[^aeiou]', w):
        if p.startswith('ama'):
            return (5,), 'high'
        if p and p == w:
            return (9,), 'high'
        return (5, 9), 'low'
    return (), 'none'


def derive_plural(word, cls):
    """Regular plurals only; returns '' when the plural is not regular."""
    w = norm(word)
    if cls == 3:
        return 'imy' + w[3:] if w.startswith('umw') else ('imi' + w[3:] if w.startswith('umu') else '')
    if cls == 7:
        if w.startswith('icy'): return 'iby' + w[3:]
        if w.startswith(('igi', 'iki')): return 'ibi' + w[3:]
        if w.startswith('igy'): return 'iby' + w[3:]
    if cls == 12:
        if w.startswith('aka'): return 'utu' + w[3:]
        if w.startswith('aga'): return 'udu' + w[3:]
        if re.match(r'ak[aeiou]', w): return 'utw' + w[2:]
    if cls == 9:
        return w
    if cls == 14 and w.startswith('ubu'):
        return 'ama' + w[3:]
    return ''


def strip_augment(w):
    w = norm(w)
    return w[1:] if w[:1] in AUG and len(w) > 3 else w


def plural_class(cls):
    return {1: 2, 3: 4, 5: 6, 7: 8, 9: 10, 11: 10, 12: 13, 14: 6, 15: 6}.get(cls)


def english_clean(en):
    return re.sub(r'\s*\([^)]*\)', '', en or '').strip()


def english_plural(en):
    e = english_clean(en)
    if not e: return e
    last = e.split()[-1]
    if re.search(r'(s|x|z|ch|sh)$', last): pl = last + 'es'
    elif re.search(r'[^aeiou]y$', last): pl = last[:-1] + 'ies'
    else: pl = last + 's'
    return ' '.join(e.split()[:-1] + [pl])


def article(en):
    e = english_clean(en)
    return ('an ' if e[:1].lower() in 'aeiou' else 'a ') + e


def elide(conn_el, noun):
    """Join an elided connective to a noun that starts with a vowel: y' + umunyeshuri -> y'umunyeshuri."""
    return conn_el + noun


def adj_form(adj_prefix, stem='nini'):
    if adj_prefix == 'n':
        return 'n' + stem if not stem.startswith('n') else stem
    return adj_prefix + stem

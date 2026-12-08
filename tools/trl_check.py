"""Small TRL checker for page copy: strips sugar, then parses by the TRL grammar
(SPEC_grammar.md), plus the relation form (NOUN id PREP NOUN id) and subject-less
continuation clauses after a conjunction, both used in the spec's own examples."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent

_L = json.loads((ROOT / 'vendor/trugs/language.trug.json').read_text(encoding='utf-8'))
V = {n['properties']['word']: n['properties'].get('speech') for n in _L['nodes'] if not n['contains'] and 'word' in n['properties']}
ACTORS = {n['properties']['word'] for n in _L['nodes'] if n['properties'].get('speech') == 'noun' and n['properties'].get('subcategory') == 'actors'}
POS = {w: p for w, p in V.items()}
LEVELS = "YOTTA ZETTA EXA PETA TERA GIGA MEGA KILO HECTO DEKA BASE DECI CENTI MILLI MICRO NANO PICO FEMTO ATTO ZEPTO YOCTO".split()


def kind(t):
    if t == '.':
        return 'dot'
    if re.fullmatch(r"[a-z][a-z_]*", t):
        return 'id'
    if t in ('SHALL', 'MAY', 'SHALL_NOT'):
        return 'modal'
    p = POS.get(t)
    if p is None:
        raise ValueError(f"not a TRL word: {t!r}")
    return p


class P:
    def __init__(self, toks):
        self.t = toks; self.i = 0

    def k(self, o=0):
        j = self.i + o
        return kind(self.t[j]) if j < len(self.t) else None

    def w(self, o=0):
        j = self.i + o
        return self.t[j] if j < len(self.t) else None

    def eat(self, *ks):
        if self.k() in ks:
            self.i += 1; return True
        return False

    def need(self, *ks):
        if not self.eat(*ks):
            raise ValueError(f"expected {ks} at {self.w()!r} (pos {self.i})")

    def np(self):
        self.eat('article')
        while self.eat('adjective'):
            pass
        self.last_noun = self.w()
        self.need('noun')
        self.eat('id')

    def np_start(self):
        return self.k() in ('article', 'adjective', 'noun')

    def objects(self):
        direct = False
        while True:
            if self.k() == 'preposition':
                self.i += 1
                self.np()
                direct = False
                while self.w() == 'AND' and kind(self.w(1) or '.') in ('article', 'adjective', 'noun') and not self._clause_ahead():
                    self.i += 1; self.np()
            elif self.np_start() and not direct:
                self.np()
                direct = True
            elif self.k() == 'pronoun' and not direct:
                self.i += 1
                direct = True
            else:
                return

    def _clause_ahead(self):
        # after AND: is this "AND <np> <modal|verb|prep>" (a new clause)?
        j = self.i + 1; t = self.t
        if j < len(t) and kind(t[j]) == 'article': j += 1
        while j < len(t) and kind(t[j]) == 'adjective': j += 1
        if j < len(t) and kind(t[j]) == 'noun': j += 1
        if j < len(t) and kind(t[j]) == 'id': j += 1
        return j < len(t) and kind(t[j]) in ('modal', 'verb', 'preposition')

    def predicate(self):
        if self.k() == 'preposition':  # relation form
            self.objects(); return
        if self.k() == 'modal' and getattr(self, 'subj', None) and self.subj not in ACTORS:
            raise ValueError(f"modal on non-actor subject {self.subj}")
        if self.eat('modal') and self.k() != 'verb':
            raise ValueError(f"modal needs a verb at {self.w()!r}")
        if self.k() == 'verb': self.i += 1
        else: self.need('verb')
        while self.eat('adverb'):
            pass
        self.objects()

    def clause(self, first):
        if self.np_start() or self.k() == 'pronoun':
            if self.k() == 'pronoun': self.i += 1; self.subj = None
            else: self.np(); self.subj = self.last_noun
        elif first:
            raise ValueError(f"clause needs a subject at {self.w()!r}")
        self.predicate()

    def sentence(self):
        if self.w() in ('ASSERT', 'ASSERT_NOT', 'INVARIANT'):
            self.i += 1
        self.clause(True)
        while self.k() == 'conjunction':
            self.i += 1
            self.clause(False)
        self.need('dot')
        if self.i != len(self.t):
            raise ValueError(f"trailing tokens {self.t[self.i:]}")


def strip(s):
    return ' '.join(t for t in s.replace('.', ' .').split() if not t.startswith("'")).replace(' .', '.')


def check(s):
    s = s.strip()
    if re.fullmatch(r"[A-Z]+_[A-Z][A-Z0-9_]*", s) and s.split('_')[0] in LEVELS:
        return 'directive'
    for t in s.replace('.', ' .').split():
        if t.startswith("'") and t[1:] in {'only', 'not', 'never', 'no', 'all', 'every', 'always', 'nothing', 'none', 'neither', 'nor', 'without', 'any', 'each', 'some'}:
            raise ValueError(f'rule word in sugar: {t!r}')
        if t.startswith("'") and not re.fullmatch(r"'[a-z_]+", t):
            raise ValueError(f"bad sugar {t!r}")
    toks = strip(s).replace('.', ' .').split()
    P(toks).sentence()
    return 'ok'


if __name__ == '__main__':
    bad = 0
    for s in json.load(open(sys.argv[1])):
        try:
            check(s)
        except Exception as e:
            bad += 1; print('FAIL', s, '->', e)
    print('checked; failures:', bad)

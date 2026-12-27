#!/usr/bin/env python3
"""Ж3 «Журнал»: прототип разбора, нормализатора N и оценщика. Только stdlib.

canon(s) = render(normalize(parse(s))). Спецификация: notes/artifacts/proto-zhurnal.md.
"""
import itertools, pathlib, re, unicodedata
from decimal import Decimal
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent


class Err(ValueError):
    """Недопустимая запись; текст — причина."""


# код вид класс аргументы результат
#   вид: r — отношение (пункт), f — функция (терм), s — сорт (унарное отношение)
#   класс: J — журнал, O — наблюдение, Ω — агентный/модальный (оракул)
#   аргумент: i — пункт; e — событие/момент (литерал нельзя); n — число; * — любой;
#             иначе — допустимые сорта литерала через '/'
#   результат функции: N число, p процент [0,100], b {0,1}, 3 {0,1,2}, h [0,360), o объект
CODES_TXT = """
α f Ω ζξ,i p
β f J e o
γ r J ζζ/ζг/ж/ζε,ζм/ζж -
δ r J ζξ,* -
ε r J e,ζξ,e -
η r Ω e,i -
θ f J ζσ o
κ r J * -
λ f J з o
μ f J ζσ 3
ν r Ω ζξ,ζε -
ξ f J * o
π r J з/м/ζω,ζω -
σ r Ω ζξ,i,* -
τ r J e,* -
χ f J e N
г f J e N
д f J e N
н r J e,ζσ -
р r J e,ζψ -
ш r J e -
щ r J e -
φα r J e -
φβ r J e -
φγ r J ч -
φδ r J e,ц -
φε r J e,n,ζω,ζω -
φζ r J e -
φη r J e,e -
φθ r J e,ж -
φκ r J e -
φλ r O e,ж,n -
φμ r J e,ζч -
φν r J e,ж,n -
φξ r J e,ζν -
φο r J e,ζη -
φπ r J e,ζλ -
φψ r J e -
φσ r J e,* -
ωα f J e b
ωβ f O * h
ωγ f J ζγ/ζτ o
ωδ f O *,* N
ωε f J ζγ/ζτ o
ωζ f O * N
ωη f J ζε o
ωθ f J з N
ωκ r J *,* -
ωλ f J м b
ωμ f J ζη N
ων f O ζμ b
ωξ f O ζρ N
ωπ r O *,* -
ωσ f J e o
ωτ f O ж p
ωφ f J ζξ,e N
ωχ f O ζμ N
ωψ f J ж o
ωω f J e N
ψα r Ω ζξ,*,* -
ψβ f J * b
ψγ f O * p
ψδ f J * N
ψε r J *,* -
ψζ f J * b
ψη r J e,* -
ψθ f J ζд o
ψλ r J з,ζκ -
ψμ f J e o
ψν f J ζш o
ψξ r J *,ζз -
ψσ r Ω ζξ,* -
ψφ r Ω ζξ,i,* -
ψχ f J e o
"""
SORTS = ("ж з м ц ч ζβ ζγ ζδ ζε ζη ζθ ζκ ζλ ζμ ζν ζρ ζτ ζφ ζχ ζψ ζн ζπ ζд "
         "ζξ ζσ ζω ζζ ζг ζж ζм ζц ζч ζш ζщ ζз")
CODES = {}
for _l in CODES_TXT.strip().splitlines():
    _c, _k, _cl, _a, _r = _l.split()
    CODES[_c] = (_k, _cl, _a.split(','), _r)
for _c in SORTS.split():
    CODES[_c] = ('s', 'J', ['*'], '-')

# структурные знаки: аргументы b — связываемая переменная, t — терм, i — пункт,
# S — код сорта или _, D — код сорта, a — атом-отношение, F — применение функции
ITEM_SIGNS = {'|': 'ii', '~': 'i', '$': 'b', '•': 'bt', '■': 'bt', '×': 'b', '¶': 'bDi',
              '%': 'bSi', '±': 'bSii', '=': 'tt', '!=': 'tt', '<': 'tt', '<=': 'tt',
              '>=': 'tt', '::': 'ttt', '+': 'ta', '-': 'ta', ':': 'tFt', '^': 'tFt',
              '▲': 'tt', '->': 'ti', '°': 'ii', '★': 'ti'}
TERM_SIGNS = {'#': 'bi', '||': 'bii', '*': 'tt', '++': 'tt', '§': 'tt'}
ACTS = {'?', '>', '!', '\\'}
CONST = {'@', ';', '_'}
SIGNS = set(ITEM_SIGNS) | set(TERM_SIGNS) | ACTS | CONST | set(CODES) | {'[', ']', '&', '†', '≔'}
VARS = set('dfghjq')
NAMES = list('dfghjq')
WRITES = {'+', '-', ':', '^'}
BINDERS = {'$', '•', '■', '×', '†', '¶'}
QUANT = {'%', '±', '#', '||'}
SYMM = {'=', '!=', '*', '++'}
NUM = re.compile(r'-?\d+(\.\d+)?$')
BUILTIN = {'S': 'ζξ', 'R': 'ζξ'}
AT, ANON = ('c', '@'), ('c', '_')
# скелет для проверки двойников литералов (ручной список, подмножество TR39 confusables)
CONF = dict(zip('аеорсухАВЕКМНОРСТХοΑΒΕΖΗΙΚΜΝΟΡΤΧΥ',
                'aeopcyxABEKMHOPCTXoABEZHIKMNOPTXY'))


def skeleton(s):
    return ''.join(CONF.get(ch, ch) for ch in s)


def canon_num(t):
    d = Decimal(t)
    if d == d.to_integral_value():
        return str(int(d))
    return format(d.normalize(), 'f')


def is_binder(x):
    return x[0] == 'app' and x[1] in BINDERS


def lex(s):
    toks = s.split()
    if not toks:
        raise Err('пустая запись')
    for t in toks:
        if t in SIGNS or t in VARS:
            continue
        if t.isascii():
            if not t.isprintable():
                raise Err(f'недопустимый символ в {t!r}')
            continue
        sc = set()
        for ch in t:
            if ch.isascii():
                if ch.isalpha():
                    sc.add('LATIN')
            elif ch.isalpha():
                sc.add(unicodedata.name(ch, '?').split()[0])
            else:
                raise Err(f'недопустимый символ {ch!r} в {t!r}')
        if len(sc) > 1:
            raise Err(f'смешение письменностей в {t!r}: {"+".join(sorted(sc))}')
        if not sc <= {'CYRILLIC', 'GREEK', 'LATIN'}:
            raise Err(f'недопустимая письменность в {t!r}')
    return toks


def check_sort(c, j, spec, x, decl):
    if spec == '*':
        return
    if spec == 'e':
        raise Err(f'{c}: аргумент {j + 1} — событие или момент, литерал {x[1]} недопустим')
    if spec == 'n':
        if x[0] != 'num':
            raise Err(f'{c}: аргумент {j + 1} — число, а стоит {x[1]}')
        return
    if x[0] == 'num':
        raise Err(f'ошибка сорта: {c} ждёт в аргументе {j + 1} {spec}, а стоит число {x[1]}')
    if decl[x[1]] not in spec.split('/'):
        raise Err(f'ошибка сорта: {c} ждёт в аргументе {j + 1} {spec}, а {x[1]} имеет сорт {decl[x[1]]}')


def check_range(f, v):
    if f[0] == 'app' and f[1] in CODES and v[0] == 'num':
        r, x = CODES[f[1]][3], Decimal(v[1])
        ok = {'b': x in (0, 1), '3': x in (0, 1, 2), 'p': 0 <= x <= 100, 'h': 0 <= x < 360}.get(r, True)
        if not ok:
            raise Err(f'значение {v[1]} вне диапазона {f[1]}')


def check_item(x):
    h, a = x[1], x[2]
    if h in WRITES:
        c = a[1][1]
        if CODES[c][1] != 'J':
            raise Err(f'запись в {CODES[c][1]}-регистр {c} запрещена (писать можно только J-регистры)')
        if h in (':', '^'):
            check_range(a[1], a[2])
    elif h in ('=', '!='):
        check_range(a[0], a[1])
        check_range(a[1], a[0])


class Parser:
    def __init__(self, toks, decl):
        self.t, self.i, self.decl = toks, 0, decl

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self):
        if self.i >= len(self.t):
            raise Err('неожиданный конец записи')
        self.i += 1
        return self.t[self.i - 1]

    def var(self):
        t = self.take()
        if t not in VARS:
            raise Err(f'ожидалась переменная (d f g h j q), а стоит {t!r}')
        return ('var', t)

    def sort(self, allow_anon=False):
        t = self.take()
        if allow_anon and t == '_':
            return ANON
        if CODES.get(t, ('',))[0] != 's':
            raise Err(f'ожидался код сорта, а стоит {t!r}')
        return ('sort', t)

    def arg(self, k):
        if k == 'i':
            x = self.item()
            return ('seq', [x]) if is_binder(x) else x
        if k == 't':
            return self.term()
        if k == 'b':
            return self.var()
        if k == 'S':
            return self.sort(True)
        if k == 'D':
            return self.sort()
        t = self.take()
        want = 'rs' if k == 'a' else 'f'
        if t not in CODES or CODES[t][0] not in want:
            raise Err(f'после операции записи ожидался код {"отношения" if k == "a" else "функции"}, а стоит {t!r}')
        return ('app', t, self.code_args(t))

    def code_args(self, c):
        out = []
        for j, spec in enumerate(CODES[c][2]):
            if spec == 'i':
                out.append(self.arg('i'))
                continue
            x = self.term()
            out.append(x)
            if x[0] in ('lit', 'num'):
                check_sort(c, j, spec, x, self.decl)
        return out

    def item(self):
        t = self.take()
        if t == '[':
            xs = []
            while self.peek() != ']':
                if self.peek() is None:
                    raise Err('нет закрывающей ]')
                xs.append(self.item())
            self.take()
            if not xs:
                raise Err('пустые [ ]')
            return ('seq', xs)
        if t == '&':
            return ('seq', [self.item(), self.item()])
        if t == '†':
            if self.peek() not in VARS:
                raise Err('† в позиции пункта требует переменную (терм † S — только в позиции терма)')
            return ('app', '†', [self.var(), self.sort()])
        if t in ITEM_SIGNS:
            x = ('app', t, [self.arg(k) for k in ITEM_SIGNS[t]])
            check_item(x)
            return x
        if t in CODES:
            if CODES[t][0] == 'f':
                raise Err(f'{t} — функция (терм), а стоит в позиции пункта')
            return ('app', t, self.code_args(t))
        if t in SIGNS:
            raise Err(f'знак {t!r} не может начинать пункт')
        if t.isascii():
            raise Err(f'{t!r}: литерал в позиции пункта (пункт начинается со знака)')
        raise Err(f'неизвестный знак {t!r}')

    def term(self):
        t = self.take()
        if t in VARS:
            return ('var', t)
        if t in CONST:
            return ('c', t)
        if t == '†':
            return ('desc', self.sort()[1])
        if t in TERM_SIGNS:
            return ('app', t, [self.arg(k) for k in TERM_SIGNS[t]])
        if t in CODES:
            if CODES[t][0] == 'f':
                return ('app', t, self.code_args(t))
            raise Err(f'{t} — отношение (пункт), а стоит в позиции терма')
        if t in SIGNS:
            raise Err(f'знак {t!r} в позиции терма')
        if NUM.match(t):
            return ('num', canon_num(t))
        if t in self.decl:
            return ('lit', t)
        if t.isascii():
            raise Err(f'литерал без сорта: {t!r} (объявите: ≔ {t} <сорт>)')
        raise Err(f'неизвестный знак или необъявленный литерал {t!r}')

    def act(self):
        a, args = self.take(), []
        if a == '?':
            if self.peek() == '[':
                self.take()
                vs = []
                while self.peek() != ']':
                    vs.append(self.var())
                self.take()
                if len(vs) < 2:
                    raise Err('выбор ? [ ] требует не меньше 2 переменных')
                args = [('choice', vs)]
            else:
                while self.peek() in VARS:
                    args.append(self.var())
        elif a in ('!', '\\'):
            args = [self.term()]
        body = []
        while self.peek() is not None:
            if self.peek() in ACTS:
                raise Err('второй знак акта в сообщении')
            body.append(self.item())
        return ('act', a, args, ('seq', body))


def load_session(path):
    d = {}
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            if line.strip() and not line.startswith('# '):
                lit, srt = line.split()
                if CODES.get(srt, ('',))[0] != 's':
                    raise Err(f'заголовок: {srt} не код сорта')
                d[lit] = srt
    return d


SESSION = load_session(HERE / 'session.txt')


def parse(src, session=None):
    """Строка -> AST ('seq', пункты). Недопустимое — Err с причиной."""
    decl = dict(BUILTIN)
    decl.update(SESSION if session is None else session)
    p = Parser(lex(src), decl)
    items = []
    while p.peek() == '≔':
        p.take()
        lit, srt = p.take(), p.sort()[1]
        if lit in SIGNS or lit in VARS or NUM.match(lit):
            raise Err(f'≔: {lit!r} нельзя объявить литералом')
        for k, v in decl.items():
            if k == lit and v != srt:
                raise Err(f'≔ {lit}: уже объявлен с сортом {v}')
            if k != lit and skeleton(k) == skeleton(lit):
                raise Err(f'≔ {lit}: двойник объявленного литерала {k}')
        decl[lit] = srt
        items.append(('decl', lit, srt))
    while p.peek() is not None:
        if p.peek() in ACTS:
            items.append(p.act())
            break
        items.append(p.item())
    if all(i[0] == 'decl' for i in items):
        raise Err('нет тела сообщения')
    return ('seq', items)

# ---------------- нормализатор N ----------------
EVK = set('φα φβ φδ φε φζ φη φθ φκ φμ φν φξ φο φπ φψ φσ ш щ р н'.split())
FACTIVE = {'η': 1, 'σ': 1, 'ψφ': 1}
BIN = {c for c, v in CODES.items() if v[3] == 'b'}
NUMRES = set('Npbh3')
FLIP = {'=': '!=', '!=': '='}
FLATCMP = {'=', '!=', '<', '<=', '::'}


def walk_map(n, f):
    if isinstance(n, tuple):
        return tuple(f(y) for y in n)
    if isinstance(n, list):
        return [f(y) for y in n]
    return n


def akey(n):
    """Ключ с точностью до имён связанных внутри n переменных и порядка в [ ] и |."""
    m = {}

    def w(x, top=False):
        if isinstance(x, tuple):
            if x[0] == 'var':
                return ('var', m.get(x[1], x[1]))
            # связыватель на корне действует вне n: его переменную не обезличиваем
            if x[0] == 'app' and (x[1] in QUANT or (x[1] in BINDERS and not top)) and x[2] and x[2][0][0] == 'var':
                m.setdefault(x[2][0][1], '%d' % len(m))
            if x[0] == 'seq':
                return ('seq', sorted((w(y) for y in x[1]), key=repr))
            if x[0] == 'app' and x[1] == '|':
                return ('app', '|', sorted((w(y) for y in x[2]), key=repr))
            return tuple(w(y) for y in x)
        if isinstance(x, list):
            return [w(y) for y in x]
        return x
    return repr(w(n, True))


def dedup(xs):
    seen, out = set(), []
    for x in xs:
        k = akey(x)
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out


def subst(n, old, new):
    if n == old:
        return new
    return walk_map(n, lambda y: subst(y, old, new))


def count(n, v):
    if n == v:
        return 1
    if isinstance(n, (tuple, list)):
        return sum(count(y, v) for y in n)
    return 0


def rank(x):
    return 2 if x[0] in ('lit', 'num', 'c') else 1 if x[0] == 'var' else 0


def unwrap(x):
    return x[1][0] if x[0] == 'seq' and len(x[1]) == 1 and not is_binder(x[1][0]) else x


def as_list(x):
    return list(x[1]) if x[0] == 'seq' else [x]


def seqify(xs):
    return xs[0] if len(xs) == 1 and not is_binder(xs[0]) else ('seq', xs)


def numeric(t):
    return t[0] == 'num' or t == AT or (t[0] == 'app' and (
        t[1] in TERM_SIGNS or (t[1] in CODES and CODES[t[1]][3] in NUMRES)))


# шаг 1: уникальные внутренние имена связанных переменных, проверка свободных
def rn(n, env, c):
    k = n[0]
    if k == 'var':
        if n[1] not in env:
            raise Err(f'свободная переменная {n[1]}')
        return ('var', env[n[1]])
    if k == 'seq':
        env, out = dict(env), []
        for it in n[1]:
            if it[0] == 'act':
                out.append(rn_act(it, env, c))
            elif is_binder(it):
                h, a = it[1], it[2]
                v = 'v%d' % next(c)
                rest = [rn(a[1], env, c)] if h in ('•', '■') else [a[1]] if h in ('†', '¶') else []
                env[a[0][1]] = v
                if h == '¶':
                    rest.append(rn(a[2], env, c))
                out.append(('app', h, [('var', v)] + rest))
            else:
                out.append(rn(it, env, c))
        return ('seq', out)
    if k == 'app' and n[1] in QUANT:
        v = 'v%d' % next(c)
        e2 = dict(env)
        e2[n[2][0][1]] = v
        return ('app', n[1], [('var', v)] + [rn(x, e2, c) for x in n[2][1:]])
    if k == 'app':
        return ('app', n[1], [rn(x, env, c) for x in n[2]])
    return n


def rn_act(n, env, c):
    _, a, args, body = n
    env, out = dict(env), []
    for x in args:
        if x[0] == 'var':
            v = 'v%d' % next(c)
            env[x[1]] = v
            out.append(('var', v))
        elif x[0] == 'choice':
            out.append(('choice', [rn(y, env, c) for y in x[1]]))
        else:
            out.append(rn(x, env, c))
    return ('act', a, out, rn(body, env, c))


# шаг 2: дескрипции de re — в начало сообщения, одна переменная на сорт
def hoist(msg):
    descs, sub = {}, {}

    def w(n):
        if not isinstance(n, tuple):
            return walk_map(n, w)
        if n[0] == 'desc':
            if n[1] not in descs:
                descs[n[1]] = ('var', 'δ%d' % len(descs))
            return descs[n[1]]
        if n[0] == 'var':
            return sub.get(n[1], n)
        if n[0] == 'seq':
            out = []
            for i in n[1]:
                if i[0] == 'app' and i[1] == '†':
                    v, s = i[2]
                    if s[1] in descs:
                        sub[v[1]] = descs[s[1]]
                    else:
                        descs[s[1]] = v
                else:
                    out.append(w(i))
            return ('seq', out)
        return walk_map(n, w)
    body = w(msg)
    return ('seq', [('app', '†', [v, ('sort', s)]) for s, v in descs.items()] + body[1])


# шаг 3: переписывание снизу вверх
def norm(n, fut=False):
    k = n[0]
    if k == 'seq':
        return norm_seq([norm(x, fut) for x in n[1]], fut)
    if k == 'act':
        return ('act', n[1], n[2], norm(n[3], fut or n[1] in ('>', '!')))
    if k != 'app':
        return n
    h = n[1]
    if h == '~':
        return norm_not(n[2][0], fut)
    a = [unwrap(norm(x, fut)) for x in n[2]]
    if h in SYMM:
        a.sort(key=lambda x: (rank(x), akey(x)))
    if h == '>=':
        return ('app', '<=', [a[1], a[0]])
    if h == '^' and a[1][1] == 'μ' and a[2] == ('num', '2'):
        return ('app', 'н', [a[0], a[1][2][0]])
    if h == '|':
        return mk_or(a)
    if h == '±':
        return norm_pm(a)
    return ('app', h, a)


def mk_or(ds):
    out = []
    for d in ds:
        d = unwrap(d)
        out.extend(d[2] if d[0] == 'app' and d[1] == '|' else [d])
    out = dedup(out)
    return out[0] if len(out) == 1 else ('app', '|', out)


def is_sort_atom(i, v):
    return i[0] == 'app' and i[1] in CODES and CODES[i[1]][0] == 's' and i[2][0] == v


def norm_pm(a):
    v, srt, X, Y = a
    X = as_list(X)
    sa = sorted(i[1] for i in X if is_sort_atom(i, v))
    if srt == ANON and sa:
        srt = ('sort', sa[0])
    X = [i for i in X if not (is_sort_atom(i, v) and ('sort', i[1]) == srt)]
    if not X:
        return ('app', '%', [v, srt, Y])
    return ('app', '±', [v, srt, seqify(X), Y])


def norm_not(x, fut):
    """NNF по полярности: результат — нормальная форма отрицания x."""
    x = unwrap(x)
    if x[0] == 'app':
        h, a = x[1], x[2]
        if h == '~':
            return norm(a[0], fut)
        if h == '|':
            return norm_seq([norm_not(y, fut) for y in a], fut)
        if h == '>=':
            return norm_not(('app', '<=', [a[1], a[0]]), fut)
        if h in FLIP:
            return norm(('app', FLIP[h], a), fut)
        if h in ('<', '<=') and numeric(a[0]) and numeric(a[1]):
            return norm(('app', '<=' if h == '<' else '<', [a[1], a[0]]), fut)
    if x[0] == 'seq':
        its = x[1]
        bs = [i for i in its if is_binder(i)]
        ng = [i for i in its if i[0] == 'app' and i[1] in ('~', '|')]
        if len(bs) == 1 and its[0] is bs[0] and its[0][1] == '$' and len(ng) == 1:
            v = its[0][2][0]
            y = ng[0][2][0] if ng[0][1] == '~' else ('app', '~', [ng[0]])
            rest = [i for i in its[1:] if i is not ng[0]]
            if rest:
                return norm(('app', '±', [v, ANON, ('seq', rest), y]), fut)
            return norm(('app', '%', [v, ANON, y]), fut)
        if not bs and len(its) > 1:
            return mk_or([norm_not(i, fut) for i in its])
    y = unwrap(norm(x, fut))
    if y[0] == 'app' and y[1] == '~':
        return y[2][0]
    return ('app', '~', [y])


def norm_seq(items, fut):
    out = []
    for i in items:
        out.extend(i[1] if i[0] == 'seq' else [i])
    out = dedup(out)
    out = events(out, fut)
    out = factive(out)
    out = partition(out)
    out = anon(out)
    return ('seq', out)


def beta_of(it, v):
    if it[0] == 'app' and it[1] == '=':
        a, b = it[2]
        if a == ('app', 'β', [v]):
            return b
        if b == ('app', 'β', [v]):
            return a
    return None


def past_mark(it, v):
    if it == ('app', '<', [v, AT]):
        return True
    return (it[0] == 'app' and it[1] == '▲' and it[2][1] == v and it[2][0][0] == 'num'
            and Decimal(it[2][0][1]) < 0)


def events(items, fut):
    """$ -> • по β или виду события; • -> ■ по выводимому прошлому (вне > и !)."""
    items, drop = list(items), set()
    for j, b in enumerate(items):
        if not (b[0] == 'app' and b[1] in ('$', '•', '■')):
            continue
        h, v = b[1], b[2][0]
        ag = b[2][1] if h != '$' else ANON
        if ag == ANON:
            for m, it in enumerate(items):
                w = beta_of(it, v) if m not in drop else None
                if w is not None:
                    drop.add(m)
                    ag = w
                    if h == '$':
                        h = '•'
                    break
        if h == '$':
            if any(it[0] == 'app' and it[1] in EVK and it[2][0] == v for it in items):
                h = '•'
            else:
                continue
        if h == '•' and not fut and any(past_mark(it, v) for it in items):
            h = '■'
        if h == '■':
            drop |= {m for m, it in enumerate(items) if it == ('app', '<', [v, AT])}
        items[j] = ('app', h, [v, ag])
    return [it for m, it in enumerate(items) if m not in drop]


def factive(items):
    """Снять пункт X, если в той же последовательности есть фактивный η/σ/ψφ с X."""
    emb = set()
    for i in items:
        if i[0] == 'app' and i[1] in FACTIVE:
            e = i[2][FACTIVE[i[1]]]
            emb.add(akey(e))
            emb.update(akey(y) for y in as_list(e))
    return [i for i in items if akey(i) not in emb]


def count_of(i):
    if i[0] == 'app' and i[1] == '=':
        a, b = i[2]
        if a[0] == 'app' and a[1] == '#' and b[0] == 'num':
            return a, b
        if b[0] == 'app' and b[1] == '#' and a[0] == 'num':
            return b, a
    return None


def flag_of(x, v):
    """Для пункта '= r v 1' с двузначным r вернуть терм 'r v'."""
    if x[0] == 'app' and x[1] == '=':
        for f, n in (x[2], x[2][::-1]):
            if f[0] == 'app' and f[1] in BIN and f[2] == [v] and n == ('num', '1'):
                return f
    return None


def partition(items):
    """Счёт по разбиению: '= # v [Y, = r v 1] m' при '= # w Y n' -> '= # v [Y, = r v 0] n-m'."""
    out = list(items)
    for j, it in enumerate(out):
        c = count_of(it)
        if not c:
            continue
        v, body = c[0][2]
        body = as_list(body)
        fl = [x for x in body if flag_of(x, v)]
        if len(fl) != 1:
            continue
        rest = sorted(akey(x) for x in body if x is not fl[0])
        for k2, it2 in enumerate(out):
            c2 = count_of(it2)
            if k2 == j or not c2:
                continue
            w, body2 = c2[0][2]
            if sorted(akey(subst(x, w, v)) for x in as_list(body2)) == rest:
                nb = [x for x in body if x is not fl[0]] + [('app', '=', [flag_of(fl[0], v), ('num', '0')])]
                n = canon_num(str(Decimal(c2[1][1]) - Decimal(c[1][1])))
                out[j] = ('app', '=', [('app', '#', [v, seqify(nb)]), ('num', n)])
                break
    return dedup(out)


def simple(t):
    if t[0] in ('var', 'lit', 'num', 'c'):
        return True
    return t[0] == 'app' and (t[1] in ('*', '++', '§') or (
        t[1] in CODES and CODES[t[1]][0] == 'f' and 'i' not in CODES[t[1]][2])) and all(simple(x) for x in t[2])


def flat(i):
    return i[0] == 'app' and (i[1] in FLATCMP or (i[1] in CODES and CODES[i[1]][0] in 'rs')) and all(
        simple(x) for x in i[2])


def anon(items):
    """$ v с единственным вхождением v в плоский пункт той же последовательности -> _."""
    out = list(items)
    for b in list(out):
        if b[0] == 'app' and b[1] == '$':
            v = b[2][0]
            occ = [i for i in out if i is not b and count(i, v)]
            if len(occ) == 1 and count(occ[0], v) == 1 and flat(occ[0]):
                out[out.index(occ[0])] = subst(occ[0], v, ANON)
                out.remove(b)
    return out


def normalize(ast):
    x = norm(hoist(rn(ast, {}, itertools.count())))
    ds = {(i[2][1][1], i[2][0]) for i in x[1] if i[0] == 'app' and i[1] in ('†', '¶')}
    return ('seq', [i for i in x[1] if not (
        i[0] == 'app' and i[1] in CODES and CODES[i[1]][0] == 's' and (i[1], i[2][0]) in ds)])


# ---------------- сериализация ----------------
def grp(i):
    if i[0] == 'decl':
        return 0
    if i[0] == 'act':
        return 4
    if i[0] == 'app' and i[1] in ('†', '¶'):
        return 1
    return 2 if is_binder(i) else 3


def varnames(n, out):
    if isinstance(n, tuple) and n and n[0] == 'var':
        out.add(n[1])
    elif isinstance(n, (tuple, list)):
        for y in n:
            varnames(y, out)
    return out


def fv(i):
    s = varnames(i, set())
    if is_binder(i):
        s.discard(i[2][0][1])
    return s


def order(items, nm):
    items = [i for i in items if not (i[0] == 'app' and i[1] == '†' and nm.get(i[2][0][1], '').startswith('†'))]
    own = {i[2][0][1] for i in items if is_binder(i)}
    pend = [(grp(i), r(i, nm), i) for i in items]
    out, bound = [], set()
    while pend:
        ready = [p for p in pend if (fv(p[2]) & own) <= bound]
        p = min(ready or pend, key=lambda q: (q[0], q[1]))
        pend.remove(p)
        out.append(p[1])
        if is_binder(p[2]):
            bound.add(p[2][2][0][1])
    return out


def r(n, nm):
    k = n[0]
    if k == 'var':
        return nm[n[1]]
    if k in ('lit', 'num', 'c', 'sort'):
        return n[1]
    if k == 'decl':
        return f'≔ {n[1]} {n[2]}'
    if k == 'seq':
        xs = order(n[1], nm)
        if not xs:
            raise Err('пустая последовательность')
        return xs[0] if len(xs) == 1 else '& ' + ' '.join(xs) if len(xs) == 2 else '[ ' + ' '.join(xs) + ' ]'
    if k == 'act':
        _, a, args, body = n
        parts = [a]
        for x in args:
            if x[0] == 'choice':
                parts.append('[ ' + ' '.join(sorted(r(y, nm) for y in x[1])) + ' ]')
        parts += sorted(r(x, nm) for x in args if x[0] == 'var')
        parts += [r(x, nm) for x in args if x[0] not in ('var', 'choice')]
        return ' '.join(parts + order(body[1], nm))
    h, a = n[1], list(n[2])
    if h in SYMM:
        a.sort(key=lambda x: (rank(x), r(x, nm)))
    if h == '|':
        ds = sorted(r(x, nm) for x in a)
        s = ds[-1]
        for d in reversed(ds[:-1]):
            s = f'| {d} {s}'
        return s
    return ' '.join([h] + [r(x, nm) for x in a])


def bound_vars(n, out):
    if isinstance(n, tuple):
        if n and n[0] == 'app' and (n[1] in BINDERS or n[1] in QUANT) and n[2] and n[2][0][0] == 'var':
            if n[2][0][1] not in out:
                out.append(n[2][0][1])
        if n and n[0] == 'act':
            out.extend(x[1] for x in n[2] if x[0] == 'var' and x[1] not in out)
        for y in n:
            bound_vars(y, out)
    elif isinstance(n, list):
        for y in n:
            bound_vars(y, out)
    return out


def render(msg):
    """Нормализованный AST -> строка: лексикографический минимум по именам переменных."""
    inline = {i[2][0][1]: '† ' + i[2][1][1] for i in msg[1]
              if i[0] == 'app' and i[1] == '†' and count(msg, i[2][0]) == 2}
    vs = [v for v in bound_vars(msg, []) if v not in inline]
    if len(vs) > len(NAMES):
        raise Err(f'больше {len(NAMES)} связанных переменных в сообщении')
    best = None
    for perm in itertools.permutations(NAMES, len(vs)):
        nm = dict(zip(vs, perm))
        nm.update(inline)
        s = ' '.join(order(msg[1], nm))
        if best is None or s < best:
            best = s
    return best


def canon(s, session=None):
    return render(normalize(parse(s, session)))

# ---------------- оценщик на конечной модели (подмножество языка) ----------------
# модель: {'t0': сек, 'ev': {id: (исполнитель, начало, конец)}, 'rel': {(код, арг...)},
#          'fn': {(код, арг...): значение}, 'wr': {(оп, событие, код, арг..., значение)}}
def holds(src, m, session=None):
    return ev(normalize(parse(src, session)), {}, m, False)


def ents(m):
    s = set(m['ev'])
    for t in m['rel']:
        s.update(t[1:])
    for t in m['fn']:
        s.update(t[1:])
    return s


def span(x, m):
    e = m['ev'].get(x) if isinstance(x, str) else None
    return (e[1], e[2]) if e else (x, x)


def val(t, env, m):
    k = t[0]
    if k == 'var':
        return env[t[1]]
    if k == 'num':
        return Fraction(t[1])
    if k == 'lit':
        return t[1]
    if t == AT:
        return m['t0']
    if k == 'c':
        return t[1]
    h, a = t[1], [val(x, env, m) for x in t[2]]
    if h == 'г':
        return m['ev'][a[0]][1]
    if h == 'χ':
        return m['ev'][a[0]][2] - m['ev'][a[0]][1]
    if h == 'β':
        return m['ev'][a[0]][0]
    if h == '++':
        return a[0] + a[1]
    if h == '*':
        return a[0] * a[1]
    if h == '§':
        return (m['t0'] // 86400 + a[0]) * 86400 + a[1] * 60
    key = (h,) + tuple(a)
    if key in m['fn']:
        return m['fn'][key]
    raise Err(f'оценка: нет значения {key}')


def ev_seq(its, env, m, fut):
    if not its:
        return True
    i, rest = its[0], its[1:]
    if i[0] == 'act':
        if i[1] != '>':
            raise Err('оценка: из актов поддержано только >')
        return ev(i[3], env, m, True) and ev_seq(rest, env, m, fut)
    if i[0] == 'app' and i[1] in ('$', '•', '■'):
        v = i[2][0][1]
        if i[1] == '$':
            dom = ents(m)
        else:
            ag = None if i[2][1] == ANON else val(i[2][1], env, m)
            dom = [e for e, (who, s, t) in m['ev'].items() if (ag is None or who == ag) and (
                t < m['t0'] if i[1] == '■' else (s >= m['t0'] if fut else True))]
        return any(ev_seq(rest, {**env, v: e}, m, fut) for e in dom)
    return ev(i, env, m, fut) and ev_seq(rest, env, m, fut)


def ev(n, env, m, fut):
    if n[0] == 'seq':
        return ev_seq(n[1], env, m, fut)
    h, a = n[1], n[2]
    if h == '~':
        return not ev(a[0], env, m, fut)
    if h == '|':
        return any(ev(x, env, m, fut) for x in a)
    if h in FLATCMP:
        x = [val(y, env, m) for y in a]
        if h == '=':
            return x[0] == x[1]
        if h == '!=':
            return x[0] != x[1]
        if h == '<':
            return span(x[0], m)[1] < span(x[1], m)[0]
        if h == '<=':
            return x[0] <= x[1]
        return x[1] <= x[0] <= x[2]
    if h in ('%', '±'):
        v, srt = a[0][1], a[1]
        for e in ents(m):
            if fut and e in m['ev'] and m['ev'][e][1] < m['t0']:
                continue
            if srt != ANON and (srt[1], e) not in m['rel']:
                continue
            e2 = {**env, v: e}
            if h == '±' and not ev(a[2], e2, m, fut):
                continue
            if not ev(a[-1], e2, m, fut):
                return False
        return True
    if h in (':', '^'):
        f = a[1]
        t = (h, val(a[0], env, m), f[1]) + tuple(val(x, env, m) for x in f[2]) + (val(a[2], env, m),)
        return t in m['wr']
    if h == 'н':
        return ('^', val(a[0], env, m), 'μ', val(a[1], env, m), 2) in m['wr']
    if h in CODES and CODES[h][0] in 'rs':
        return (h,) + tuple(val(x, env, m) for x in a) in m['rel']
    raise Err(f'оценка не поддерживает {h}')


# ---------------- самопроверка ----------------
def load_enc(path):
    out = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        mm = re.match(r'^\s*(M\d\d)\s*\|\s*(.+?)\s*$', line)
        if mm:
            out[mm[1]] = mm[2]
    return out


if __name__ == '__main__':
    n = 0
    E = load_enc(HERE / 'enc.txt')
    assert len(E) == 40, len(E)
    n += 1
    for mid, x in E.items():                       # каждая строка enc уже канонична
        assert canon(x) == x, (mid, canon(x))
        assert canon(canon(x)) == canon(x), mid
        n += 2
    ren = {'d': 'q', 'f': 'j', 'g': 'h', 'h': 'g', 'j': 'f', 'q': 'd'}
    for mid, x in E.items():                       # Ж3.4: переименование входа не меняет выход
        y = ' '.join(ren.get(t, t) for t in x.split())
        assert canon(y) == x, (mid, canon(y))
        n += 1
    B1 = '% d м & = ωλ d 0 π d tests/'
    PAIRS = [
        ('■ d B >= 1 χ d φε d 3 /src /dst ▲ -1 d', '■ d B <= χ d 1 φε d 3 /src /dst ▲ -1 d'),
        ('■ d B ~ <= 1 χ d φε d 3 /src /dst ▲ -1 d', E['M03']),
        ('$ d = β d B < χ d 1 φε d 3 /src /dst ▲ -1 d', E['M03']),           # B2
        ('• d A < d @ τ d λ log.txt φα d', E['M01']),
        ('& ■ d A & τ d λ log.txt φα d', E['M01']),
        ('■ q _ ■ j _ щ j ш q < j q', E['M07']),                            # И2.4 M07
        ('~ ~ = ωθ config.yaml 00', E['M02']),
        ('■ d _ -> г d = μ T7 1 ^ d μ T7 2', E['M06']),                     # И2.4 M35: н
        ('† d ζз = # f ψξ f d 5 = # g & = ων g 1 ψξ g d 3', E['M12']),      # Z1: 3 отвечают
        ('† d ζз = # f ψξ f d 5 = # g & = ων g 0 ψξ g d 2 = # h & ψξ h d = ων h 1 3', E['M12']),
        ('% d ж & $ f γ d f', E['M15']),                                    # И2.4 M15
        ('~ [ $ d ж d ~ γ d _ ]', E['M15']),
        ('% d ж ~ ~ γ d _', E['M15']),
        ('= ωμ Q1 * 3 ωμ Q2', E['M13']),
        ('■ f _ ■ d _ ζδ d φη f d η f ζδ d φζ d', E['M04']),                # фактивность η
        ('~ | = ωθ config.yaml 1 = ωθ main.py 0', '!= ωθ main.py 0 ~ = ωθ config.yaml 1'),
        ('± d _ & м d π d tests/ = ωλ d 0', E['M11']),
        ('? ■ d _ † f ζν φξ d f', E['M28']),
        ('= ωα † ζχ 0 ° = ωα † ζχ 1 < χ † ζχ 1', E['M26']),
        ('= ψβ ; 1 = # h [ ψε h ; = ψζ h 0 ψσ S h ] 1 = # j [ ■ q S φσ q j = ψχ q ; ] 2', E['M32']),
        ('> † d ж ± f _ φλ f d 90 [ • g R φν g d 1 = ψχ g f ]', E['M25']),
        ('~ [ $ d м d ~ & = ωλ d 0 π d tests/ ]', B1),                       # B1, ветвь 1
        ('~ [ $ d м d | ~ = ωλ d 0 ~ π d tests/ ]', B1),                     # B1, ветвь 2
    ]
    SPEC_EX = ['■ d B :: χ d 10 20 щ d', '% d ж <= ωτ d 50', '≔ notes.md з ? d = ωθ notes.md d',
               '> • d R < d § 1 120 φκ d', '= # d ψλ d † ζκ 7', '≔ a.txt з ~ & ■ d _ - d κ a.txt',
               '† d ж × f = β f B ~ [ × g < 30 χ g φθ g d ] φθ f d']
    for x in SPEC_EX:                              # примеры спецификации каноничны
        assert canon(x) == x, (x, canon(x))
        n += 1
    PAIRS += [('$ d = β d B < d @ щ d :: χ d 10 20', SPEC_EX[0]), ('~ [ $ d ж d ~ <= ωτ d 50 ]', SPEC_EX[1])]
    for a, b in PAIRS:
        assert canon(a) == canon(b), (a, canon(a), canon(b))
        assert canon(canon(a)) == canon(a), a
        n += 2
    REJECT = [
        ('= ωθ cоnfig.yaml 0', 'смешение'),                    # кириллическая о в литерале
        ('= ψo d 0', 'смешение'),                              # латинская o в коде
        ('■ d А + d δ А λ README', 'необъявленный'),           # кириллическая А вместо A
        ('≔ А ζξ = ωθ config.yaml 0', 'двойник'),              # объявление двойника A
        ('■ d A φω d', 'неизвестный знак'),
        ('= ωθ foo.txt 0', 'без сорта'),
        ('= ωθ config.yaml', 'конец'),
        ('■ d A ] φα d', 'не может начинать'),
        ('γ T3 C', 'ошибка сорта'),                            # Y3
        ('■ d _ ^ d ων db1 1', 'запись в O'),
        ('= μ T7 5', 'диапазон'),
        ('= ωθ d 0', 'свободная'),
        ('■ d _ - d κ † 3 ~ ψσ S β d', 'код сорта'),           # з -> 3
        ('■ d _ :: χ d 270 330 = д d 137 p d † ζψ', 'позиции пункта'),  # р -> p
    ]
    for s, why in REJECT:
        try:
            canon(s)
        except Err as e:
            assert why in str(e), (s, str(e))
        else:
            raise AssertionError(f'принято недопустимое: {s}')
        n += 1
    # молчаливая подмена • вместо ■ проходит, но даёт другой смысл (не «до t0»)
    assert canon('• d A τ d λ log.txt φα d') != E['M01']
    n += 1
    # Ж3.1: M19 истинна на конечном журнале из трёх бэкапов через 6 ч по 20 мин
    ev3 = {'b1': ('Z', 0, 1200), 'b2': ('Z', 21600, 22800), 'b3': ('Z', 43200, 44400)}
    m3 = {'t0': 46800, 'ev': ev3, 'rel': {('φκ', k) for k in ev3}, 'fn': {}, 'wr': set()}
    assert holds(E['M19'], m3)
    m2 = {**m3, 'ev': {k: v for k, v in ev3.items() if k != 'b2'}, 'rel': {('φκ', 'b1'), ('φκ', 'b3')}}
    assert not holds(E['M19'], m2)
    # Z4: событие в поручении — после t0; прошлое назначение поручение не выполняет
    zp = {'t0': 200, 'ev': {'a1': ('R', 100, 110)}, 'rel': set(), 'fn': {}, 'wr': {(':', 'a1', 'θ', 'T9', 'F')}}
    zf = {**zp, 'ev': {'a1': ('R', 300, 310)}}
    assert not holds('> • d R : d θ T9 F', zp)
    assert holds('> • d R : d θ T9 F', zf)
    n += 4
    print(f'OK: {n} asserts')

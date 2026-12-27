"""«Сигнатура» — прототип: parse / normalize / render / canon. Только stdlib.

Спецификация: notes/artifacts/proto-signatura.md. Запуск самопроверки:
  .venv/bin/python proto/signatura/lang.py
"""
import itertools, math, pathlib, re, string, sys, unicodedata
from copy import deepcopy
from decimal import Decimal


class LangError(ValueError):
    pass


# ---------------------------------------------------------------- лексикон
OPS = {'д': (), 'ж': ('msg',), 'й': (), 'л': (), 'ц': (), 'ы': ('new',), 'щ': ('prog',),
       'ш': (), 'ъ': ('data', 'data'), 'э': ('res',), 'ю': (), 'я': ()}
SORTS = {  # код: класс ('' — обычная сущность)
    'ыд': '', 'ыж': '', 'ый': 'prog', 'ыл': 'prog', 'ыц': '', 'ыш': '', 'ыщ': '', 'ыъ': '',
    'ыы': '', 'ыэ': '', 'ыю': 'prog', 'ыя': '',
    'дд': '', 'дж': '', 'дй': '', 'дл': '', 'дц': '', 'дш': '', 'дщ': '', 'дъ': '', 'ды': '',
    'дэ': '', 'дю': 'prog', 'дя': 'prog',
    'жд': '', 'жж': 'new', 'жю': '', 'жй': 'data', 'жл': 'data', 'жц': 'data', 'жш': 'data',
    'жщ': 'res', 'жъ': 'prog', 'жы': 'msg', 'жэ': 'msg', 'жя': 'prog',
    'йд': 'msg', 'йж': 'new', 'йй': 'new', 'йц': 'new', 'йщ': 'msg', 'йъ': 'msg',
    'йл': '', 'йш': '',
}
ATTRS = {  # код: (число термов, домен)
    'эд': (1, 'int0'), 'эж': (1, 'int'), 'эй': (1, 'circ'), 'эл': (1, 'unit'), 'эц': (1, 'real0'),
    'эш': (2, 'real0'), 'эщ': (1, 'bin'), 'эъ': (1, 'int0'), 'эы': (1, 'int'), 'ээ': (1, 'bin'),
    'эю': (1, 'unit'), 'эя': (1, 'real0'), 'лд': (1, 'real0'), 'лц': (1, 'real0'),
    'лш': (1, 'int0'), 'лщ': (1, 'unit'), 'лъ': (1, 'bin'), 'лю': (1, 'bin'), 'лй': (1, 'int0'),
    'лл': (1, 'bin'),
}
RELS = {'юд': 2, 'юж': 2, 'юй': 2, 'юл': 2, 'юц': 2, 'юш': 2, 'ющ': 2, 'юы': 1, 'юэ': 2}
FUNCS = {'яж': 0, 'яш': 0, 'ящ': 0, 'лэ': 0}
AGGS = {'яд': 'Dv', 'яй': 'ADx', 'ял': 'DFv', 'яц': 'ADv', 'лж': 'Dv'}
AGG_DOM = {'яд': 'int0', 'ял': 'unit', 'лж': 'real0'}
D0, D1 = Decimal(0), Decimal(1)
DOMS = {'int0': (D0, None, True), 'int': (None, None, True), 'bin': (D0, D1, True),
        'unit': (D0, D1, False), 'real0': (D0, None, False), 'circ': (None, None, False)}

CLS = {}
for _d, _k in ((OPS, 'op'), (SORTS, 'sort'), (ATTRS, 'attr'), (RELS, 'rel'), (FUNCS, 'fn'), (AGGS, 'agg')):
    for _c in _d:
        assert _c not in CLS, _c
        CLS[_c] = _k

CYR = set('джйлцшщъыэюя')
assert all(ch in CYR for c in CLS for ch in c)
FAC = 'βζλξσψδθ'                  # фасеты, в каноническом порядке
GREEK = set(FAC + 'μπφ' + 'ΓΘΛΦΩ')
VARS = 'ΞΨΣΠΔ'                    # переменные, в порядке канонического переименования
STRUCT = set('!?;()=^*|:<>~@_≤≥→×')
LIT_START = set(string.ascii_letters + '/#')
LIT_CH = LIT_START | set(string.digits + '_.-')
BARE_RE = re.compile(r'[A-Za-z/#][A-Za-z0-9_./#-]*')
NUM_RE = re.compile(r'[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:d(?:\d+h)?|h)?')
TIME_RE = re.compile(r'([+-]?)(\d+)(?:(d)(?:(\d+)h)?|(h))')
DIGITS = set(string.digits)

HEADER = {x: 'йл' for x in 'ABCDEFRS'}
HEADER.update({x: 'йш' for x in ('T3', 'T7', 'T9')})


# ---------------------------------------------------------------- лексер
def bad_char(c, i):
    return (f'недопущенный символ {c!r} U+{ord(c):04X} {unicodedata.name(c, "?")} '
            f'в позиции {i} (омоглиф или чужая письменность; нелатинское имя — только в "…")')


def lex(s):
    toks, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c == ' ':
            i += 1
        elif c == '"':
            j = s.find('"', i + 1)
            if j < 0:
                raise LangError('незакрытая кавычка')
            body = s[i + 1:j]
            if not body or any(ord(ch) < 32 for ch in body):
                raise LangError('пустой или управляющий литерал в кавычках')
            toks.append(('LIT', body)); i = j + 1
        elif c in LIT_START:
            j = i
            while j < n and s[j] in LIT_CH:
                j += 1
            toks.append(('LIT', s[i:j])); i = j
        elif c in DIGITS or c == '.' or (c in '+-' and i + 1 < n and (s[i + 1] in DIGITS or s[i + 1] == '.')):
            m = NUM_RE.match(s, i)
            if not m:
                raise LangError(f'плохое число в позиции {i}')
            toks.append(('NUM', m.group())); i = m.end()
        elif c in CYR:
            j = i
            while j < n and s[j] in CYR:
                j += 1
            code = s[i:j]
            if code not in CLS:
                raise LangError(f'неизвестный код {code!r} в позиции {i}')
            toks.append(('CODE', code)); i = j
        elif c in GREEK:
            toks.append(('G', c)); i += 1
        elif c in VARS:
            toks.append(('VAR', c)); i += 1
        elif s.startswith('!!', i):
            toks.append(('S', '!!')); i += 2
        elif s.startswith('+!', i):
            toks.append(('S', '+!')); i += 2
        elif c in STRUCT:
            toks.append(('S', c)); i += 1
        else:
            raise LangError(bad_char(c, i))
    return toks


def norm_time(t):
    m = TIME_RE.fullmatch(t)
    if not m:
        raise LangError(f'плохое время {t}')
    sign, num, d, hh, h = m.groups()
    N = int(sign + num)
    if d:
        if hh is None:
            return f'{N}d'
        if int(hh) > 23:
            raise LangError(f'час вне 0..23: {t}')
        return f'{N}d{int(hh)}h'
    if N == 0:
        raise LangError('окно 0h пусто')
    return f'{N}h'


def sort_ok(code, need):
    c = SORTS[code]
    return c in ('new', 'msg') if need == 'new' else c == need


# ---------------------------------------------------------------- парсер
class P:
    def __init__(s, toks):
        s.t, s.i, s.defs, s.vid = toks, 0, {}, {}

    def peek(s, k=0):
        j = s.i + k
        return s.t[j] if j < len(s.t) else ('EOF', '')

    def next(s):
        tk = s.peek(); s.i += 1; return tk

    def is_(s, typ, val=None, k=0):
        tk = s.peek(k)
        return tk[0] == typ and (val is None or tk[1] == val)

    def expect(s, typ, val):
        if not s.is_(typ, val):
            raise LangError(f'ожидалось {val!r}, получено {s.peek()[1] or "конец"!r}')
        return s.next()

    def code_cls(s, k=0):
        tk = s.peek(k)
        return CLS[tk[1]] if tk[0] == 'CODE' else None

    def at_end(s):
        return s.peek()[0] == 'EOF' or (s.peek()[0] == 'S' and s.peek()[1] in ';)|')

    def int_(s, txt):
        d = Decimal(txt)
        if d != d.to_integral_value() or d < 0 or txt[0] in '+-':
            raise LangError(f'ожидалось целое ≥0: {txt}')
        return int(d)

    # сообщение и конъюнкты
    def message(s):
        cj = [s.conj()]
        while s.is_('S', ';'):
            s.next(); cj.append(s.conj())
        if s.peek()[0] != 'EOF':
            raise LangError(f'лишний знак {s.peek()[1]!r}')
        return cj

    def conj(s):
        if s.is_('S', '+!'):
            s.next(); return {'act': '+!'}
        if s.is_('S', '~') and s.is_('S', '!!', 1):
            s.i += 2
            return {'act': '~!!', 'c': None if s.at_end() else s.clause()}
        if s.is_('S', '!!'):
            s.next(); return {'act': '!!', 'f': s.facets()}
        if s.is_('S', '?') and s.is_('S', '!', 1):
            s.i += 2
            alts = [s.clause()]
            while s.is_('S', '|'):
                s.next(); alts.append(s.clause())
            if len(alts) < 2:
                raise LangError('?! требует не меньше двух альтернатив через |')
            return {'act': '?!', 'alts': alts}
        for a in ('!', '?'):
            if s.is_('S', a):
                s.next(); return {'act': a, 'c': s.clause()}
        return {'act': '', 'c': s.clause()}

    # клаузы
    def clause(s):
        tk = s.peek()
        if tk == ('S', '~'):
            s.next(); return {'t': 'neg', 'c': s.clause()}
        if tk[0] == 'NUM' and s.code_cls(1) == 'op':
            n = s.int_(s.next()[1]); e = s.event(); e['n'] = n; return e
        if tk[0] == 'CODE':
            k = CLS[tk[1]]
            if k == 'op':
                return s.event()
            if k == 'attr':
                return s.attr_clause()
            if k == 'rel':
                r = s.next()[1]
                return {'t': 'rel', 'r': r, 'args': [s.term() for _ in range(RELS[r])]}
            if k == 'agg':
                return s.agg()
            raise LangError(f'клауза не может начинаться с {tk[1]} ({k})')
        if tk[0] == 'G':
            g = s.next()[1]
            if g == 'σ':
                e = s.term(); return {'t': 'sig', 'e': e, 'v': s.value()}
            if g == 'μ':
                v = s.value(); h = s.term(); return {'t': 'mu', 'v': v, 'h': h, 'c': s.clause()}
            if g == 'Γ':
                s.expect('S', '(')
                if s.is_('S', '^') or s.peek()[0] == 'VAR':
                    x = {'t': 'xt', 'x': s.term()}
                else:
                    x = {'t': 'xc', 'c': s.clause()}
                s.expect('S', ')')
                return {'t': 'Γ', 'x': x, 'c': s.clause()}
            if g == 'Θ':
                h = s.term(); x = s.term(); return {'t': 'Θ', 'h': h, 'x': x, 'c': s.clause()}
            if g == 'Λ':
                return {'t': 'Λ', 'c': s.clause()}
            if g == 'Ω':
                h = s.term(); return {'t': 'Ω', 'h': h, 'c': s.clause()}
            if g == 'Φ':
                h = s.term(); return {'t': 'Φ', 'h': h, 'x': s.term()}
            if g == 'π':
                s.expect('S', '('); a = s.clause(); s.expect('S', ')')
                return {'t': 'π', 'a': a, 'c': s.clause()}
            if g == 'φ':
                return {'t': 'φ', 'c': s.clause()}
            raise LangError(f'фасет {g} не может начинать клаузу')
        if tk == ('S', '@'):
            s.next(); s.expect('S', '(')
            d = s.clause()
            if d['t'] not in ('ev', 'tr') or d.get('n') is not None:
                raise LangError('после @ в скобках — описание события или перехода')
            s.expect('S', ')')
            return {'t': '@', 'd': d, 'c': s.clause()}
        raise LangError(f'неожиданное {tk[1] or "конец"!r} в начале клаузы')

    def event(s):
        op = s.next()[1]
        sorts = []
        for need in OPS[op]:
            if s.code_cls() != 'sort':
                raise LangError(f'операции {op} нужен сорт класса {need}')
            c = s.next()[1]
            if not sort_ok(c, need):
                raise LangError(f'сорт {c} недопустим в операции {op} (нужен класс {need})')
            sorts.append(c)
        if op == 'ъ' and sorts[0] == sorts[1]:
            raise LangError('ъ: сорта входа и выхода совпадают')
        r = s.restr(False) if s.is_('S', '(') else []
        return {'t': 'ev', 'n': None, 'op': op, 's': sorts, 'r': r, 'f': s.facets()}

    def facets(s):
        f = []
        while s.peek()[0] == 'G' and s.peek()[1] in FAC:
            f.append(s.facet())
        names = [x['g'] for x in f]
        if len(set(names)) != len(names):
            raise LangError('фасет повторён в одном событии')
        return f

    def facet(s):
        g = s.next()[1]
        if g in 'βζξψ':
            return {'g': g, 'x': s.term()}
        if g == 'σ':
            return {'g': g, 'v': s.value()}
        if g == 'δ':
            s.expect('S', '('); c = s.clause(); s.expect('S', ')'); return {'g': g, 'c': c}
        if g == 'θ':
            return {'g': g, 'c': s.clause()}
        cmp = ''
        if s.peek()[0] == 'S' and s.peek()[1] in '<>≥':
            cmp = s.next()[1]
        if s.peek()[0] == 'NUM' and TIME_RE.fullmatch(s.peek()[1]):
            return {'g': g, 'cmp': cmp, 'tm': norm_time(s.next()[1])}
        return {'g': g, 'cmp': cmp, 'x': s.term()}

    def restr(s, allow_fac):
        s.expect('S', '(')
        items = [s.ritem(allow_fac)]
        while s.is_('S', ';'):
            s.next(); items.append(s.ritem(allow_fac))
        s.expect('S', ')')
        return items

    def ritem(s, allow_fac):
        k = s.code_cls()
        if k == 'attr':
            a = s.next()[1]
            args = [s.term() for _ in range(ATTRS[a][0] - 1)]
            v = s.value()
            if s.is_('S', '→'):
                s.next(); v2 = s.value()
                return {'t': 'rtr', 'a': a, 'args': args, 'v1': v, 'v2': v2, 'f': s.facets()}
            return {'t': 'rst', 'a': a, 'args': args, 'v': v}
        if k == 'rel':
            r = s.next()[1]
            return {'t': 'rrel', 'r': r, 'args': [s.term() for _ in range(RELS[r] - 1)]}
        if allow_fac and s.peek()[0] == 'G' and s.peek()[1] in FAC:
            return {'t': 'rfac', 'f': s.facet()}
        raise LangError(f'в скобках ограничений ожидался атрибут или отношение, получено {s.peek()[1]!r}')

    def attr_clause(s):
        a = s.next()[1]
        args = [s.term() for _ in range(ATTRS[a][0])]
        v = s.value()
        if s.is_('S', '→'):
            s.next(); v2 = s.value()
            return {'t': 'tr', 'a': a, 'args': args, 'v1': v, 'v2': v2, 'f': s.facets()}
        return {'t': 'st', 'a': a, 'args': args, 'v': v}

    def agg(s):
        g = s.next()[1]
        node = {'t': 'agg', 'g': g}
        for ch in AGGS[g]:
            if ch == 'A':
                if s.code_cls() != 'attr':
                    raise LangError(f'{g}: нужен код атрибута')
                node['a'] = s.next()[1]
            elif ch == 'D':
                node['d'] = s.cls()
            elif ch == 'F':
                node['fl'] = s.restr(True)
            elif ch == 'x':
                node['x'] = s.term()
            else:
                node['v'] = s.value()
        return node

    def cls(s):
        if s.is_('S', '('):
            s.next(); d = s.cls(); s.expect('S', ')'); return d
        q = ''
        if s.is_('S', '^') and s.is_('S', '*', 1):
            s.i += 2; q = '^*'
        return {'t': 'd', 'q': q, 'b': s.body()}

    def body(s):
        if s.is_('S', '('):
            s.next(); b = s.body(); s.expect('S', ')'); return b
        k = s.code_cls()
        if k == 'op':
            return s.event()
        if k == 'sort':
            sorts = [s.next()[1]]
            while s.is_('S', '|') and s.code_cls(1) == 'sort':
                s.next(); sorts.append(s.next()[1])
            r = s.restr(False) if s.is_('S', '(') else []
            return {'t': 'sd', 's': sorts, 'r': r}
        raise LangError(f'ожидалось описание (сорт или операция), получено {s.peek()[1] or "конец"!r}')

    def term(s):
        tk = s.peek()
        if tk[0] == 'LIT':
            s.next(); return {'t': 'lit', 'v': tk[1], 's': None}
        if tk[0] == 'VAR':
            s.next()
            vid = s.vid.setdefault(tk[1], len(s.vid))
            if s.is_('S', '='):
                s.next()
                if vid in s.defs:
                    raise LangError(f'метка {tk[1]} определена дважды')
                s.defs[vid] = s.term()
            return {'t': 'var', 'id': vid}
        if tk[0] == 'CODE':
            k = CLS[tk[1]]
            if k == 'sort' and s.peek(1)[0] == 'LIT':
                s.next(); return {'t': 'lit', 'v': s.next()[1], 's': tk[1]}
            if k == 'fn':
                s.next(); return {'t': 'fn', 'f': tk[1], 'x': s.term()}
            if k in ('sort', 'op'):
                return {'t': 'd', 'q': '', 'b': s.body()}
            raise LangError(f'{tk[1]} ({k}) не может быть термом')
        if tk[0] == 'NUM' and s.code_cls(1) == 'sort':
            n = s.int_(s.next()[1]); return {'t': 'd', 'q': 'n', 'n': n, 'b': s.body()}
        if tk == ('S', '^'):
            s.next()
            if s.is_('S', '!'):
                s.next(); return {'t': 'last'}
            if s.is_('S', '*'):
                s.next(); return {'t': 'd', 'q': '^*', 'b': s.body()}
            return {'t': 'd', 'q': '^', 'b': s.body()}
        if tk == ('S', '*'):
            s.next(); return {'t': 'd', 'q': '*', 'b': s.body()}
        if tk == ('S', '('):
            s.next(); t = s.term(); s.expect('S', ')'); return t
        if tk == ('S', '_'):
            s.next(); return {'t': 'hole'}
        if tk == ('S', '@'):
            s.next(); return {'t': 'at'}
        raise LangError(f'ожидался терм, получено {tk[1] or "конец"!r}')

    def value(s):
        tk = s.peek()
        if tk == ('S', '_'):
            s.next(); return {'k': 'hole'}
        if tk[0] == 'S' and tk[1] in '<>≤≥':
            s.next(); return {'k': 'cmp', 'op': tk[1], 'x': s.num()}
        a = s.num()
        if s.is_('S', ':'):
            s.next(); return {'k': 'iv', 'a': a, 'b': s.num()}
        if s.is_('S', '×'):
            s.next(); s.expect('S', '(')
            if s.code_cls() != 'attr':
                raise LangError('после n×( нужен атрибут')
            at = s.next()[1]
            args = [s.term() for _ in range(ATTRS[at][0])]
            s.expect('S', ')')
            return {'k': 'mul', 'n': a, 'a': at, 'args': args}
        return {'k': 'num', 'x': a}

    def num(s):
        tk = s.peek()
        if tk[0] != 'NUM':
            raise LangError(f'ожидалось число, получено {tk[1] or "конец"!r}')
        if tk[1][-1] in 'dh':
            raise LangError(f'время {tk[1]} допустимо только после λ')
        s.next()
        return Decimal(tk[1])


# ---------------------------------------------------------------- обход
def walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from walk(v)
    elif isinstance(x, list):
        for i in x:
            yield from walk(i)


def tmap(x, f):
    if isinstance(x, dict):
        r = f(x)
        if r is not None:
            return r
        return {k: tmap(v, f) for k, v in x.items()}
    if isinstance(x, list):
        return [tmap(i, f) for i in x]
    return x


def post(x, f):
    if isinstance(x, dict):
        return f({k: post(v, f) for k, v in x.items()})
    if isinstance(x, list):
        return [post(i, f) for i in x]
    return x


# ---------------------------------------------------------------- проверка сортов
def tsort(t, m):
    if t['t'] == 'lit':
        return m['header'].get(t['v']) or m['ls'].get(t['v'])
    if t['t'] == 'd' and t['b']['t'] == 'sd' and len(t['b']['s']) == 1:
        return t['b']['s'][0]
    return None


def check(m):
    header, ls = m['header'], {}
    allnodes = [m['cj'], list(m['defs'].values())]
    for n in walk(allnodes):
        if n.get('t') == 'lit':
            v, srt = n['v'], n['s']
            if v in header:
                if srt and srt != header[v]:
                    raise LangError(f'литерал {v} объявлен в заголовке как {header[v]}, а не {srt}')
            elif srt:
                if ls.setdefault(v, srt) != srt:
                    raise LangError(f'литерал {v} получил два сорта: {ls[v]} и {srt}')
    for n in walk(allnodes):
        if n.get('t') == 'lit':
            if n['v'] not in header and n['v'] not in ls:
                raise LangError(f'литерал без сорта: {n["v"]} (нужно «СОРТ {n["v"]}» хотя бы в одном вхождении)')
            n['s'] = None
    m['ls'] = ls
    for d in m['defs'].values():
        if d['t'] == 'd' and d['q'] in ('*', 'n'):
            raise LangError('метка ставится только на ∃-описание или определённый терм')
    for n in walk(allnodes):
        t = n.get('t')
        if t == 'ev':
            beta = [f['x'] for f in n['f'] if f['g'] == 'β']
            srt = tsort(beta[0], m) if beta else None
            if srt:
                if n['op'] == 'щ' and srt != n['s'][0]:
                    raise LangError(f'щ {n["s"][0]}: β сорта {srt}')
                if n['op'] == 'ъ' and srt not in (n['s'][0], 'ыд'):
                    raise LangError(f'ъ: β сорта {srt}, нужен {n["s"][0]} или ыд')
                if n['op'] == 'д' and srt != 'йш':
                    raise LangError('д: β должен быть задачей (йш)')
        elif t == 'rel':
            srt = tsort(n['args'][0], m)
            if n['r'] == 'юд' and srt and srt != 'йш':
                raise LangError('юд: первый аргумент — задача (йш)')
            if n['r'] == 'юж' and srt == 'йш':
                raise LangError('юж: для задачи используйте юд')
    return m


def parse(s, header=None):
    p = P(lex(s))
    cj = p.message()
    return check({'cj': cj, 'defs': p.defs, 'header': HEADER if header is None else header})


# ---------------------------------------------------------------- печать
NOSP_AFTER = set('(=^*~!?;|')
NOSP_BEFORE = set(');|(')
VALSTART = set(string.digits + '.<>≤≥→-+×')
LITCH_R = set(string.ascii_letters + string.digits + '_./#-"')


def J(*parts):
    out = ''
    for p in parts:
        if not p:
            continue
        if not out:
            out = p
            continue
        x, y = out[-1], p[0]
        if x in NOSP_AFTER or y in NOSP_BEFORE or (y in VALSTART and x not in LITCH_R):
            out += p
        else:
            out += ' ' + p
    return out


class St:
    def __init__(s, mode, m):
        s.mode, s.ls, s.defs, s.header = mode, m['ls'], m['defs'], m['header']
        s.seen, s.names = set(), {}


def fmt(d):
    d = d.normalize()
    if d == 0:
        return '0'
    s = format(d, 'f')
    if s.startswith('0.'):
        s = s[1:]
    elif s.startswith('-0.'):
        s = '-' + s[2:]
    return s


def RV(v, st):
    k = v['k']
    if k == 'hole':
        return '_'
    if k == 'num':
        return fmt(v['x'])
    if k == 'iv':
        return fmt(v['a']) + ':' + fmt(v['b'])
    if k == 'cmp':
        return v['op'] + fmt(v['x'])
    return fmt(v['n']) + '×(' + J(v['a'], *RTs(v['args'], st)) + ')'


def RT(t, st, par=False):
    k = t['t']
    if k == 'lit':
        v = t['v']
        s = v if BARE_RE.fullmatch(v) else '"' + v + '"'
        if st.mode == 'final' and v not in st.header and v not in st.seen:
            st.seen.add(v)
            return st.ls[v] + ' ' + s
        return s
    if k == 'var':
        if st.mode == 'mask':
            return '\x00'
        if st.mode == 'plain':
            return f'\x01{t["id"]}\x01'
        vid = t['id']
        if vid not in st.names:
            if len(st.names) >= len(VARS):
                raise LangError(f'больше {len(VARS)} переменных')
            st.names[vid] = VARS[len(st.names)]
            if vid in st.defs:
                return st.names[vid] + '=' + RT(st.defs[vid], st, par)
        return st.names[vid]
    if k == 'fn':
        return J(t['f'], RT(t['x'], st))
    if k == 'last':
        return '^!'
    if k == 'hole':
        return '_'
    if k == 'at':
        return '@'
    b = RB(t['b'], st)
    if t['b']['t'] == 'ev' and par:
        b = '(' + b + ')'
    q = str(t['n']) if t['q'] == 'n' else t['q']
    return q + b


def RTs(args, st):
    out = []
    for i, t in enumerate(args):
        s = RT(t, st)
        if (t['t'] == 'd' and t['q'] == '' and t['b']['t'] == 'sd' and not t['b']['r']
                and i + 1 < len(args) and args[i + 1]['t'] == 'lit'):
            s = '(' + s + ')'
        out.append(s)
    return out


def RB(b, st):
    if b['t'] == 'sd':
        return '|'.join(b['s']) + RR(b['r'], st)
    return RE(b, st)


def RR(r, st):
    return '(' + ';'.join(RI(i, st) for i in r) + ')' if r else ''


def RI(i, st):
    k = i['t']
    if k == 'rst':
        return J(i['a'], *RTs(i['args'], st), RV(i['v'], st))
    if k == 'rtr':
        return J(i['a'], *RTs(i['args'], st), RV(i['v1'], st) + '→' + RV(i['v2'], st), *RFs(i['f'], st))
    if k == 'rrel':
        return J(i['r'], *RTs(i['args'], st))
    return RF(i['f'], st)


def RE(e, st):
    head = (str(e['n']) if e.get('n') is not None else '') + J(e['op'], *e['s'])
    head += RR(e['r'], st)
    return J(head, *RFs(e['f'], st))


def RFs(fs, st):
    return [RF(f, st, i + 1 < len(fs)) for i, f in enumerate(fs)]


def RF(f, st, par=False):
    g = f['g']
    if g in 'βζξψ':
        return J(g, RT(f['x'], st, par))
    if g == 'σ':
        return g + RV(f['v'], st)
    if g == 'δ':
        return 'δ(' + RC(f['c'], st) + ')'
    if g == 'θ':
        return J('θ', RC(f['c'], st))
    if 'tm' in f:
        return 'λ' + f['cmp'] + f['tm']
    t = RT(f['x'], st, par)
    return 'λ' + f['cmp'] + t if f['cmp'] else J('λ', t)


def RCls(d, st):
    b = d['b']
    return d['q'] + ('(' + RE(b, st) + ')' if b['t'] == 'ev' else RB(b, st))


def RC(c, st):
    k = c['t']
    if k == 'neg':
        return '~' + RC(c['c'], st)
    if k == 'ev':
        return RE(c, st)
    if k == 'st':
        return J(c['a'], *RTs(c['args'], st), RV(c['v'], st))
    if k == 'tr':
        return J(c['a'], *RTs(c['args'], st), RV(c['v1'], st) + '→' + RV(c['v2'], st), *RFs(c['f'], st))
    if k == 'rel':
        return J(c['r'], *RTs(c['args'], st))
    if k == 'agg':
        parts = [c['g']]
        if 'a' in c:
            parts.append(c['a'])
        parts.append(RCls(c['d'], st))
        if 'fl' in c:
            parts.append(RR(c['fl'], st))
        if 'x' in c:
            parts.append(RT(c['x'], st))
        if 'v' in c:
            parts.append(RV(c['v'], st))
        return J(*parts)
    if k == 'sig':
        e = RT(c['e'], st)
        return J('σ', e, RV(c['v'], st))
    if k == 'mu':
        head = 'μ' + RV(c['v'], st)
        h = RT(c['h'], st)
        return J(head, h, RC(c['c'], st))
    if k == 'Γ':
        x = c['x']
        inner = RT(x['x'], st) if x['t'] == 'xt' else RC(x['c'], st)
        return J('Γ(' + inner + ')', RC(c['c'], st))
    if k == 'Θ':
        h = RT(c['h'], st); x = RT(c['x'], st)
        return J('Θ', h, x, RC(c['c'], st))
    if k == 'Λ':
        return J('Λ', RC(c['c'], st))
    if k == 'Ω':
        h = RT(c['h'], st)
        return J('Ω', h, RC(c['c'], st))
    if k == 'Φ':
        h = RT(c['h'], st)
        return J('Φ', h, RT(c['x'], st))
    if k == 'π':
        a = RC(c['a'], st)
        return J('π(' + a + ')', RC(c['c'], st))
    if k == 'φ':
        return J('φ', RC(c['c'], st))
    if k == '@':
        d = RC(c['d'], st)
        return J('@(' + d + ')', RC(c['c'], st))
    raise AssertionError(k)


def RJ(cj, st):
    a = cj['act']
    if a == '+!':
        return '+!'
    if a == '!!':
        return J('!!', *RFs(cj['f'], st))
    if a == '~!!':
        return '~!!' + (RC(cj['c'], st) if cj.get('c') else '')
    if a == '?!':
        return '?!' + '|'.join([RC(x, st) for x in cj['alts']])
    return a + RC(cj['c'], st)


def render(m):
    st = St('final', m)
    return ';'.join([RJ(c, st) for c in m['cj']])


# ---------------------------------------------------------------- нормализатор
FLIP = {'<': '≥', '≥': '<', '>': '≤', '≤': '>'}


def nv(v, dom):
    lo, hi, isint = DOMS[dom]
    if v['k'] == 'iv':
        a, b = v['a'], v['b']
        if a == b:
            v = {'k': 'num', 'x': a}
        elif dom == 'circ':
            return v
        elif a > b:
            raise LangError(f'пустой интервал {fmt(a)}:{fmt(b)}')
        elif lo is not None and a == lo:
            v = {'k': 'cmp', 'op': '≤', 'x': b}
        elif hi is not None and b == hi:
            v = {'k': 'cmp', 'op': '≥', 'x': a}
        else:
            return v
    if v['k'] == 'cmp':
        op, x = v['op'], v['x']
        if isint and x == x.to_integral_value():
            if op == '>':
                op, x = '≥', x + 1
            elif op == '<':
                op, x = '≤', x - 1
        if (op == '≤' and lo is not None and x == lo) or (op == '≥' and hi is not None and x == hi):
            return {'k': 'num', 'x': x}
        return {'k': 'cmp', 'op': op, 'x': x}
    if v['k'] == 'num' and dom == 'bin' and v['x'] not in (D0, D1):
        raise LangError('бинарный атрибут принимает только 0 или 1')
    return v


def strip_psi(c, who):
    if c['t'] == 'ev':
        c['f'] = [f for f in c['f'] if not (f['g'] == 'ψ' and f['x']['t'] == 'lit' and f['x']['v'] == who)]


def local(n, m):
    t = n.get('t')
    mk = St('mask', m)
    if t in ('st', 'rst'):
        n['v'] = nv(n['v'], ATTRS[n['a']][1])
    elif t in ('tr', 'rtr'):
        d = ATTRS[n['a']][1]
        n['v1'], n['v2'] = nv(n['v1'], d), nv(n['v2'], d)
    elif t == 'sig':
        n['v'] = nv(n['v'], 'real0')
    elif t == 'mu':
        n['v'] = nv(n['v'], 'unit')
    elif t == 'agg' and 'v' in n:
        n['v'] = nv(n['v'], ATTRS[n['a']][1] if n['g'] == 'яц' else AGG_DOM[n['g']])
    elif t == 'neg':
        c = n['c']
        if c['t'] == 'neg':
            return c['c']
        if c['t'] == 'st':
            dom, v = ATTRS[c['a']][1], c['v']
            if dom == 'bin' and v['k'] == 'num':
                return {**c, 'v': {'k': 'num', 'x': D1 - v['x']}}
            if dom == 'int0' and v['k'] == 'num' and v['x'] == D0:
                return {**c, 'v': {'k': 'cmp', 'op': '≥', 'x': D1}}
            if v['k'] == 'cmp':
                return {**c, 'v': nv({'k': 'cmp', 'op': FLIP[v['op']], 'x': v['x']}, dom)}
    elif t == 'sd':
        n['s'] = sorted(set(n['s']))
        n['r'] = sorted(n['r'], key=lambda i: RI(i, mk))
    elif t == 'ev':
        n['r'] = sorted(n['r'], key=lambda i: RI(i, mk))
    elif t == 'Ω' and n['h']['t'] == 'lit':
        strip_psi(n['c'], n['h']['v'])
    elif t is None and n.get('g') == 'σ' and 'v' in n:
        n['v'] = nv(n['v'], 'real0')
    if isinstance(n.get('f'), list):
        n['f'] = sorted(n['f'], key=lambda f: FAC.index(f['g']))
    if 'fl' in n:
        n['fl'] = sorted(n['fl'], key=lambda i: RI(i, mk))
    return n


def labels(m):
    """Определённые метки (макросы) и метки с одним вхождением подставляются."""
    while True:
        cnt = {}
        for n in walk([m['cj'], list(m['defs'].values())]):
            if n.get('t') == 'var':
                cnt[n['id']] = cnt.get(n['id'], 0) + 1
        target = None
        for vid, d in m['defs'].items():
            if not (d['t'] == 'd' and d['q'] == '') or cnt.get(vid, 0) <= 1:
                target = vid
                break
        if target is None:
            return
        d = m['defs'].pop(target)
        f = lambda n: deepcopy(d) if n.get('t') == 'var' and n['id'] == target else None
        m['cj'] = tmap(m['cj'], f)
        m['defs'] = {k: tmap(v, f) for k, v in m['defs'].items()}


def defaults(cjs, m):
    mk = St('mask', m)
    for cj in cjs:
        if cj['act'] == '!':
            c = cj['c']
            if (c['t'] == 'ev' and c['op'] == 'я' and not c['r'] and c['n'] is None
                    and len(c['f']) == 1 and c['f'][0]['g'] == 'θ'):
                cj['c'] = c = c['f'][0]['c']
            tgt = c['c'] if c['t'] == '@' else c
            if tgt['t'] == 'neg':
                tgt = tgt['c']
            strip_psi(tgt, 'R')
        elif cj['act'] == '?!':
            for a in cj['alts']:
                strip_psi(a, 'S')
            cj['alts'].sort(key=lambda a: RC(a, mk))


def counts(cjs, m):
    """N5b-счёт: «из группы n» + «k с бинарным атрибутом=1» → форма с 0 (Z1, M12)."""
    pl = St('plain', m)

    def info(c):
        if c['act'] != '' or c['c']['t'] != 'agg' or c['c']['g'] != 'яд' or c['c']['v']['k'] != 'num':
            return None
        d = c['c']['d']
        b = d['b']
        if b['t'] != 'sd':
            return None
        bk = RCls({**d, 'b': {**b, 'r': []}}, pl)
        r, k = b['r'], c['c']['v']['x']
        if not r:
            return (bk, None, None, k)
        if (len(r) == 1 and r[0]['t'] == 'rst' and not r[0]['args'] and ATTRS[r[0]['a']][1] == 'bin'
                and r[0]['v']['k'] == 'num'):
            return (bk, r[0]['a'], r[0]['v']['x'], k)
        return None

    while True:
        inf = [info(c) for c in cjs]
        hit = False
        for i, a in enumerate(inf):
            if not a or a[1] is None or a[2] != 1:
                continue
            bk, at, _, k = a
            base = [b for b in inf if b and b[0] == bk and b[1] is None]
            zero = [b for b in inf if b and b[0] == bk and b[1] == at and b[2] == 0]
            if zero and base:
                if base[0][3] != zero[0][3] + k:
                    raise LangError('противоречивый счёт элементов группы')
                del cjs[i]
            elif zero:
                nc = deepcopy(cjs[i])
                nc['c']['d']['b']['r'] = []
                nc['c']['v'] = {'k': 'num', 'x': k + zero[0][3]}
                cjs[i] = nc
            elif base:
                if k > base[0][3]:
                    raise LangError('часть больше группы')
                nc = deepcopy(cjs[i])
                nc['c']['d']['b']['r'][0]['v'] = {'k': 'num', 'x': D0}
                nc['c']['v'] = {'k': 'num', 'x': base[0][3] - k}
                cjs[i] = nc
            else:
                continue
            hit = True
            break
        if not hit:
            return cjs


def deriv(c, out, st):
    """Ключи клауз, которые прямо следуют из истинности c (правила R1, R2, R5)."""
    def addev(t):
        if t.get('t') == 'd' and t['q'] == '' and t['b']['t'] == 'ev':
            out.add(RC(t['b'], st)); deriv(t['b'], out, st)
    k = c['t']
    if k == 'ev':
        for f in c['f']:
            if f['g'] == 'θ':
                out.add(RC(f['c'], st)); deriv(f['c'], out, st)
            elif 'x' in f:
                addev(f['x'])
    elif k == 'Γ':
        x = c['x']
        if x['t'] == 'xc':
            out.add(RC(x['c'], st)); deriv(x['c'], out, st)
        else:
            addev(x['x'])
        out.add(RC(c['c'], st)); deriv(c['c'], out, st)
    elif k == 'Θ':
        out.add(RC(c['c'], st)); deriv(c['c'], out, st)


def prune(cjs, m):
    st = St('plain', m)
    S = {'t': 'lit', 'v': 'S', 's': None}
    while True:
        keys = [RJ(c, st) for c in cjs]
        drop = None
        for i in sorted(range(len(cjs)), key=lambda i: keys[i], reverse=True):
            if keys.count(keys[i]) > 1:
                drop = i
                break
            if cjs[i]['act'] != '':
                continue
            out = set()
            for j, c in enumerate(cjs):
                if j == i:
                    continue
                if c['act'] == '':
                    deriv(c['c'], out, st)
                elif c['act'] == '?!':
                    for a in c['alts']:
                        out.add(RC({'t': 'Ω', 'h': S, 'c': a}, st))
            if keys[i] in out:
                drop = i
                break
        if drop is None:
            return cjs
        del cjs[drop]


def order(cjs, m):
    mk = St('mask', m)
    ks = sorted(cjs, key=lambda c: RJ(c, mk))
    groups = [list(g) for _, g in itertools.groupby(ks, key=lambda c: RJ(c, mk))]
    if math.prod(math.factorial(len(g)) for g in groups) > 5040:
        raise LangError('слишком много неразличимых конъюнктов')
    best = None
    for combo in itertools.product(*[itertools.permutations(g) for g in groups]):
        cand = [c for g in combo for c in g]
        s = render({**m, 'cj': cand})
        if best is None or s < best[0]:
            best = (s, cand)
    return best[1]


def normalize(m):
    m = deepcopy(m)
    labels(m)
    m['cj'] = post(m['cj'], lambda n: local(n, m))
    m['defs'] = {k: post(v, lambda n: local(n, m)) for k, v in m['defs'].items()}
    defaults(m['cj'], m)
    m['cj'] = counts(m['cj'], m)
    m['cj'] = prune(m['cj'], m)
    labels(m)
    m['cj'] = order(m['cj'], m)
    return m


def canon(s):
    return render(normalize(parse(s)))


# ---------------------------------------------------------------- самопроверка
PAIRS = [  # (другая допустимая запись, ключ enc или строка-эталон)
    ('яд ^*ыя(лъ1)3;яд ^*ыя5', 'M12'),                       # Z1/ФС.3: «3 отвечают»
    ('яд ^*ыя5;яд ^*ыя(лъ0)2', 'M12'),                       # порядок конъюнктов
    ('яд ^*ыя(лъ0)2;яд ^*ыя(лъ1)3', 'M12'),                  # мощность выводится из частей
    ('юд T3 C;я ψ C θ юд T3 C', 'M40'),                      # R2: θ-результат выводим
    ('я ψ йл C θ юд T3 C', 'M40'),                           # сорт литерала из заголовка снимается
    ('!я θ юд T9 F;!@(д β T9 ψ F) ж жэ β @ ξ S ψ R', 'M35'),  # N3c и умолчание ψ R
    ('ъ жц жш;щ ый λ>(ъ жц жш)', 'M07'),                     # R1 и лишние скобки
    ('лй Ψ>0→0;Γ(ээ Ψ0) лй Ψ=щ жъ>0→0', 'M04'),              # R5, место метки, имя, >0 → ≥1
    ('юл дд parse дж utils;юж parse ыш X', 'M05'),           # тип литерала переезжает
    ('л ψ B σ<1.0 ξ ыж /dst β3ыд ζ ыж /src λ-1d', 'M03'),    # порядок фасетов, число
    ('юй ^ыщ(эш ^ыъ≤10;эц0;эл≥0.50;эй345:15) ыц "Иван"', 'M10'),  # порядок ограничений
    ('юж *ыл ыш|ыц', 'M15'),                                 # порядок сортов в объединении
    ('μ0:.5 S юы ^*ый;μ>.5 E юы ^*ый', 'M22'),               # граница домена μ
    ('?!ы йй|ы йж β ^жю;Ω S ы йж β ^жю ψ S;Ω S ы йй', 'M36'),  # Ω выводимы из ?!, порядок |
    ('!ж йд β дц #42 λ<0d18h ψ R', 'M27'),                   # умолчание ψ R
    ('ц β ^ыд ψ Ψ;~Φ S Ψ', 'M23'),                           # переименование переменных
    ('юц ыя db1 Ξ=дй(юц дл DEFRA)', 'M09'),                  # метка с одним вхождением
    ('~~эд ыд config.yaml 0', 'M02'),                        # двойное отрицание
    ('ъ жй жл β ыд "log.txt" ψ A', 'M01'),                   # лишние кавычки
    ('!!λ≥+1d', 'M30'),                                      # знак + во времени
    ('μ0.8 S Γ(^(ю)) э жщ', 'M21'),                          # число и скобки
    ('щ дя(эы137) β ^дя σ270.0:330', 'M33'),
    ('Θ S Ξ=ящ ^ыл яд(щ ыл(лл1) β ^ыл λ лэ Ξ)2', 'M24'),     # метка-макрос раскрывается
    ('яд ^*ыя(лъ0)>1;яд ^*ыя5', 'яд ^*ыя(лъ0)≥2;яд ^*ыя5'),   # строгое → нестрогое на целых
    ('~лъ ыя db1 1', 'лъ ыя db1 0'),                         # отрицание бинарного атрибута
    ('~эд ыд a.txt ≤0', 'эд ыд a.txt ≥1'),                   # отрицание сравнения
]
REJECT = [  # (запись, подстрока причины)
    ('эд ыд cоnfig.yaml 0', 'недопущенный символ'),      # кириллическая о в латинском имени
    ('µ.8 S Γ(^ю) э жщ', 'недопущенный символ'),         # знак микро вместо μ
    ('Г(^ю) э жщ', 'недопущенный символ'),               # кириллическая Г вместо Γ
    ('юю ыд a.txt ыд b.txt', 'неизвестный код'),
    ('эд config.yaml 0', 'литерал без сорта'),
    ('эд ыд config.yaml', 'ожидалось число'),
    ('юж дд parse ыш X;', 'в начале клаузы'),
    ('щ жц β ыд a.txt', 'недопустим в операции'),
    ('юд дд parse ыц "Иван"', 'юд'),
    ('эд ыд a.txt 0;эд ыж a.txt 1', 'два сорта'),
    ('ял ж йщ ξ ^жд(ζ ды).5', 'ограничений'),
    ('щ ый λ>ъ жц жш)', 'лишний знак'),
]

if __name__ == '__main__':
    n, fails = [0], []

    def ok(cond, msg):
        n[0] += 1
        if not cond:
            fails.append(msg)

    def safe(s):
        try:
            return canon(s)
        except LangError as e:
            return f'<ошибка: {e}>'

    enc = {}
    for line in pathlib.Path(__file__).with_name('enc.txt').read_text(encoding='utf-8').splitlines():
        mm = re.match(r'^(M\d\d) \| (.+)$', line)
        if mm:
            enc[mm[1]] = mm[2]
    ok(len(enc) == 40, f'в enc.txt {len(enc)} строк, нужно 40')
    allv = list(enc.values())
    for k, x in enc.items():
        y = safe(x)
        ok(y == x, f'{k} не канонична:\n   enc:   {x}\n   canon: {y}')
    for v, tgt in PAIRS:
        t = enc.get(tgt, tgt)
        ok(v != t, f'пара не различается: {v}')
        cv, ct = safe(v), safe(t)
        ok(cv == ct and not cv.startswith('<'), f'пара не склеилась:\n   {v} → {cv}\n   {t} → {ct}')
        allv += [v, t]
    for x in allv:
        y = safe(x)
        ok(y.startswith('<') or safe(y) == y, f'не идемпотентно: {x} → {y} → {safe(y)}')
    reasons = []
    for x, why in REJECT:
        try:
            canon(x)
            ok(False, f'должно быть отвергнуто: {x}')
        except LangError as e:
            reasons.append(f'  {x!r}: {e}')
            ok(why in str(e), f'не та причина для {x!r}: {e}')
    for f in fails:
        print('FAIL', f)
    assert not fails, f'{len(fails)} провалов'
    print('Отказы (причины):')
    print('\n'.join(reasons[:4]))
    print(f'OK: {n[0]} asserts')

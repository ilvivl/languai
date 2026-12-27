"""Прототип концепции «Фасет»: parse / normalize / render / canon. Только stdlib.

Спецификация: notes/artifacts/proto-faset.md. Запуск самопроверки: .venv/bin/python proto/faset/lang.py
"""
import itertools
import re
import sys
import unicodedata
from collections import Counter
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR


class FasetError(ValueError):
    """Запись недопустима; текст — причина."""


def err(msg, pos=None):
    raise FasetError(msg if pos is None or pos < 0 else f"{msg} (позиция {pos})")


# ---------------------------------------------------------------- алфавит
CYR = set("джйлцшщъыэюя")            # буквы кодов
FAC = set("βζλξψδθ")                 # фасеты
OPS = set("μπφΓΘΛΩΦ")                # операторы
VARL = set("ΞΨ")                     # буквы переменных и меток
SYMS = set("();=|^*+~!?@:<>_→×≤≥")
CMPS = ("<", ">", "≤", "≥")
FORDER = "βζλξψδθ"                   # канонический порядок фасетов
LIT_RE = re.compile(r"[A-Za-z/#][A-Za-z0-9_./#\-]*")
NUM_RE = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:d(?:[0-9]+h)?|h|s)?")

# ---------------------------------------------------------------- инвентарь
D0, D1 = Decimal(0), Decimal(1)
# домен атрибута: (min, max, целый?, особый вид: None | 'dur' (секунды, суффиксы h/s) | 'circ')
DOM = {
    "эд": (D0, None, True, None), "эж": (D1, Decimal(2), True, None),
    "эй": (D0, Decimal(360), False, "circ"), "эл": (D0, D1, False, None),
    "эц": (D0, None, False, None), "эш": (D0, None, False, None),
    "эщ": (D0, D1, True, None), "эъ": (D0, None, True, None),
    "эы": (D0, Decimal(255), True, None), "ээ": (D0, D1, True, None),
    "эю": (D0, D1, False, None), "эя": (D0, None, False, None),
    "лц": (D0, None, False, None), "лш": (D0, None, True, None),
    "лщ": (D0, D1, False, None), "лъ": (D0, D1, True, None),
    "лю": (D0, D1, True, None), "лй": (D0, None, True, None),
    "лд": (D0, None, False, "dur"), "ля": (D0, None, False, "dur"),
    "лы": (D0, D1, True, None),
    "лж": (D0, None, False, "dur"), "яд": (D0, None, True, None),
    "ял": (D0, D1, False, None), "μ": (D0, D1, False, None),
}
BINARY = {"эщ", "ээ", "лъ", "лю", "лы"}
INV = {}
for _c in "джйлцшщъыэюя":
    INV[_c] = ("K",)
for _c in "ъд ъж ъй ъл ъц ъш ъщ ъъ ъы ъэ ъю ъя шд шж шй шл".split():
    INV[_c] = ("K",)
for _c in ("ыд ыж ый ыл ыц ыш ыщ ыъ ыы ыэ ыю ыя дд дж дй дл дц дш дщ дъ ды дэ дю дя "
           "жд жж жю жл жщ").split():
    INV[_c] = ("S",)
for _c in "эд эж эй эл эц эш эщ эъ эы ээ эю эя лц лш лщ лъ лю лй лд ля лы лэ".split():
    INV[_c] = ("A", 2 if _c == "эш" else 1)
for _c in "юд юж юй юл юц юш ющ юя".split():
    INV[_c] = ("R", 2)
INV["юы"] = ("R", 1)
for _c in "яш ящ".split():
    INV[_c] = ("F",)
for _c in "яд яж яй ял яц лж".split():
    INV[_c] = ("G",)

DEFAULT_HEADER = "жл A B C D E F;жщ T3 T7 T9"


# ---------------------------------------------------------------- числа и интервалы
def fmt(d):
    d = Decimal(d)
    s = str(int(d)) if d == d.to_integral_value() else format(d.normalize(), "f")
    if s.startswith("0."):
        s = s[1:]
    elif s.startswith("-0."):
        s = "-" + s[2:]
    return s


NUMU = re.compile(r"([+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))(.*)")


def numv(s, dom):
    m = NUMU.fullmatch(s)
    v, u = Decimal(m[1]), m[2]
    if u:
        if dom is None or DOM[dom][3] != "dur" or u not in ("h", "s"):
            err(f"единица {u!r} здесь недопустима: {s}")
        if u == "h":
            v *= 3600
    return v


def finish_iv(dom, lo, loc, hi, hic):
    dlo, dhi, isint, _ = DOM[dom]
    if isint:
        if lo is not None:
            lo = lo.to_integral_value(ROUND_FLOOR) + 1 if not loc else lo.to_integral_value(ROUND_CEILING)
            loc = True
        if hi is not None:
            hi = hi.to_integral_value(ROUND_CEILING) - 1 if not hic else hi.to_integral_value(ROUND_FLOOR)
            hic = True
    if dlo is not None and (lo is None or lo < dlo):
        lo, loc = dlo, True
    if dhi is not None and (hi is None or hi > dhi):
        hi, hic = dhi, True
    if lo is not None and hi is not None and (lo > hi or (lo == hi and not (loc and hic))):
        err(f"пустое множество значений для {dom} (противоречие или выход за домен)")
    return ("iv", dom, lo, loc, hi, hic)


def circ(x):
    r = x % 360
    return r + 360 if r < 0 else r


def mk_val(dom, form, a, b=None, op=None):
    if dom not in DOM:
        err(f"у {dom} нет числового значения")
    dlo, dhi, isint, kind = DOM[dom]
    if kind == "circ":
        if form == "cmp":
            err(f"для кругового {dom} допустимы только точка и a:b")
        x = circ(numv(a, dom))
        y = circ(numv(b, dom)) if form == "rng" else x
        return ("circ", dom, x, y)
    if form == "pt":
        v = numv(a, dom)
        if isint and v != v.to_integral_value():
            err(f"{dom} принимает только целые: {a}")
        return finish_iv(dom, v, True, v, True)
    if form == "rng":
        x, y = numv(a, dom), numv(b, dom)
        if x > y:
            err(f"в a:b нужно a ≤ b: {a}:{b}")
        return finish_iv(dom, x, True, y, True)
    v = numv(a, dom)
    return {"<": lambda: finish_iv(dom, None, False, v, False),
            "≤": lambda: finish_iv(dom, None, False, v, True),
            ">": lambda: finish_iv(dom, v, False, None, False),
            "≥": lambda: finish_iv(dom, v, True, None, False)}[op]()


def render_iv(iv):
    _, dom, lo, loc, hi, hic = iv
    dlo, dhi = DOM[dom][0], DOM[dom][1]
    if lo is not None and hi is not None and lo == hi:
        return fmt(lo)
    lf = lo is None or (lo == dlo and loc)
    uf = hi is None or (hi == dhi and hic)
    if lf and uf:
        if dlo is not None and dhi is not None:
            return fmt(dlo) + ":" + fmt(dhi)
        return "≥" + fmt(dlo) if dlo is not None else None
    if lf:
        return ("≤" if hic else "<") + fmt(hi)
    if uf:
        return ("≥" if loc else ">") + fmt(lo)
    if loc and hic:
        return fmt(lo) + ":" + fmt(hi)
    return None


def intersect(a, b):
    _, dom, l1, c1, h1, d1 = a
    _, _, l2, c2, h2, d2 = b
    if l1 is None or (l2 is not None and l2 > l1):
        lo, loc = l2, c2
    elif l2 is None or l1 > l2:
        lo, loc = l1, c1
    else:
        lo, loc = l1, c1 and c2
    if h1 is None or (h2 is not None and h2 < h1):
        hi, hic = h2, d2
    elif h2 is None or h1 < h2:
        hi, hic = h1, d1
    else:
        hi, hic = h1, d1 and d2
    return finish_iv(dom, lo, loc, hi, hic)


def split_iv(iv):
    """Невыразимый одним значением интервал (обе границы, одна открыта) → два ограничения."""
    if render_iv(iv) is not None:
        return [iv]
    _, dom, lo, loc, hi, hic = iv
    dlo, dhi = DOM[dom][0], DOM[dom][1]
    return [finish_iv(dom, lo, loc, dhi, dhi is not None), finish_iv(dom, dlo, dlo is not None, hi, hic)]


def complement(iv):
    _, dom, lo, loc, hi, hic = iv
    dlo, dhi = DOM[dom][0], DOM[dom][1]
    lf = lo is None or (lo == dlo and loc)
    uf = hi is None or (hi == dhi and hic)
    if lf and not uf:
        n = (hi, not hic, dhi, dhi is not None)
    elif uf and not lf:
        n = (dlo, dlo is not None, lo, not loc)
    else:
        return None
    try:
        return finish_iv(dom, *n)
    except FasetError:
        return None


def vstr(v):
    if v[0] == "iv":
        s = render_iv(v)
        if s is None:
            err("внутренняя ошибка: невыразимый интервал")
        return s
    if v[0] == "circ":
        return fmt(v[2]) if v[2] == v[3] else fmt(v[2]) + ":" + fmt(v[3])
    if v[0] == "tr":
        return vstr(v[1]) + "→" + vstr(v[2])
    err(f"внутренняя ошибка: значение {v!r}")


# ---------------------------------------------------------------- время (фасет λ)
TV_DAY = re.compile(r"([+-]?)([0-9]+)d(?:([0-9]+)h)?")
TV_OFF = re.compile(r"([+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))([hs]?)")


def tvparse(s):
    m = TV_DAY.fullmatch(s)
    if m:
        n = int(m[2]) * (-1 if m[1] == "-" else 1)
        if m[3] is None:
            return ("day", n)
        if int(m[3]) > 23:
            err(f"час суток должен быть 0–23: {s}")
        return ("dayh", n, int(m[3]))
    m = TV_OFF.fullmatch(s)
    if m:
        v = Decimal(m[1])
        if m[2] == "" and v != 0:
            err(f"время требует единицы d, h или s (кроме 0): {s}")
        return ("off", v * 3600 if m[2] == "h" else v)
    err(f"неверное время {s!r}")


def tvstr(t):
    if t[0] == "day":
        return f"{t[1]}d"
    if t[0] == "dayh":
        return f"{t[1]}d{t[2]}h"
    s = t[1]
    if s == 0:
        return "0"
    return fmt(s / 3600) + "h" if s % 3600 == 0 else fmt(s) + "s"


# ---------------------------------------------------------------- лексер
def _is_letter(ch):
    return unicodedata.category(ch).startswith("L")


def _check_quoted(body, pos):
    if not body:
        err("пустой литерал в кавычках", pos)
    scripts = set()
    for ch in body:
        if unicodedata.category(ch).startswith("C"):
            err(f"управляющий символ U+{ord(ch):04X} в литерале", pos)
        if _is_letter(ch):
            scripts.add(unicodedata.name(ch, "?").split()[0])
    if len(scripts) > 1:
        err(f"смешение письменностей в литерале \"{body}\": {', '.join(sorted(scripts))}", pos)


def lex(s):
    toks, i, n = [], 0, len(s)

    def no_ascii_after(j):
        if j < n and s[j].isascii() and s[j].isalpha():
            err(f"смешение письменностей: {s[j - 1]!r} вплотную к латинской {s[j]!r}", j)

    while i < n:
        c = s[i]
        if c == " ":
            i += 1
            continue
        if c == '"':
            j = s.find('"', i + 1)
            if j < 0:
                err("незакрытая кавычка", i)
            _check_quoted(s[i + 1:j], i)
            toks.append(("lit", s[i + 1:j], i))
            i = j + 1
            continue
        if c in CYR or c in VARL:
            cls = CYR if c in CYR else VARL
            j = i
            while j < n and s[j] in cls:
                j += 1
            no_ascii_after(j)
            toks.append(("code" if cls is CYR else "var", s[i:j], i))
            i = j
            continue
        if c in FAC or c in OPS:
            no_ascii_after(i + 1)
            toks.append(("fac" if c in FAC else "op", c, i))
            i += 1
            continue
        if c == "-" and s[i + 1:i + 2] == ">":
            toks.append(("sym", "→", i))
            i += 2
            continue
        if c in "<>" and s[i + 1:i + 2] == "=":
            toks.append(("sym", "≤" if c == "<" else "≥", i))
            i += 2
            continue
        m = NUM_RE.match(s, i) if (c.isascii() and (c.isdigit() or c in "+-.")) else None
        if m:
            j = m.end()
            if j < n and s[j].isascii() and (s[j].isalnum() or s[j] == "."):
                err(f"неверное число или неизвестная единица: {s[i:j + 1]!r}", i)
            toks.append(("num", s[i:j], i))
            i = j
            continue
        if c == "^":
            nx = s[i + 1:i + 2]
            if nx in ("*", "!"):
                toks.append(("sym", "^" + nx, i))
                i += 2
            else:
                toks.append(("sym", "^", i))
                i += 1
            continue
        if c == "_" and i + 1 < n and s[i + 1].isascii() and s[i + 1].isalnum():
            err("литерал не может начинаться с _", i)
        if c in SYMS:
            toks.append(("sym", c, i))
            i += 1
            continue
        if c.isascii() and (c.isalpha() or c in "/#"):
            m = LIT_RE.match(s, i)
            j = m.end()
            if j < n and not s[j].isascii() and _is_letter(s[j]):
                err(f"смешение письменностей: латиница вплотную к {s[j]!r} (U+{ord(s[j]):04X})", j)
            toks.append(("lit", s[i:j], i))
            i = j
            continue
        err(f"недопустимый символ {c!r} U+{ord(c):04X} {unicodedata.name(c, '?')}", i)
    return toks


# ---------------------------------------------------------------- парсер (LL(1))
def code_cls(code, pos=-1):
    if code not in INV:
        err(f"неизвестный код {code!r}", pos)
    return INV[code][0]


def count_int(tok):
    if not re.fullmatch(r"[0-9]+", tok[1]):
        err(f"счётчик должен быть целым без знака и единицы: {tok[1]}", tok[2])
    return int(tok[1])


class Parser:
    def __init__(self, toks):
        self.t, self.i, self.rule_depth = toks, 0, 0

    def peek(self, k=0):
        j = self.i + k
        return self.t[j] if j < len(self.t) else ("eof", None, -1)

    def next(self):
        tok = self.peek()
        self.i += 1
        return tok

    def is_(self, kind, val=None, k=0):
        t = self.peek(k)
        return t[0] == kind and (val is None or t[1] == val)

    def sym(self, v, k=0):
        return self.is_("sym", v, k)

    def cls_at(self, k=0):
        t = self.peek(k)
        return code_cls(t[1], t[2]) if t[0] == "code" else None

    def fail(self, msg):
        t = self.peek()
        err(f"{msg}; найдено {t[1]!r}" if t[0] != "eof" else f"{msg}; запись кончилась", t[2])

    def expect(self, v):
        if not self.sym(v):
            self.fail(f"ожидалось {v!r}")
        self.next()

    # сообщение и конъюнкты
    def message(self):
        cjs = [self.conjunct()]
        while self.sym(";"):
            self.next()
            cjs.append(self.conjunct())
        if self.peek()[0] != "eof":
            self.fail("лишний знак")
        return cjs

    def conjunct(self):
        if self.sym("+") and self.sym("!", 1):
            self.i += 2
            return ("cj", "+!", None)
        if self.sym("!") and self.sym("!", 1):
            self.i += 2
            return ("cj", "!!", self.facets())
        if self.sym("~") and self.sym("!", 1):
            if not self.sym("!", 2):
                self.fail("после ~! ожидалось ещё !")
            self.i += 3
            return ("cj", "~!!", self.clause())
        if self.sym("?") and self.sym("!", 1):
            self.i += 2
            alts = [self.clause()]
            while self.sym("|"):
                self.next()
                alts.append(self.clause())
            if len(alts) < 2:
                self.fail("?! требует не меньше двух альтернатив через |")
            return ("cj", "?!", tuple(alts))
        if self.sym("!") or self.sym("?"):
            act = self.next()[1]
            return ("cj", act, self.clause())
        return ("cj", "", self.clause())

    # клаузы
    def clause(self):
        if self.sym("~"):
            self.next()
            return ("neg", self.clause())
        return self.core()

    def core(self):
        t = self.peek()
        if self.sym("("):
            self.next()
            c = self.clause()
            self.expect(")")
            return c
        if t[0] == "var":
            self.next()
            if self.sym("="):
                self.next()
                return ("cdef", t[1], self.clause())
            return ("cref", t[1])
        if t[0] == "num" and self.is_("code", k=1) and self.cls_at(1) == "K":
            self.next()
            return self.event(count_int(t))
        if t[0] == "code":
            c = self.cls_at()
            if c == "K":
                return self.event(None)
            if c == "A":
                return self.attr_clause()
            if c == "R":
                code = self.next()[1]
                return ("rel", code, tuple(self.term() for _ in range(INV[code][1])))
            if c == "G":
                return self.agg()
            self.fail("сорт или функция не может стоять в начале клаузы")
        if t[0] == "op":
            return self.operator()
        if self.sym("@"):
            self.next()
            trig = self.term()
            if not ((trig[0] == "desc" and trig[1] == "" and trig[2][0] == "kind") or trig[0] == "clt"):
                err("после @ ожидался вид события или (клауза-событие)", t[2])
            self.rule_depth += 1
            body = self.clause()
            self.rule_depth -= 1
            return ("rule", trig, body)
        if self.sym("^"):
            return ("isterm", self.term())
        self.fail("ожидалась клауза")

    def event(self, n):
        code = self.next()[1]
        return ("ev", n, code, self.restr_opt(), self.facets())

    def attr_clause(self):
        code = self.next()[1]
        terms = tuple(self.term() for _ in range(INV[code][1]))
        v = self.value(code)
        return ("attr", code, terms, v, self.facets() if v[0] == "tr" else ())

    def agg(self):
        code = self.next()[1]
        if code == "яж":
            self.fail("яж — терм (последнее событие), а не клауза")
        if code in ("яд", "лж"):
            s = self.set_term()
            return ("agg", code, (s,), self.value(code))
        if code == "яй":
            a = self.attr_code()
            s = self.set_term()
            return ("agg", code, (a, s, self.term()), None)
        if code == "ял":
            s = self.set_term()
            if not self.sym("("):
                self.fail("ял: после множества ожидался (фильтр)")
            return ("agg", code, (s, ("restrs", self.restr_opt())), self.value(code))
        a = self.attr_code()  # яц
        s = self.set_term()
        return ("agg", code, (a, s), self.value(a[1]))

    def attr_code(self):
        if self.cls_at() != "A":
            self.fail("ожидался код атрибута")
        return ("code", self.next()[1])

    def set_term(self):
        pos = self.peek()[2]
        t = self.term()
        if not ((t[0] == "desc" and t[1] in ("", "^*")) or t[0] == "clt"):
            err("ожидалось множество: описание без квантора, ^*описание или (клауза)", pos)
        return t

    def operator(self):
        o = self.next()[1]
        if o == "μ":
            v = self.value1("μ")
            if v[0] == "mul":
                self.fail("μ: ожидалась вероятность")
            return ("mu", v, self.term(), self.clause())
        if o in "Γπ":
            self.expect("(")
            a = self.clause()
            self.expect(")")
            return ("gamma" if o == "Γ" else "pi", a, self.clause())
        if o == "Θ":
            return ("Th", self.term(), self.term(), self.clause())
        if o == "Λ":
            return ("La", self.clause())
        if o == "Ω":
            return ("Om", self.term(), self.clause())
        if o == "Φ":
            return ("Ph", self.term(), self.term())
        return ("plan", self.clause())  # φ

    # ограничения и фасеты
    def restr_opt(self):
        if not self.sym("("):
            return ()
        self.next()
        rs = [self.restr()]
        while self.sym(";"):
            self.next()
            rs.append(self.restr())
        self.expect(")")
        return tuple(rs)

    def restr(self):
        t = self.peek()
        if t[0] == "fac":
            if t[1] not in "βζλξψ":
                self.fail("в ограничении допустимы только фасеты β ζ λ ξ ψ")
            self.next()
            return ("fac", t[1], self.facet_arg(t[1]))
        c = self.cls_at()
        if c == "A":
            code = self.next()[1]
            terms = tuple(self.term() for _ in range(INV[code][1] - 1))
            return ("attr", code, terms, self.value(code))
        if c == "R":
            code = self.next()[1]
            return ("rel", code, tuple(self.term() for _ in range(INV[code][1] - 1)))
        self.fail("ожидалось ограничение (атрибут, отношение или фасет)")

    def facets(self):
        fs = []
        while self.is_("fac"):
            f = self.next()[1]
            if any(x[0] == f for x in fs):
                self.fail(f"фасет {f} повторён")
            fs.append((f, self.facet_arg(f)))
            if f == "θ":
                break
        return tuple(fs)

    def facet_arg(self, f):
        if f == "λ":
            return self.time_value()
        if f == "δ":
            self.expect("(")
            c = self.clause()
            self.expect(")")
            return c
        if f == "θ":
            return self.clause()
        return self.term()

    def time_value(self):
        cmp = None
        if self.peek()[0] == "sym" and self.peek()[1] in CMPS:
            cmp = self.next()[1]
        if self.is_("num"):
            a = tvparse(self.next()[1])
            if self.sym(":"):
                if cmp:
                    self.fail("сравнение с интервалом времени недопустимо")
                self.next()
                if not self.is_("num"):
                    self.fail("ожидалось время")
                b = tvparse(self.next()[1])
                if a[0] == b[0] == "off" and a[1] > b[1]:
                    err("интервал времени a:b требует a ≤ b")
                return ("time", None, ("rng", a, b))
            return ("time", cmp, ("tv", a))
        return ("time", cmp, ("term", self.term()))

    # значения
    def value(self, dom):
        if dom not in DOM:
            self.fail(f"{dom} не имеет числового значения (используйте как функцию)")
        v = self.value1(dom)
        if self.sym("→"):
            self.next()
            w = self.value1(dom)
            if v[0] not in ("iv", "circ") or w[0] not in ("iv", "circ"):
                self.fail("переход a→b требует числовых значений")
            v = ("tr", v, w)
        return v

    def value1(self, dom):
        t = self.peek()
        if self.sym("_"):
            self.next()
            return ("hole",)
        if t[0] == "sym" and t[1] in CMPS:
            self.next()
            if not self.is_("num"):
                self.fail("после знака сравнения ожидалось число")
            return mk_val(dom, "cmp", self.next()[1], op=t[1])
        if t[0] == "num":
            self.next()
            if self.sym("×"):
                self.next()
                self.expect("(")
                x = self.term()
                self.expect(")")
                return ("mul", numv(t[1], None), x)
            if self.sym(":"):
                self.next()
                if not self.is_("num"):
                    self.fail("ожидалось число после :")
                return mk_val(dom, "rng", t[1], self.next()[1])
            return mk_val(dom, "pt", t[1])
        self.fail("ожидалось значение")

    # термы
    def term(self):
        t = self.peek()
        if t[0] == "lit":
            self.next()
            return ("lit", t[1], None)
        if t[0] == "code":
            c = self.cls_at()
            if c == "S":
                if self.is_("lit", k=1):
                    self.next()
                    return ("lit", self.next()[1], t[1])
                return self.desc("")
            if c == "K":
                return self.desc("")
            if c == "A":
                code = self.next()[1]
                return ("func", code, tuple(self.term() for _ in range(INV[code][1])))
            if c == "F":
                code = self.next()[1]
                return ("func", code, (self.term(),))
            if t[1] == "яж":
                self.next()
                return ("lastev", self.set_term())
            self.fail("этот код не может быть термом")
        if t[0] == "num":
            if self.is_("code", k=1) and self.cls_at(1) == "S":
                n = count_int(t)
                if n < 1:
                    err("nСОРТ требует n ≥ 1", t[2])
                self.next()
                return ("nsort", n, self.next()[1])
            self.fail("число в позиции терма допустимо только как nСОРТ")
        if t[0] == "var":
            self.next()
            if self.sym("="):
                self.next()
                return ("tdef", t[1], self.term())
            return ("var", t[1])
        for q in ("^", "^*", "*", "+"):
            if self.sym(q):
                self.next()
                return self.desc(q)
        if self.sym("^!"):
            self.next()
            return ("last",)
        if self.sym("("):
            self.next()
            c = self.clause()
            self.expect(")")
            return ("clt", c)
        if self.sym("@"):
            if not self.rule_depth:
                self.fail("@ как терм допустим только внутри правила @D К")
            self.next()
            return ("at",)
        if self.sym("_"):
            self.next()
            return ("hole",)
        self.fail("ожидался терм")

    def desc(self, q):
        c = self.cls_at()
        if c == "S":
            sorts = [self.next()[1]]
            while self.sym("|") and self.is_("code", k=1) and self.cls_at(1) == "S":
                self.next()
                sorts.append(self.next()[1])
            base = ("sorts", tuple(sorted(set(sorts))))
        elif c == "K":
            base = ("kind", self.next()[1])
        else:
            self.fail("ожидался сорт или вид")
        return ("desc", q, base, self.restr_opt())


# ---------------------------------------------------------------- обход дерева (снизу вверх)
def _id(x):
    return x


def mapc(c, fc, ft):
    tag = c[0]
    if tag == "neg":
        c = ("neg", mapc(c[1], fc, ft))
    elif tag == "ev":
        c = ("ev", c[1], c[2], mapr(c[3], fc, ft), mapf(c[4], fc, ft))
    elif tag == "attr":
        c = ("attr", c[1], tuple(mapt(t, fc, ft) for t in c[2]), mapv(c[3], fc, ft), mapf(c[4], fc, ft))
    elif tag == "rel":
        c = ("rel", c[1], tuple(mapt(t, fc, ft) for t in c[2]))
    elif tag == "agg":
        args = []
        for a in c[2]:
            if a[0] == "code":
                args.append(a)
            elif a[0] == "restrs":
                args.append(("restrs", mapr(a[1], fc, ft)))
            else:
                args.append(mapt(a, fc, ft))
        c = ("agg", c[1], tuple(args), None if c[3] is None else mapv(c[3], fc, ft))
    elif tag == "mu":
        c = ("mu", mapv(c[1], fc, ft), mapt(c[2], fc, ft), mapc(c[3], fc, ft))
    elif tag in ("gamma", "pi"):
        c = (tag, mapc(c[1], fc, ft), mapc(c[2], fc, ft))
    elif tag == "Th":
        c = (tag, mapt(c[1], fc, ft), mapt(c[2], fc, ft), mapc(c[3], fc, ft))
    elif tag in ("La", "plan"):
        c = (tag, mapc(c[1], fc, ft))
    elif tag == "Om":
        c = (tag, mapt(c[1], fc, ft), mapc(c[2], fc, ft))
    elif tag == "Ph":
        c = (tag, mapt(c[1], fc, ft), mapt(c[2], fc, ft))
    elif tag == "rule":
        c = (tag, mapt(c[1], fc, ft), mapc(c[2], fc, ft))
    elif tag == "isterm":
        c = (tag, mapt(c[1], fc, ft))
    elif tag == "cdef":
        c = (tag, c[1], mapc(c[2], fc, ft))
    return fc(c)


def mapt(t, fc, ft):
    tag = t[0]
    if tag == "desc":
        t = ("desc", t[1], t[2], mapr(t[3], fc, ft))
    elif tag == "func":
        t = ("func", t[1], tuple(mapt(x, fc, ft) for x in t[2]))
    elif tag == "lastev":
        t = ("lastev", mapt(t[1], fc, ft))
    elif tag == "clt":
        t = ("clt", mapc(t[1], fc, ft))
    elif tag == "tdef":
        t = ("tdef", t[1], mapt(t[2], fc, ft))
    return ft(t)


def mapv(v, fc, ft):
    return ("mul", v[1], mapt(v[2], fc, ft)) if v[0] == "mul" else v


def mapfa(f, a, fc, ft):
    if f == "λ":
        return ("time", a[1], ("term", mapt(a[2][1], fc, ft))) if a[2][0] == "term" else a
    if f in "δθ":
        return mapc(a, fc, ft)
    return mapt(a, fc, ft)


def mapf(fs, fc, ft):
    return tuple((f, mapfa(f, a, fc, ft)) for f, a in fs)


def mapr(rs, fc, ft):
    out = []
    for r in rs:
        if r[0] == "attr":
            out.append(("attr", r[1], tuple(mapt(t, fc, ft) for t in r[2]), r[3]))
        elif r[0] == "rel":
            out.append(("rel", r[1], tuple(mapt(t, fc, ft) for t in r[2])))
        else:
            out.append(("fac", r[1], mapfa(r[1], r[2], fc, ft)))
    return tuple(out)


def mapcj(cj, fc, ft):
    _, act, body = cj
    if act == "+!":
        return cj
    if act == "!!":
        return ("cj", act, mapf(body, fc, ft))
    if act == "?!":
        return ("cj", act, tuple(mapc(a, fc, ft) for a in body))
    return ("cj", act, mapc(body, fc, ft))


# ---------------------------------------------------------------- разрешение меток и сортов (N2)
def parse_header(h):
    out = {"S": "жл", "R": "жл"}
    for part in (h or "").split(";"):
        items = part.split()
        if not items:
            continue
        if len(items) < 2 or INV.get(items[0], ("",))[0] != "S":
            err(f"заголовок: ожидалось «СОРТ литерал…», найдено {part!r}")
        for name in items[1:]:
            if not LIT_RE.fullmatch(name) or out.get(name, items[0]) != items[0]:
                err(f"заголовок: неверный или повторно объявленный литерал {name!r}")
            out[name] = items[0]
    return out


def resolve(cjs, hs):
    cdefs, tdefs, lsorts = {}, {}, dict(hs)
    crefs, trefs = set(), set()

    def fc(c):
        if c[0] == "cdef":
            if c[1] in cdefs:
                err(f"метка {c[1]} определена дважды")
            cdefs[c[1]] = c[2]
            return ("cref", c[1])
        if c[0] == "cref":
            crefs.add(c[1])
        return c

    def ft(t):
        if t[0] == "tdef":
            if t[1] in tdefs:
                err(f"переменная {t[1]} определена дважды")
            tdefs[t[1]] = t[2]
            trefs.add(t[1])
            return ("var", t[1])
        if t[0] == "var":
            trefs.add(t[1])
        if t[0] == "lit" and t[2] is not None:
            old = lsorts.get(t[1])
            if old is not None and old != t[2]:
                err(f"литерал {t[1]} объявлен с разными сортами: {old} и {t[2]}")
            lsorts[t[1]] = t[2]
            return ("lit", t[1], None)
        return t

    cjs = [mapcj(cj, fc, ft) for cj in cjs]
    names = set(cdefs) | crefs
    if names & trefs:
        err(f"метка клаузы стоит в позиции терма: {', '.join(sorted(names & trefs))}")
    if crefs - set(cdefs):
        err(f"метка без определения: {', '.join(sorted(crefs - set(cdefs)))}")

    def expand(c, depth):
        if depth > 16:
            err("циклическое определение метки")
        return mapc(c, lambda x: expand(cdefs[x[1]], depth + 1) if x[0] == "cref" else x, _id)

    fx = lambda x: expand(cdefs[x[1]], 1) if x[0] == "cref" else x
    cjs = [mapcj(cj, fx, _id) for cj in cjs]
    tdefs = {k: mapt(v, fx, _id) for k, v in tdefs.items()}

    def ftc(t):
        if t[0] == "lit" and t[1] not in lsorts:
            err(f"литерал {t[1]} без сорта: при первом вхождении пишите «СОРТ {t[1]}» или объявите в заголовке")
        return t

    def lit_sort(t):
        return lsorts[t[1]] if t[0] == "lit" else None

    def fcc(c):
        if c[0] == "ev":
            for f, a in c[4]:
                if f == "ψ" and a[0] == "lit" and lit_sort(a) != "жл":
                    err(f"исполнитель ψ должен иметь сорт жл (агент): {a[1]}")
        if c[0] == "rel" and c[1] == "юд":
            if lit_sort(c[2][0]) not in (None, "жщ") or lit_sort(c[2][1]) not in (None, "жл"):
                err("юд: первый аргумент — задача (жщ), второй — агент (жл)")
        if c[0] == "rel" and c[1] == "юж" and lit_sort(c[2][0]) == "жщ":
            err("юж не применяется к задаче: для задачи — юд (исполнитель)")
        return c

    cjs = [mapcj(cj, fcc, ftc) for cj in cjs]
    for v in tdefs.values():
        mapt(v, fcc, ftc)
    return {"cjs": cjs, "tdefs": tdefs, "lsorts": lsorts, "header": set(hs), "labels": frozenset()}


def parse(s, header=DEFAULT_HEADER):
    """Строка → разобранное сообщение (метки раскрыты, сорта литералов проверены). Ошибка → FasetError."""
    hs = parse_header(header)
    return resolve(Parser(lex(s)).message(), hs)


# ---------------------------------------------------------------- печать (N6)
def varnames():
    n = 1
    while True:
        for t in itertools.product("ΞΨ", repeat=n):
            yield "".join(t)
        n += 1


def need_space(pk, ck):
    if ck in ("val", "cmp"):
        return pk == "lit"
    if pk in ("pre", "open", "eq", "semi", "bar", "cmp"):
        return False
    if ck in ("close", "semi", "bar", "eq", "open"):
        return False
    return True


def qlit(name):
    return name if LIT_RE.fullmatch(name) else '"' + name + '"'


class Printer:
    """mode: 'key' — переменные как _, без сортов (ключ сортировки); 'raw' — имена как есть;
    'final' — каноническая печать: имена по первому вхождению, сорт у первого вхождения литерала, метки."""

    def __init__(self, mode, m=None):
        m = m or {}
        self.mode = mode
        self.header, self.lsorts, self.tdefs = m.get("header", set()), m.get("lsorts", {}), m.get("tdefs", {})
        self.labels = m.get("labels", frozenset()) if mode == "final" else frozenset()
        self.vmap, self.seen, self.ldone, self.out = {}, set(), {}, []
        self.gen = varnames()

    def put(self, s, k):
        self.out.append((s, k))

    def text(self):
        s, prev = [], None
        for t, k in self.out:
            if prev is not None and need_space(prev, k):
                s.append(" ")
            s.append(t)
            prev = k
        return "".join(s)

    def msg(self, cjs):
        for i, cj in enumerate(cjs):
            if i:
                self.put(";", "semi")
            self.cj(cj)

    def cj(self, cj):
        _, act, body = cj
        if act:
            self.put(act, "pre")
        if act == "+!":
            return
        if act == "!!":
            self.facets(body)
        elif act == "?!":
            for i, a in enumerate(body):
                if i:
                    self.put("|", "bar")
                self.slot(a)
        else:
            self.slot(body)

    def slot(self, c):
        if self.labels:
            k = rawc(c)
            if k in self.labels:
                if k in self.ldone:
                    self.put(self.ldone[k], "word")
                    return
                self.ldone[k] = nm = next(self.gen)
                self.put(nm, "word")
                self.put("=", "eq")
        self.clause(c)

    def clause(self, c):
        tag = c[0]
        if tag == "neg":
            self.put("~", "pre")
            self.clause(c[1])
        elif tag == "ev":
            self.put(("" if c[1] is None else str(c[1])) + c[2], "word")
            self.restr(c[3])
            self.facets(c[4])
        elif tag == "attr":
            self.put(c[1], "word")
            for t in c[2]:
                self.term(t)
            self.value(c[3])
            self.facets(c[4])
        elif tag == "rel":
            self.put(c[1], "word")
            for t in c[2]:
                self.term(t)
        elif tag == "agg":
            self.put(c[1], "word")
            for a in c[2]:
                if a[0] == "code":
                    self.put(a[1], "word")
                elif a[0] == "restrs":
                    self.restr(a[1])
                else:
                    self.term(a)
            if c[3] is not None:
                self.value(c[3])
        elif tag == "mu":
            self.put("μ", "word")
            self.value(c[1])
            self.term(c[2])
            self.slot(c[3])
        elif tag in ("gamma", "pi"):
            self.put("Γ" if tag == "gamma" else "π", "word")
            self.put("(", "open")
            self.slot(c[1])
            self.put(")", "close")
            self.slot(c[2])
        elif tag == "Th":
            self.put("Θ", "word")
            self.term(c[1])
            self.term(c[2])
            self.slot(c[3])
        elif tag in ("La", "plan"):
            self.put("Λ" if tag == "La" else "φ", "word")
            self.slot(c[1])
        elif tag == "Om":
            self.put("Ω", "word")
            self.term(c[1])
            self.slot(c[2])
        elif tag == "Ph":
            self.put("Φ", "word")
            self.term(c[1])
            self.term(c[2])
        elif tag == "rule":
            self.put("@", "pre")
            self.term(c[1])
            self.slot(c[2])
        elif tag == "isterm":
            self.term(c[1])
        else:
            err(f"внутренняя ошибка: клауза {tag}")

    def restr(self, rs):
        if not rs:
            return
        self.put("(", "open")
        for i, r in enumerate(rs):
            if i:
                self.put(";", "semi")
            self.ritem(r)
        self.put(")", "close")

    def ritem(self, r):
        if r[0] == "fac":
            self.facet(r[1], r[2])
            return
        self.put(r[1], "word")
        for t in r[2]:
            self.term(t)
        if r[0] == "attr":
            self.value(r[3])

    def facets(self, fs):
        for f, a in fs:
            self.facet(f, a)

    def facet(self, f, a):
        self.put(f, "word")
        if f == "λ":
            self.time(a)
        elif f == "δ":
            self.put("(", "open")
            self.clause(a)
            self.put(")", "close")
        elif f == "θ":
            self.clause(a)
        else:
            self.term(a)

    def time(self, a):
        _, cmp, p = a
        if p[0] == "term":
            if cmp:
                self.put(cmp, "cmp")
            self.term(p[1])
        elif p[0] == "tv":
            self.put((cmp or "") + tvstr(p[1]), "val")
        else:
            self.put(tvstr(p[1]) + ":" + tvstr(p[2]), "val")

    def value(self, v):
        if v[0] == "hole":
            self.put("_", "word")
        elif v[0] == "mul":
            self.put(fmt(v[1]) + "×", "val")
            self.put("(", "open")
            self.term(v[2])
            self.put(")", "close")
        else:
            self.put(vstr(v), "val")

    def var(self, name):
        if self.mode == "key":
            self.put("_", "word")
        elif self.mode == "raw":
            self.put(name, "word")
        elif name in self.vmap:
            self.put(self.vmap[name], "word")
        else:
            self.vmap[name] = nm = next(self.gen)
            self.put(nm, "word")
            if name in self.tdefs:
                self.put("=", "eq")
                self.term(self.tdefs[name])

    def term(self, t):
        tag = t[0]
        if tag == "lit":
            name = t[1]
            if self.mode == "final" and name not in self.header and name not in self.seen:
                self.put(self.lsorts[name], "word")
            self.seen.add(name)
            self.put(qlit(name), "lit")
        elif tag == "desc":
            if t[1]:
                self.put(t[1], "pre")
            if t[2][0] == "kind":
                self.put(t[2][1], "word")
            else:
                for i, s in enumerate(t[2][1]):
                    if i:
                        self.put("|", "bar")
                    self.put(s, "word")
            self.restr(t[3])
        elif tag == "nsort":
            self.put(f"{t[1]}{t[2]}", "val")
        elif tag == "var":
            self.var(t[1])
        elif tag == "func":
            self.put(t[1], "word")
            for x in t[2]:
                self.term(x)
        elif tag == "lastev":
            self.put("яж", "word")
            self.term(t[1])
        elif tag == "clt":
            self.put("(", "open")
            self.clause(t[1])
            self.put(")", "close")
        elif tag in ("last", "at", "hole"):
            self.put({"last": "^!", "at": "@", "hole": "_"}[tag], "word")
        else:
            err(f"внутренняя ошибка: терм {tag}")


def _pr(mode, fn, x):
    p = Printer(mode)
    getattr(p, fn)(x)
    return p.text()


def rawc(c):
    return _pr("raw", "clause", c)


def keyc(c):
    return _pr("key", "clause", c)


def ckey(cj):
    return _pr("key", "cj", cj)


def craw(cj):
    return _pr("raw", "cj", cj)


def render(m):
    """Сообщение → строка (каноническая, если m — выход normalize)."""
    p = Printer("final", m)
    p.msg(m["cjs"])
    return p.text()


# ---------------------------------------------------------------- нормализатор (N3–N5)
def rkey(r, mode):
    return _pr(mode, "ritem", r)


def canon_restr(rs):
    """N3e + N5: слить ограничения одного атрибута, убрать повторы, упорядочить по ключу."""
    if not rs:
        return ()
    merged, items = {}, []
    for r in rs:
        if r[0] == "attr" and r[3][0] == "iv":
            k = (r[1], r[2])
            merged[k] = intersect(merged[k], r[3]) if k in merged else r[3]
        else:
            items.append(r)
    for (code, terms), iv in merged.items():
        items.extend(("attr", code, terms, part) for part in split_iv(iv))
    uniq = {}
    for r in items:
        uniq.setdefault(rkey(r, "raw"), r)
    return tuple(sorted(uniq.values(), key=lambda r: (rkey(r, "key"), rkey(r, "raw"))))


def sort_fs(fs):
    return tuple(sorted(fs, key=lambda x: FORDER.index(x[0])))


def norm_step(c):
    tag = c[0]
    if tag == "neg":
        x = c[1]
        if x[0] == "neg":                                   # N3d: ~~К → К
            return x[1]
        if x[0] == "attr" and not x[4] and x[3][0] == "iv":  # N3d: ~ над интервалом → дополнение
            comp = complement(x[3])
            if comp is not None:
                return ("attr", x[1], x[2], comp, ())
        return c
    if tag == "ev":
        c = ("ev", c[1], c[2], canon_restr(c[3]), sort_fs(c[4]))
        fs = dict(c[4])
        if c[2] == "д" and c[1] is None and not c[3] and "δ" in fs and "θ" in fs:   # N3i: переход
            a, b = fs["δ"], fs["θ"]
            if (a[0] == b[0] == "attr" and a[1] == b[1] and a[2] == b[2] and not a[4] and not b[4]
                    and a[3][0] in ("iv", "circ") and b[3][0] in ("iv", "circ")):
                rest = tuple(x for x in c[4] if x[0] not in "δθ")
                return ("attr", a[1], a[2], ("tr", a[3], b[3]), rest)
        return c
    if tag == "attr":
        c = ("attr", c[1], c[2], c[3], sort_fs(c[4]))
        v = c[3]
        if c[1] == "лй" and v[0] == "tr" and not c[4]:      # N4: свёртка в производный вид ъй
            a, b = v[1], v[2]
            if a[0] == b[0] == "iv" and a[2] == 1 and a[4] is None and b[2] == 0 and b[4] == 0:
                return ("ev", None, "ъй", (), (("β", c[2][0]),))
        if c[1] == "ээ" and not c[4] and v[0] == "iv" and c[2][0][0] == "lastev":  # N4: свёртка в лы
            s = c[2][0][1]
            if s[0] == "clt":
                e = s[1]
                if e[0] == "ev" and e[2] == "щ" and e[1] is None and not e[3] and len(e[4]) == 1 and e[4][0][0] == "β":
                    return ("attr", "лы", (e[4][0][1],), ("iv", "лы") + v[2:], ())
        return c
    if tag == "agg" and c[1] == "ял":
        return ("agg", c[1], (c[2][0], ("restrs", canon_restr(c[2][1][1]))), c[3])
    return c


def fc_norm(c):
    while True:
        c2 = norm_step(c)
        if c2 == c:
            return c
        c = c2


def ft_norm(t):
    return ("desc", t[1], t[2], canon_restr(t[3])) if t[0] == "desc" else t


T0LT = ("λ", ("time", "<", ("tv", ("off", D0))))
T0GT = ("λ", ("time", ">", ("tv", ("off", D0))))
PSI_R = ("ψ", ("lit", "R", None))


def on_top_event(b, f, into_rule):
    if b[0] == "ev":
        return f(b)
    if b[0] == "neg":
        return ("neg", on_top_event(b[1], f, into_rule))
    if b[0] == "rule" and into_rule:
        return ("rule", b[1], on_top_event(b[2], f, into_rule))
    return b


def defaults(cj):
    """N3b, N3c: убрать умолчания и переписать «!д θ X» в «!X»."""
    act, b = cj[1], cj[2]
    if act in ("", "?"):
        b = on_top_event(b, lambda e: e[:4] + (tuple(x for x in e[4] if x != T0LT),), False)
    elif act == "!":
        b = on_top_event(b, lambda e: e[:4] + (tuple(x for x in e[4] if x not in (T0GT, PSI_R)),), True)
        if b[0] == "ev" and b[2] == "д" and b[1] is None and not b[3] and len(b[4]) == 1 and b[4][0][0] == "θ":
            b = b[4][0][1]
    elif act == "!!":
        b = sort_fs(b)
    elif act == "?!":
        uniq = {}
        for a in b:
            uniq.setdefault(rawc(a), a)
        b = tuple(sorted(uniq.values(), key=lambda a: (keyc(a), rawc(a))))
    return ("cj", act, b)


def dedupe(cjs):
    uniq = {}
    for c in cjs:
        uniq.setdefault(craw(c), c)
    return list(uniq.values())


def merge_top(cjs):
    """N3e на уровне сообщения: утверждения об одном атрибуте одного терма сливаются."""
    out, merged = [], {}
    for c in cjs:
        b = c[2]
        if c[1] == "" and b[0] == "attr" and not b[4] and b[3][0] == "iv":
            k = (b[1], b[2])
            if k in merged:
                merged[k] = intersect(merged[k], b[3])
                continue
            merged[k] = b[3]
            out.append(("__m", k))
        else:
            out.append(c)
    res = []
    for x in out:
        if x[0] == "__m":
            res.extend(("cj", "", ("attr", x[1][0], x[1][1], part, ())) for part in split_iv(merged[x[1]]))
        else:
            res.append(x)
    return res


def count_fact(c):
    """«яд D n» с точным n → (база, фильтр по бинарному атрибуту или None, n)."""
    if c[1] != "" or c[2][0] != "agg" or c[2][1] != "яд":
        return None
    v, s = c[2][3], c[2][2][0]
    if v[0] != "iv" or v[2] is None or v[2] != v[4] or s[0] != "desc":
        return None
    q, base, rs = s[1], s[2], s[3]
    bins = [r for r in rs if r[0] == "attr" and r[1] in BINARY and not r[2] and r[3][0] == "iv" and r[3][2] == r[3][4]]
    if len(bins) > 1:
        return None
    if bins:
        rest = tuple(x for x in rs if x != bins[0])
        return ((q, base, rest), (bins[0][1], int(bins[0][3][2])), int(v[2]))
    return ((q, base, rs), None, int(v[2]))


def mk_count(bk, filt, n):
    q, base, rest = bk
    rs = rest
    if filt is not None:
        d = Decimal(filt[1])
        rs = canon_restr(rest + (("attr", filt[0], (), finish_iv(filt[0], d, True, d, True)),))
    return ("cj", "", ("agg", "яд", (("desc", q, base, rs),), finish_iv("яд", Decimal(n), True, Decimal(n), True)))


def count_closure(cjs):
    """N5b-R4 по замыканию: дописать все счёты, выводимые из «всего n» и «с a=v ровно k»."""
    facts = {}
    for c in cjs:
        f = count_fact(c)
        if f:
            if facts.get(f[:2], f[2]) != f[2]:
                err("противоречивые счёты одного множества")
            facts[f[:2]] = f[2]
    changed = True
    while changed:
        changed = False
        for (bk, filt), n in list(facts.items()):
            if filt is None:
                continue
            code, v = filt
            new = []
            if (bk, None) in facts:
                new.append(((bk, (code, 1 - v)), facts[(bk, None)] - n))
            if (bk, (code, 1 - v)) in facts:
                new.append(((bk, None), n + facts[(bk, (code, 1 - v))]))
            for key, m in new:
                if m < 0 or facts.get(key, m) != m:
                    err("противоречивые счёты одного множества")
                if key not in facts:
                    facts[key] = m
                    changed = True
    have = {count_fact(c)[:2] for c in cjs if count_fact(c)}
    return list(cjs) + [mk_count(k[0], k[1], n) for k, n in facts.items() if k not in have]


def implied(b):
    out = set()
    if b[0] == "ev":
        for f, a in b[4]:
            if f == "θ":
                out.add(rawc(a))
            if f == "λ" and a[2][0] == "term":
                t = a[2][1]
                if t[0] == "desc" and t[1] == "" and t[2][0] == "kind":
                    out.add(rawc(("ev", None, t[2][1], t[3], ())))
    elif b[0] == "gamma":
        out |= {rawc(b[1]), rawc(b[2])}
    elif b[0] == "Th":
        out.add(rawc(b[3]))
    return out


def derivable(c, rest):
    k = rawc(c[2])
    if any(x[1] == "" and k in implied(x[2]) for x in rest):
        return True
    f = count_fact(c)
    if not f:
        return False
    facts = {}
    for x in rest:
        g = count_fact(x)
        if g:
            facts[g[:2]] = g[2]
    bk, filt, n = f
    if filt is None:
        codes = {fl[0] for (b, fl) in facts if b == bk and fl}
        return any(facts.get((bk, (cd, 0)), -1) >= 0 and facts.get((bk, (cd, 1)), -1) >= 0
                   and facts[(bk, (cd, 0))] + facts[(bk, (cd, 1))] == n for cd in codes)
    code, v = filt
    return ((bk, None) in facts and (bk, (code, 1 - v)) in facts
            and facts[(bk, None)] - facts[(bk, (code, 1 - v))] == n)


def prune(cjs):
    """N5b: просмотр утверждений по убыванию ключа; выводимое из оставшихся удаляется."""
    cur = list(cjs)
    for c in sorted([c for c in cjs if c[1] == ""], key=lambda c: (ckey(c), craw(c)), reverse=True):
        rest = [x for x in cur if x is not c]
        if derivable(c, rest):
            cur = rest
    return cur


SLOT_SUBS = {"mu": (3,), "gamma": (1, 2), "pi": (1, 2), "Th": (3,), "La": (1,), "plan": (1,), "Om": (2,), "rule": (2,)}


def compute_labels(cjs):
    """Метки: клаузы в позициях-клаузах, повторённые ≥2 раз и не вложенные в другую повторённую."""
    occ = []

    def walk(c, slot):
        inner = set()
        subs = [(c[1], False)] if c[0] == "neg" else [(c[i], True) for i in SLOT_SUBS.get(c[0], ())]
        for s, sl in subs:
            inner |= walk(s, sl)
        if slot:
            k = rawc(c)
            occ.append((k, frozenset(inner)))
            inner = inner | {k}
        return inner

    for _, act, body in cjs:
        if act in ("", "!", "?", "~!!"):
            walk(body, True)
        elif act == "?!":
            for a in body:
                walk(a, True)
    cnt = Counter(k for k, _ in occ)
    rep = {k for k, n in cnt.items() if n >= 2}
    nested = set()
    for k, inner in occ:
        if k in rep:
            nested |= (inner & rep) - {k}
    return frozenset(rep - nested)


def order(m):
    """N5: конъюнкты по ключу (переменные замаскированы); ничьи — перебором, минимум строки."""
    keyed = sorted(m["cjs"], key=lambda c: (ckey(c), craw(c)))
    groups = [list(g) for _, g in itertools.groupby(keyed, key=ckey)]
    if all(len(g) == 1 for g in groups):
        return keyed
    choices = [list(itertools.permutations(g)) for g in groups]
    total = 1
    for ch in choices:
        total *= len(ch)
    if total > 5040:  # ponytail: перебор ничьих ограничен; выше — порядок по сырому ключу
        return keyed
    best = None
    for combo in itertools.product(*choices):
        cand = [c for grp in combo for c in grp]
        s = render(dict(m, cjs=cand))
        if best is None or s < best[0]:
            best = (s, cand)
    return best[1]


def normalize(m):
    """Разобранное сообщение → каноническое дерево (порядок, метки). Идемпотентно."""
    cjs = [mapcj(cj, fc_norm, ft_norm) for cj in m["cjs"]]
    tdefs = {k: mapt(v, fc_norm, ft_norm) for k, v in m["tdefs"].items()}
    cjs = dedupe([defaults(cj) for cj in cjs])
    cjs = dedupe(merge_top(cjs))
    cjs = prune(dedupe(count_closure(cjs)))
    out = dict(m, cjs=cjs, tdefs=tdefs)
    out["labels"] = compute_labels(cjs)
    out["cjs"] = order(out)
    return out


def canon(s, header=DEFAULT_HEADER):
    return render(normalize(parse(s, header)))


# ---------------------------------------------------------------- семантика правила @D К (Z3)
def rule_windows_ok(triggers, reactions, n):
    """Окно i-го срабатывания: [конец e_i; конец e_(i+1)), у последнего — до бесконечности.
    «ровно n» в К проверяется в каждом окне отдельно."""
    ts = sorted(triggers)
    for i, t in enumerate(ts):
        end = ts[i + 1] if i + 1 < len(ts) else float("inf")
        if sum(1 for r in reactions if t <= r < end) != n:
            return False
    return True


# ---------------------------------------------------------------- самопроверка
PAIRS = [  # (смысл из enc.txt, другая допустимая запись того же смысла)
    ("M12", "яд ^*ыя(лъ1)3;яд ^*ыя5"),                       # Z1/ФС.3: «3 отвечают» → та же строка
    ("M12", "яд ^*ыя5;яд ^*ыя(лъ0)2"),                       # Z1: «2 не отвечают»
    ("M12", "яд ^*ыя(лъ1)3;яд ^*ыя(лъ0)2;яд ^*ыя5"),
    ("M40", "юд T3 C;д ψ C θ юд T3 C"),                      # N5b-R2
    ("M35", "!д ψ R θ юд T9 F;!@(л ψ F β T9) ц ξ S β @ ψ R"),  # N3b, N3c
    ("M08", "~~~ж ψ C β ыд main.py λ<0"),                    # N3d, умолчание λ<0
    ("M22", "μ>.5 E юы ^*ый;μ0:.5 S юы ^*ый"),               # N3e, метки
    ("M15", "юж *ыл +ыш|ыц"),
    ("M07", "э;щ λ>э"),                                      # N5b-R1
    ("M04", "Γ(ээ Ξ0) лй Ξ=ъд>0→0"),                         # N4 ъй, место определения
    ("M11", "ээ яж(щ β *ый(юл ыж tests/))1"),                # N4 лы
    ("M06", "д δ(эж T7 1) θ эж T7 2"),                       # N3i
    ("M19", "лж шж6h;@шж ля @900s:1500"),                    # N3f единицы
    ("M14", "эя ^жд≥120;эя ^жд<=150"),                       # слияние интервалов
    ("M01", 'ю ψ A β ыд "log.txt"'),
    ("M05", "юл дд parse дж utils;юж parse ыш X"),           # N3j сорт на первом вхождении
    ("M10", 'юй ^ыщ(эш ^ыъ<=10;эц≤0;эл>=0.50;эй-15:15) ыц "Иван"'),
    ("M34", "!~ж ψ R β дш main;!яц лц(шл ψ R)<=10"),
    ("M20", "Λ ш(ээ0) β ^ыю;~~~Λ ш(эъ0) β ^ыю"),
    ("M28", "?я β ^дю λ<0"),
    ("M36", "?!ъя|ъю β ^жю;Ω S ъя;Ω S ъю β ^жю"),
    ("M32", "+!;яд ъы(ющ ^!;ψ S)2;яд дэ(юя S;лю0;ющ ^!)1"),
    ("M03", "ъ(ля<1s) ψ B ξ ыж /dst ζ ыж /src β3ыд λ-1d"),
    ("M23", "ы ψ Ψ β ^ыд;~Φ S Ψ"),
]
REFUSALS = [
    ("ю β ыд lоg.txt ψ A", "кириллическая о внутри латинского литерала"),
    ("ю β ыд log.txt ψ А", "кириллическая А вместо латинской A"),
    ("ъ β3ыд σ<1 ψ B", "σ не входит в алфавит (омоглиф o)"),
    ("Г(ээ Ξ=ъд0) ъй β Ξ", "кириллическая Г вместо Γ"),
    ('юй ^ыщ ыц "Ивaн"', "смешение письменностей в литерале"),
    ("жй β ыд x ψ A", "неизвестный код"),
    ("ыдд x", "серия из трёх букв — неизвестный код"),
    ("ю β log.txt ψ A", "литерал без сорта"),
    ("ю β ыд log.txt ψ", "нет терма после ψ"),
    ("яд ^*ыя(лъ0 2", "незакрытая скобка"),
    ("юл parse дж utils)", "лишняя скобка (и parse без сорта)"),
    ("юж T3 C", "X2: ответственный к задаче"),
    ("μ.8 S Ξ=юы ^*ый;юж Ξ ыш X", "метка клаузы в позиции терма"),
    ("эд ыд x 5h", "единица у недлительного атрибута"),
    ("эл ^ыщ 2", "значение вне домена"),
    ("ю β ыд log.txt ψA", "буквы разных письменностей вплотную"),
    ("ц β @ ξ S", "@ вне правила"),
]


def _selftest():
    import pathlib
    cnt = [0]

    def ok(cond, msg=""):
        assert cond, msg
        cnt[0] += 1

    enc = {}
    for line in pathlib.Path(__file__).with_name("enc.txt").read_text(encoding="utf-8").splitlines():
        if line.strip():
            mid, rec = line.split(" | ", 1)
            enc[mid] = rec
    ok(len(enc) == 40, f"в enc.txt {len(enc)} строк, нужно 40")
    for mid, rec in enc.items():
        got = canon(rec)
        ok(got == rec, f"{mid} не канонична:\n  enc   {rec}\n  canon {got}")
        ok(canon(got) == got, f"{mid}: canon не идемпотентен")
    for mid, var in PAIRS:
        ok(var != enc[mid], f"{mid}: вариант совпадает с enc")
        got = canon(var)
        ok(got == enc[mid], f"{mid}: пара не склеилась:\n  вариант {var}\n  canon   {got}\n  enc     {enc[mid]}")
        ok(canon(got) == got, f"{mid}: вариант не идемпотентен")
    for s, why in REFUSALS:
        try:
            canon(s)
        except FasetError:
            ok(True)
            continue
        ok(False, f"должен быть отказ ({why}): {s}")
    # Z3/ФС.4: «ровно 1 реакция» выполнимо при двух срабатываниях; без реакции на второе — нарушено
    ok(rule_windows_ok([10, 50], [12, 55], 1), "M25 должно быть выполнимо при двух пересечениях")
    ok(not rule_windows_ok([10, 50], [12], 1), "реакция только на первое пересечение должна нарушать правило")
    print(f"OK: {cnt[0]} asserts ({len(enc)} enc, {len(PAIRS)} пар, {len(REFUSALS)} отказов)")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for arg in sys.argv[1:]:
            print(canon(arg))
    else:
        _selftest()

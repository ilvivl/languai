"""ТЭТА: парсер, нормализатор и рендер прототипа. Только stdlib.

parse(s) -> AST (синтаксис и области; недопустимое — LangError с причиной); normalize(ast) -> AST; render(ast) -> str;
canon(s) = render(normalize(parse(s))). Допустимость записи определяет canon: проверки смысла (пустой интервал,
«через →») — в normalize, по канону; parse их не делает. Спецификация: notes/artifacts/proto-theta.md.
"""
import copy, itertools, math, pathlib, re
from decimal import Decimal

from .confusables import skeleton
from .dictionary import CODES, SORTS, BUILTIN_NAMES, check_ok, parse_header

DATA = pathlib.Path(__file__).parent / "data"


class LangError(ValueError):
    pass


# ---------------------------------------------------------------- лексика
OPS = set("αβγδεζηθκλμνξπτψω")
GREEK = OPS | set("σφχ")
VARS = "вджлцшщыэюя"
RELS = ["=", "<", ">", "≤", "≥", "~", "∈"]
SVC = {"!", "?", "$", "%", "&", "@", "#", "+", "++", ":", ">>", "^", "×", "→", ";", "|"}
CYR = set("АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя")
WL = {chr(c) for c in range(0x20, 0x7F)} | GREEK | CYR | set("≤≥∈×→")
NUM = r"(?:\d+(?:\.\d+)?|\.\d+)"
NUM_RE = re.compile(rf"^-?{NUM}$")
ILIT_RE = re.compile(rf"^(=|<|>|≤|≥)({NUM})$|^~({NUM}),({NUM})$")
CODE_RE = re.compile(r"^([σφχκ])(\d+)$")
LAT_RE = re.compile(r"^[A-Za-z0-9._/\-]+$")
CYR_NAME_RE = re.compile(r"^[А-ЯЁ][А-ЯЁа-яё]*$")
# двойники: skeleton по UTS #39 (confusables.py). Двойник знака ядра или числа — не имя.
CORE_SKEL = {skeleton(c) for c in OPS | set(VARS) | SVC | set(RELS) | {"_"}}
NUM_SKEL = set(skeleton("0123456789.-"))
CODE_PREFIX_SKEL = {skeleton(c) for c in "σφχκ"}


def core_double(n):
    k = skeleton(n)
    return k in CORE_SKEL or set(k) <= NUM_SKEL


def script(ch):
    if ch.isascii() and ch.isalpha():
        return "L"
    if ch in CYR:
        return "C"
    if ch in GREEK:
        return "G"
    return None


def classify(t):
    scripts = {script(c) for c in t} - {None}
    if len(scripts) > 1:
        raise LangError(f"смешение письменностей в {t!r}")
    if t in RELS:
        return ("rel", t)
    if t in SVC:
        return ("svc", t)
    if t == "_":
        return ("blank", t)
    if len(t) == 1 and t in OPS:
        return ("op", t)
    m = CODE_RE.match(t)
    if m:
        if not check_ok(m[2]):
            raise LangError(f"недействительный номер кода {t!r}: нужно ровно 3 цифры с верной контрольной")
        if t not in CODES:
            raise LangError(f"неизвестный код {t!r}")
        return ("code", t)
    if "G" in scripts:
        raise LangError(f"неизвестный знак {t!r}")
    if len(t) == 1 and t in VARS:
        return ("var", t)
    if "C" in scripts:
        if any(c.isdigit() for c in t):
            raise LangError(f"цифры, слитые с кириллицей: {t!r}")
        if CYR_NAME_RE.match(t):
            return ("name", t)
        raise LangError(f"недопустимая кириллица {t!r}: переменные только {VARS}, имена — с заглавной буквы")
    if NUM_RE.match(t):
        return ("num", t)
    if ILIT_RE.match(t):
        return ("ilit", t)
    if LAT_RE.match(t) and re.search(r"[A-Za-z/]", t):
        if len(t) == 4 and t[1:].isdigit() and skeleton(t[0]) in CODE_PREFIX_SKEL:
            raise LangError(f"{t!r} — двойник кода: буква {t[0]!r} похожа на σ φ χ κ")
        return ("name", t)
    raise LangError(f"неизвестный знак {t!r}")


class Toks(list):
    """Токены (вид, текст); pos[k] — смещение k-го токена во входной строке."""
    pos = ()


def lex(s):
    for i, ch in enumerate(s):
        if ch not in WL:
            raise LangError(f"недопустимый символ U+{ord(ch):04X} {ch!r} (позиция {i})")
    toks, i, n = Toks(), 0, len(s)
    pos = toks.pos = []
    while i < n:
        ch = s[i]
        if ch == " ":
            i += 1
            continue
        pos.append(i)
        if ch in "()":
            toks.append((ch, ch))
            i += 1
        elif ch == '"':
            j = s.find('"', i + 1)
            if j < 0:
                raise LangError("незакрытая кавычка")
            body = s[i + 1:j]
            if not body.strip() or body != body.strip():
                raise LangError(f"имя в кавычках пустое или с краевыми пробелами: {body!r}")
            if len({script(c) for c in body} - {None}) > 1:
                raise LangError(f"смешение письменностей в {body!r} (позиция {i})")
            toks.append(("name", body))
            i = j + 1
        else:
            j = i
            while j < n and s[j] not in ' ()"':
                j += 1
            try:
                toks.append(classify(s[i:j]))
            except LangError as e:
                raise LangError(f"{e} (позиция {i})") from None
            i = j
    return toks


# ---------------------------------------------------------------- AST
class Var:
    __slots__ = ("kind", "name", "binder", "restr")

    def __init__(self, kind, name=None):
        self.kind, self.name, self.binder, self.restr = kind, name, None, None


class Lst:
    __slots__ = ("items", "owner")

    def __init__(self, items, owner):
        self.items, self.owner = items, owner


class App:
    __slots__ = ("head", "args")

    def __init__(self, head, args):
        self.head, self.args = head, args


class Name:
    __slots__ = ("text",)

    def __init__(self, text):
        self.text = text


class Kind(Name):
    """φ-код как значение (вид события): рендерится без кавычек, в отличие от имени."""
    __slots__ = ()


class Num:
    __slots__ = ("val",)

    def __init__(self, val):
        self.val = Decimal(val)


class ILit:
    __slots__ = ("rel", "a", "b")

    def __init__(self, rel, a, b=None):
        self.rel, self.a, self.b = rel, Decimal(a), None if b is None else Decimal(b)


class At:
    pass


AT = At()


class Clause:
    __slots__ = ("act", "r", "body", "alts", "val")

    def __init__(self, act=None):
        self.act, self.r, self.body, self.alts, self.val = act, None, None, None, None


class Msg:
    __slots__ = ("clauses", "names", "strict")

    def __init__(self, clauses, names, strict=True):
        self.clauses, self.names, self.strict = clauses, names, strict  # strict: итог переписывания обязан разбираться


BINDERS = {"α", "→", "ω", "++", ":", ">>"}
RULES = ("α", "→")  # связывают остаток конъюнкции; в середине списка — в скобках
TERM_SVC = {"@", "#", "++", ":", ">>", "^", "×", "+"}


def is_fn(code):
    return code in CODES and CODES[code][1] is not None


def is_term_start(tok):
    k, t = tok
    return (k in ("var", "blank", "name", "num") or (k == "svc" and t in TERM_SVC)
            or (k == "op" and t in ("θ", "ω", "ζ")) or (k == "code" and is_fn(t)))


def eq(a, b):
    if a is b:
        return True
    if type(a) is not type(b) or isinstance(a, Var):
        return False
    if isinstance(a, Name):
        return a.text == b.text
    if isinstance(a, Num):
        return a.val == b.val
    if isinstance(a, ILit):
        return (a.rel, a.a, a.b) == (b.rel, b.a, b.b)
    if isinstance(a, App):
        return a.head == b.head and len(a.args) == len(b.args) and all(map(eq, a.args, b.args))
    if isinstance(a, Lst):
        return len(a.items) == len(b.items) and all(map(eq, a.items, b.items))
    return False


# ---------------------------------------------------------------- парсер
_HEADER = None


def default_header():
    global _HEADER
    if _HEADER is None:
        _HEADER = load_header((DATA / "header.txt").read_text())
    return _HEADER


def load_header(text):
    """Заголовок сессии: строки 'σNNN имя имя …'. Одно имя под двумя сортами — LangError."""
    try:
        names = parse_header(text)
    except ValueError as e:
        raise LangError(str(e)) from None
    seen = {}
    for n in names:
        if n == "t0":
            raise LangError("заголовок: имя 't0' зарезервировано (момент отправки)")
        for c in n:
            if c not in WL:
                raise LangError(f"заголовок: недопустимый символ в {n!r}")
        k = skeleton(n)
        if core_double(n):
            raise LangError(f"заголовок: имя {n!r} — двойник знака ядра или числа")
        if k in seen:
            raise LangError(f"заголовок: имена {seen[k]!r} и {n!r} — двойники")
        seen[k] = n
    return names


class Parser:
    def __init__(self, toks, names):
        self.toks, self.i, self.names = toks, 0, names
        self.vars, self.used = {}, []  # used: (узел-литерал, вид места)

    def peek(self, o=0):
        j = self.i + o
        return self.toks[j] if j < len(self.toks) else ("eof", "")

    def next(self):
        t = self.peek()
        if t[0] == "eof":
            raise LangError("неожиданный конец записи")
        self.i += 1
        return t

    def message(self):
        cl = [self.clause()]
        while self.peek() == ("svc", ";"):
            self.i += 1
            cl.append(self.clause())
        if self.peek()[0] != "eof":
            raise LangError(f"лишний знак {self.peek()[1]!r}")
        return cl

    def clause(self):
        k, t = self.peek()
        c = Clause()
        if k == "svc" and t in ("!", "$", "%", "&", "?"):
            self.i += 1
            c.act = t
            if t in ("$", "%", "&"):
                c.r = self.term("r")
            if t == "?":
                if is_term_start(self.peek()):
                    c.val = self.term("?")
                    return c
                first = self.items("?", {";", "|"})
                if self.peek() == ("svc", "|"):
                    c.alts = [first]
                    while self.peek() == ("svc", "|"):
                        self.i += 1
                        c.alts.append(self.items("|", {";", "|"}))
                    for a in c.alts:
                        a.owner = "|"
                    return c
                c.body = first
                return c
        c.body = self.items(c.act or "clause", {";"})
        if not c.body.items and c.act not in ("$", "%", "&"):
            raise LangError("пустая клауза")
        return c

    def items(self, owner, stop):
        L = Lst([], owner)
        while True:
            k, t = self.peek()
            if k in ("eof", ")") or (k == "svc" and t in stop):
                break
            if (k, t) == ("op", "ε"):
                self.i += 1
                self.bind("ex").binder = L
                continue
            if t in RULES and k in ("op", "svc"):
                self.i += 1
                L.items.append(self.quant(t, stop))
                break
            L.items.append(self.formula())
        if not L.items and owner not in ("clause", "$", "%", "&"):
            raise LangError("пустая группа или пустая альтернатива")
        return L

    def bind(self, kind):
        k, t = self.next()
        if k != "var":
            raise LangError(f"ожидалась переменная, а не {t!r}")
        if t in self.vars:
            v = self.vars[t]
            if kind == "the" and v.kind == "ex" and v.binder is None and v.restr is None:
                v.kind = "the"
                return v
            raise LangError(f"переменная {t} связана повторно (в сообщении имя не переиспользуется)")
        v = self.vars[t] = Var(kind, t)
        return v

    def quant(self, t, stop):
        v = self.bind("all")
        restr = self.restrictor(v, t)
        return App(t, [v, restr, self.items(t, stop)])

    def restrictor(self, v, owner):
        k, t = self.peek()
        if k == "code" and t[0] == "σ" and not is_term_start(self.peek(1)):
            self.i += 1
            return Lst([App(t, [v])], owner)
        return self.farg(owner)

    def farg(self, owner):
        f = self.formula()
        if isinstance(f, Lst):
            f.owner = owner
            return f
        return Lst([f], owner)

    def ilit(self):
        k, t = self.next()
        if k != "ilit":
            raise LangError(f"ожидался интервал доверия вида =.8 или ~.6,.7, а не {t!r}")
        m = ILIT_RE.match(t)
        return ILit(m[1], m[2]) if m[1] else ILit("~", m[3], m[4])

    def formula(self):
        k, t = self.peek()
        if k == "(":
            self.i += 1
            L = self.items("(", set())
            if self.next()[0] != ")":
                raise LangError("ожидалась )")
            return L
        if k == ")":
            raise LangError("лишняя )")
        self.i += 1
        if k == "op":
            if t == "ν":
                return App("ν", [self.farg("ν")])
            if t in ("κ", "μ", "η"):
                return App(t, [self.term("a"), self.farg(t)])
            if t == "π":
                return App("π", [self.term("a"), self.ilit(), self.farg("π")])
            if t == "γ":
                return App("γ", [self.farg("γ")])
            if t == "ψ":
                return App("ψ", [self.farg("ψ"), self.farg("ψ")])
            if t == "ξ":
                return App("ξ", [self.term("e"), self.term("e")])
            if t == "δ":
                x, K = self.term("*"), self.farg("δ")
                if len(K.items) != 1 or not isinstance(K.items[0], App) or K.items[0].head not in ("κ", "κ101", "κ114"):
                    raise LangError("δ: второй аргумент обязан быть одним атомом κ, κ101 или κ114")
                return App("δ", [x, K])
            if t == "β":
                return App("β", [self.term("e"), self.farg("β")])
            if t == "τ":
                return App("τ", [self.term("e"), self.term("t")])
            if t == "λ":  # F в момент T; T — интервал: в каждый его момент
                return App("λ", [self.term("t"), self.farg("λ")])
            if t in ("α", "ε"):
                raise LangError(f"{t} в позиции аргумента: заключите в скобки")
            raise LangError(f"оператор {t} не начинает формулу")
        if k == "rel":
            n, i0 = 3 if t == "~" else 2, self.i - 1
            args = [self.kind() if t == "=" and self.peek()[0] == "code" and self.peek()[1][0] == "φ"
                    else self.term("?") for _ in range(n)]
            ks = {KIND_GROUP.get(x, x) for x in map(tkind, args) if x is not None}
            if t != "∈" and len(ks) > 1:  # число против момента, множества, статуса …
                raise LangError(f"{t}: термы разного вида {' и '.join(sorted(ks))} (позиция {self.toks.pos[i0]})")
            return App(t, args)
        if k == "code":
            slots, res = CODES[t][0], CODES[t][1]
            if res is not None:
                raise LangError(f"{t} — функция (терм), а не формула")
            return App(t, [self.farg(t) if sl == "f" else self.term(sl) for sl in slots])
        if (k, t) == ("svc", "→"):
            raise LangError(f"{t} в позиции аргумента: заключите в скобки")
        raise LangError(f"ожидалась формула, а не {t!r}")

    def kind(self):
        """φ-код — значение вида события; допустим только как аргумент =."""
        return Kind(self.next()[1])

    def term(self, slot):
        i0 = self.i
        x = self._term(slot)
        k = tkind(x)  # имя и число проверяет check_literals (сорт имени известен после разбора)
        if k is not None and not isinstance(x, (Name, Num)) and slot not in ("*", "?") and k not in KIND_OK.get(slot, ()):
            raise LangError(f"терм вида {k} в месте вида {slot} (позиция {self.toks.pos[i0]})")
        return x

    def _term(self, slot):
        k, t = self.next()
        if k == "var":
            return self.vars.get(t) or self.vars.setdefault(t, Var("ex", t))
        if k == "blank":
            return Var("ex")
        if (k, t) == ("name", "t0"):  # встроенный терм: момент отправки
            if slot not in ("t", "m", "?"):
                raise LangError(f"t0 (момент) в месте вида {slot}")
            return Name("t0")
        if k in ("name", "num"):
            node = Name(t) if k == "name" else Num(t)
            self.used.append((node, slot))
            return node
        if k == "svc":
            if t == "@":
                if slot not in ("r", "?"):
                    raise LangError(f"@ (последнее поручение) в месте вида {slot}")
                return AT
            if t in ("#", "^"):
                return App(t, [self.term("s")])
            if t in ("++", ">>", ":"):
                v = self.bind("agg")
                R = self.restrictor(v, t)
                last = self.farg(t) if t == ":" else self.term("n")
                return App(t, [v, R, last])
            if t == "×":
                return App("×", [self.term("n"), self.term("n")])
            if t == "+":  # m — момент (не число: число на месте t — длительность [t0−n; t0])
                return App("+", [self.term("m"), self.term("n")])
        if (k, t) == ("rel", "~"):  # терм-интервал [a; b]; формула ~ t a b — только в позиции формулы
            if slot not in ("t", "m", "?"):
                raise LangError(f"интервал ~ a b в месте вида {slot}")
            return App("~", [self.term("m"), self.term("m")])
        if k == "op":
            if t == "θ":
                if self.peek()[0] == "code" and self.peek()[1][0] == "σ":
                    v = Var("the")
                    v.restr = Lst([App(self.next()[1], [v])], "θ")
                    return v
                v = self.bind("the")
                v.restr = self.restrictor(v, "θ")
                return v
            if t == "ω":
                v = self.bind("agg")
                return App("ω", [v, self.restrictor(v, "ω")])
            if t == "ζ":
                k2, t2 = self.next()
                if k2 != "num" or "." in t2:
                    raise LangError("ζ требует целое число суток")
                return App("ζ", [Num(t2)])
        if k == "code" and t[0] == "φ" and slot == "k":  # вид события как значение: φ198
            return Kind(t)
        if k == "code" and t[0] == "σ":  # σN над множеством — атом «все элементы v сорта σN», не терм
            raise LangError(f"{t} — сорт (атом σN x), а не терм; множество сорта: ω x σN x")
        if k == "code" and is_fn(t):
            if t == "χ231":  # производный код: раскрытие ^ ω v φ387 v _ x
                x = self.term(CODES[t][0][0])
                v = Var("agg")
                return App("^", [App("ω", [v, Lst([App("φ387", [v, Var("ex"), x])], "ω")])])
            return App(t, [self.term(sl) for sl in CODES[t][0]])
        raise LangError(f"ожидался терм, а не {t!r}")


# вид значения терма по форме -> допустимые места; событие и момент сравнимы (событие на месте момента — граница)
KIND_OK = {"n": {"n"}, "t": {"t", "n", "e"}, "m": {"t", "e"}, "e": {"e"}, "s": {"s"}, "b": {"b"}, "k": {"k"},
           "v": {"v"}, "r": {"r"}}
KIND_GROUP = {"e": "t"}
TERM_KIND = {"×": "n", "#": "n", "++": "n", ":": "n", "+": "t", "~": "t", "ζ": "t", "^": "e", "ω": "s"}


def tkind(x):
    """Вид значения терма, видимый по форме: n число, t момент/интервал, e событие, s b k v r; None — неизвестен
    (переменная, имя, θ, функция со значением *)."""
    if isinstance(x, Num):
        return "n"
    if isinstance(x, Kind):
        return "k"
    if isinstance(x, Name):
        return "t" if x.text == "t0" else None
    if isinstance(x, At):
        return "r"
    if isinstance(x, App):
        if x.head in CODES:
            return None if CODES[x.head][1] == "*" else CODES[x.head][1]
        return TERM_KIND.get(x.head)
    return None


def check_literals(p, clauses):
    names = p.names
    decl, seen = {}, {skeleton(n): n for n in names}
    for node in iter_nodes(clauses):
        if isinstance(node, App) and node.head[0] == "σ" and isinstance(node.args[0], Name):
            n, c = node.args[0].text, node.head
            if names.get(n, c) != c or decl.get(n, c) != c:
                raise LangError(f"имя {n!r} объявлено с другим сортом")
            if n not in names:
                if core_double(n):
                    raise LangError(f"имя {n!r} — двойник знака ядра или числа")
                if seen.setdefault(skeleton(n), n) != n:
                    raise LangError(f"имя {n!r} — двойник объявленного имени {seen[skeleton(n)]!r}")
                decl[n] = c
    known = {**names, **decl}
    skel = {skeleton(n): n for n in known}
    for node, slot in p.used:
        if isinstance(node, Num):
            if slot not in ("n", "t", "?"):
                raise LangError(f"число {node.val} в месте вида {slot}")
            continue
        n = node.text
        if n not in known:
            if core_double(n):
                raise LangError(f"имя {n!r} — двойник знака ядра или числа")
            if skeleton(n) in skel:
                raise LangError(f"имя {n!r} — двойник объявленного имени {skel[skeleton(n)]!r}")
            raise LangError(f"имя {n!r} не объявлено: нужен атом сорта (σNNN {n}) или заголовок")
        srt = known[n]
        if slot in ("n", "e", "b", "r", "s", "v", "t", "m", "f"):
            raise LangError(f"имя {n!r} в месте вида {slot}")
        allowed = {"a": "σ358|σ387|σ390"}.get(slot, slot)
        if allowed not in ("*", "?") and srt not in allowed.split("|"):
            raise LangError(f"имя {n!r} сорта {srt} не допускается на месте {allowed}")
    for node in iter_nodes(clauses):  # имя — объект сорта: не число, не момент, не событие; holds: сравнение не T
        if isinstance(node, App) and (node.head in MIRROR or (node.head == "~" and len(node.args) == 3)):
            ks = {KIND_GROUP.get(k, k) for k in map(tkind, node.args) if k}
            for a in node.args:
                if type(a) is Name and a.text in known and (ks or node.head != "="):
                    raise LangError(f"имя {a.text!r} сорта {known[a.text]} в сравнении {node.head}: "
                                    f"имя — не число, не момент и не событие")
    return decl


def parse(s, names=None):
    names = default_header() if names is None else names
    toks = lex(s)
    p = Parser(toks, names)
    try:
        clauses = p.message()
        check_literals(p, clauses)
    except LangError as e:
        raise LangError(with_pos(str(e), s, toks, p, names)) from None
    msg = Msg(clauses, names)
    analyze(msg)  # проверка областей действия
    check_orders(msg, alpha=False)  # α по триггеру — по канону, в normalize
    return msg


def with_pos(err, s, toks, p, names):
    """Ошибка разбора с позицией. Необъявленное имя в записи — вероятная причина (двойник, опечатка), её и называем."""
    if "(позиция" in err:
        return err
    m = re.match(r"имя '([^']*)'", err)
    if m:
        return f"{err} (позиция {max(s.find(m[1]), 0)})"
    declared = set(names) | {b[1] for a, b in zip(toks, toks[1:]) if a[0] == "code" and a[1][0] == "σ"}
    for (kind, text), at in zip(toks, toks.pos):
        if kind == "name" and text not in declared and (text != "t0" or "t0" in err):  # t0 встроен: винить его
            return f"имя {text!r} не объявлено (позиция {at}); разбор: {err}"  # только за ошибку о нём самом
    return f"{err} (позиция {toks.pos[min(p.i, len(toks) - 1)] if toks else 0})"


def is_trigger(v, L):
    """v в D — само событие: место события атома φ или первый аргумент β (рестрикторы θ не просматриваются)."""
    stack = [L]
    while stack:
        n = stack.pop()
        if isinstance(n, App) and n.args and n.args[0] is v and (n.head == "β" or (n.head[0] == "φ" and n.head in CODES)):
            return True
        stack.extend(children(n))
    return False


def flips(n, ch):
    """ch меняет полярность относительно n: аргумент ν, рестриктор α и → (условие)."""
    return isinstance(n, App) and ((n.head == "ν" and ch is n.args[0]) or (n.head in RULES and ch is n.args[1]))


def reaction(node, x, pos):
    """В node (полярность pos) утверждается другое событие: атом φ или онсет β в позитивной полярности, событие
    которого — не x."""
    stack = [(node, pos)]
    while stack:
        n, p = stack.pop()
        if p and isinstance(n, App) and (n.head == "β" or n.head[0] == "φ" and n.head in CODES) and n.args[0] is not x:
            return True
        stack.extend((ch, p != flips(n, ch)) for ch in children(n))
    return False


def check_kinds(msg):
    """Виды термов в сравнении — по канону: событие (его границы χ101/χ114 — моменты) против числа — отказ,
    как в разборе; иначе canon не идемпотентен (ev_cmp вводит χ114 e)."""
    known = event_vars(msg)
    for L in all_lists(msg):
        for it in L.items:
            if isinstance(it, App) and it.head in MIRROR or (isinstance(it, App) and it.head == "~" and len(it.args) == 3):
                ks = {KIND_GROUP.get(k, k) for k in (tkind(a) or ("e" if isinstance(a, Var) and a in known.get(id(L), ()) else None)
                                                    for a in it.args) if k}
                if len(ks) > 1:
                    raise LangError(f"{it.head}: термы разного вида {' и '.join(sorted(ks))}")


def check_orders(msg, alpha=True):
    """→ x D K: x — событие из D. Одна идиома условной реакции: ! → x D K. alpha — проверка по канону (после
    нормализации, одно место; ревью 9b): под ! в позитивной позиции отвергается ∀ по событию-триггеру x из D —
    α x D B или ν ∃x (D ∧ ν B …) — если тело B в позитивной полярности утверждает другое событие (реакцию).
    Свойства самого x (сравнения, функции, сорта) и запреты событий (атом φ в негативной полярности B) допустимы:
    у атомов событий полярность дуалом не поглощается, значит, исход — функция смысла. Тело → — окно, не проверяется."""
    stack = [(c, c.act == "!", True) for c in msg.clauses]
    bound = {}
    for v in all_vars(msg) if alpha else ():
        if v.kind == "ex" and v.binder is not None:
            bound.setdefault(id(v.binder), []).append(v)
    bad = LangError("условная реакция пишется через →: ! → x D K")
    while stack:
        n, order, pos = stack.pop()
        if isinstance(n, App) and n.head == "→" and not is_trigger(n.args[0], n.args[1]):
            raise LangError("→ x D K: x должно быть событием из D (место события φ или β x)")
        if alpha and order and pos and isinstance(n, App):
            if n.head == "α" and is_trigger(n.args[0], n.args[1]) and reaction(n.args[2], n.args[0], True):
                raise bad
            if n.head == "ν":  # ν ∃x (D ∧ N …) = ∀x (D → ν N ∨ …): N — отрицания, D — остальное
                G = n.args[0]
                D = Lst([y for y in G.items if not is_neg(y)], "ν")
                if any(is_trigger(x, D) and any(reaction(y, x, False) for y in G.items if is_neg(y))
                       for x in bound.get(id(G), [])):
                    raise bad
        body = n.args[2] if isinstance(n, App) and n.head == "→" else None
        stack.extend((ch, order and ch is not body, pos != flips(n, ch)) for ch in children(n))


# ---------------------------------------------------------------- обход и анализ
def children(node):
    """Дочерние узлы (без переменной-связки в позиции 0 у связывающих операторов)."""
    if isinstance(node, Clause):
        return [x for x in (node.r, node.val, node.body) if x is not None] + (node.alts or [])
    if isinstance(node, Lst):
        return node.items
    if isinstance(node, App):
        return node.args[1:] if node.head in BINDERS else node.args
    return []


def iter_nodes(root, seen=None):
    seen = set() if seen is None else seen
    stack = list(root) if isinstance(root, list) else [root]
    while stack:
        n = stack.pop()
        yield n
        if isinstance(n, Var) and n.kind == "the" and id(n) not in seen:
            seen.add(id(n))
            stack.append(n.restr)
        stack.extend(children(n))


def analyze(msg):
    """occ: var -> список путей (кортежей узлов от корня); проверка областей; lca для ∃."""
    occ, done = {}, set()

    def go(node, path):
        if isinstance(node, Var):
            occ.setdefault(node, []).append(path)
            if node.kind == "the" and id(node) not in done:
                done.add(id(node))
                go(node.restr, (node.restr,))
            return
        if isinstance(node, (Lst, App)):
            path = path + (node,)
        for ch in children(node):
            go(ch, path)

    for c in msg.clauses:
        go(c, (c,))
    lca = {}
    for v, paths in occ.items():
        if v.kind in ("all", "agg"):
            if any(not any(isinstance(x, App) and x.head in BINDERS and x.args[0] is v for x in p) for p in paths):
                raise LangError(f"переменная {v.name} использована вне области своего связывания")
        if v.kind == "ex":
            pre = paths[0]
            for p in paths[1:]:
                k = 0
                while k < min(len(pre), len(p)) and pre[k] is p[k]:
                    k += 1
                pre = pre[:k]
            lists = [x for x in pre if isinstance(x, Lst)]
            if not lists:
                raise LangError(f"переменная ∃ {v.name} встречается в разных клаузах")
            lca[v] = lists[-1]
            if v.binder is not None and not any(v.binder is x for x in pre):
                raise LangError(f"переменная {v.name} использована вне области своего ε")
    return occ, lca


# ---------------------------------------------------------------- нормализатор: переписывания
DUAL = {"<": "≥", ">": "≤", "≤": ">", "≥": "<"}
MIRROR = {"=": "=", "<": ">", ">": "<", "≤": "≥", "≥": "≤"}
DOM = {"nonneg": (Decimal(0), None), "int": (Decimal(0), None), "unit": (Decimal(0), Decimal(1))}


def all_lists(msg):
    return [n for n in iter_nodes(msg.clauses) if isinstance(n, Lst)]


def all_vars(msg):
    return list({id(n): n for n in iter_nodes(msg.clauses) if isinstance(n, Var)}.values())


def move_binders(msg, src, dst):
    for v in all_vars(msg):
        if v.binder is src:
            v.binder = dst


def bound_here(L, lca, msg, vs=None):
    """Переменные ∃, чья область — ровно список L (vs — заранее собранные all_vars, если проход идёт по многим L)."""
    return [v for v in (all_vars(msg) if vs is None else vs)
            if v.kind == "ex" and (v.binder is L or (v.binder is None and lca.get(v) is L))]


def is_const(t):
    if isinstance(t, (Num, Name, At)) or (isinstance(t, Var) and t.kind == "val"):  # val — значение судьи (holds.key)
        return True
    if isinstance(t, App):
        if t.head == "ζ" or (is_fn(t.head) and not CODES[t.head][0]):
            return True
        if t.head == "+":
            return all(map(is_const, t.args))
    return False


def is_point(t):
    """Терм-число или момент: порядок на них полный, и ν < a b ≡ ≥ a b. У событий (интервалов) — нет."""
    if isinstance(t, Num) or (isinstance(t, Name) and t.text == "t0"):
        return True
    return isinstance(t, App) and (t.head in ("#", "++", ":", "+", "×", "ζ", "~")
                                   or (is_fn(t.head) and CODES[t.head][1] in ("n", "t")))


def slot_sorts(v, n):
    """Сорта v по атому n и его термам (без подформул): σN v, φN v (v — событие), место с одним сортом."""
    out = set()
    if isinstance(n, App) and n.head not in BINDERS:
        if n.head in CODES and n.head[0] in "σφ" and n.args[0] is v:
            out.add(n.head)
        for sl, x in zip(CODES[n.head][0] if n.head in CODES else (), n.args):
            if x is v and sl[0] == "σ" and "|" not in sl:
                out.add(sl)
        for x in n.args:
            if isinstance(x, App):
                out |= slot_sorts(v, x)
    return out


def implied_sorts(v, items):
    """Сорта v, которые задаёт конъюнкция items: атомы в положительной позиции (скобки, ν ν) и их термы."""
    out = set()
    for it in items:
        if isinstance(it, Lst):
            out |= implied_sorts(v, it.items)
        elif isinstance(it, App) and it.head == "ν" and len(it.args[0].items) == 1 \
                and isinstance(it.args[0].items[0], App) and it.args[0].items[0].head == "ν":
            out |= implied_sorts(v, it.args[0].items[0].args[0].items)
        else:
            out |= slot_sorts(v, it)
    return out


def skey(n):
    if isinstance(n, Var):
        return ("v", id(n))
    if isinstance(n, Name):
        return ("n", n.text)
    if isinstance(n, Num):
        return ("#", str(n.val.normalize()))
    if isinstance(n, App):
        return (n.head,) + tuple(skey(a) for a in n.args)
    if isinstance(n, Lst):
        return ("L",) + tuple(skey(a) for a in n.items)
    return (type(n).__name__,)


def dom(t):
    if isinstance(t, App):
        if t.head == "#":
            return "int"
        if t.head == ":":
            return "unit"
        if t.head in CODES:
            return CODES[t.head][2]
    return None


def p_flatten(msg):
    for L in all_lists(msg):  # после правки — выход: остальные списки обхода уже могли выпасть из дерева
        if any(isinstance(it, Lst) for it in L.items):
            new = []
            for it in L.items:
                if isinstance(it, Lst):
                    move_binders(msg, it, L)
                    new.extend(it.items)
                else:
                    new.append(it)
            L.items = new
            return True
    return False



def is_neg(y):
    return isinstance(y, App) and y.head in ("ν", "α")


def is_dual(y):
    """Сравнение точек (чисел, моментов): его отрицание — двойственное сравнение."""
    return isinstance(y, App) and y.head in DUAL and all(map(is_point, y.args))


def nu_ex(msg, L, i, xs, Rs, items):
    """L.items[i] := ν ∃xs (items); ε рестрикторов Rs — в новую конъюнкцию."""
    G = Lst(items, "ν")
    for R in Rs:
        move_binders(msg, R, G)
    for x in xs:
        x.kind, x.binder = "ex", G
    L.items[i] = App("ν", [G])
    return True


def p_neg(msg):
    occ, lca = analyze(msg)
    for L in all_lists(msg):
        for i, it in enumerate(L.items):
            if not isinstance(it, App):
                continue
            if it.head == "α":  # α x R B ≡ ν ∃x (R ∧ ν B); канон — α ровно там, куда ведёт правило ν∃ -> α ниже
                x, R, B = it.args
                one = B.items[0] if len(B.items) == 1 and not any(v.binder is B for v in all_vars(msg)) else None
                if isinstance(one, App) and one.head == "ν":  # α x R ν F  ->  ν ∃x (R ∧ F)
                    return nu_ex(msg, L, i, [x], [R], R.items + [one.args[0]])
                if isinstance(one, App) and one.head == "α":  # α x R α y R2 F  ->  ν ∃x ∃y (R ∧ R2 ∧ ν F)
                    y, R2, B2 = one.args
                    B2.owner = "ν"
                    return nu_ex(msg, L, i, [x, y], [R, R2], R.items + R2.items + [App("ν", [B2])])
                if (not any(n is x for n in iter_nodes([B]))  # x не в теле (и пустое α): ν∃ без α-формы
                        or any(map(is_neg, R.items))  # ν или α в R: два отрицания
                        or (is_dual(one) and any(map(is_dual, R.items)))):  # α x (… < a) ≥ b: два сравнения
                    B.owner = "ν"
                    return nu_ex(msg, L, i, [x], [R], R.items + [App("ν", [B])])
            if it.head != "ν":
                continue
            inner = it.args[0]
            E = bound_here(inner, lca, msg)
            one = inner.items[0] if len(inner.items) == 1 else None
            if isinstance(one, App) and not E:
                if one.head == "ν":  # ν ν F -> F
                    L.items[i] = one.args[0]
                    return True
                if one.head in DUAL and all(map(is_point, one.args)):  # ν < a b -> ≥ a b (числа, моменты)
                    L.items[i] = App(DUAL[one.head], one.args)
                    return True
                if one.head == "α":  # ν α x R B -> ∃x (R ∧ ν B)
                    x, R, B = one.args
                    G = Lst(R.items + [App("ν", [B])], L.owner)
                    B.owner = "ν"
                    move_binders(msg, R, G)
                    x.kind, x.binder = "ex", G
                    L.items[i] = G
                    return True
            # отрицание в конъюнкции: ν F, α y R2 F2 (= ν ∃y (R2 ∧ ν F2)); при их отсутствии — сравнение точек
            # (< a b = ν ≥ a b): тело α — оно, остальное — рестриктор
            negs = [j for j, y in enumerate(inner.items) if is_neg(y)] or \
                [j for j, y in enumerate(inner.items) if is_dual(y)]
            if len(negs) == 1 and len(inner.items) > 1 and E:  # ν ∃x (R ∧ ν F) -> α x R F
                N = inner.items[negs[0]]
                inN = [v for v in E if any(any(n is N for n in p) for p in occ.get(v, []))]
                f = N.args[0] if N.head == "ν" else None
                if f is not None and len(f.items) == 1 and is_dual(f.items[0]) and not bound_here(f, lca, msg):
                    inN = []  # ν < a b сначала станет ≥ a b (иначе α x (R ≥ a) < b <-> ν∃ по кругу)
                if len(inN) == 1:
                    x = inN[0]
                    R = Lst([y for j, y in enumerate(inner.items) if j != negs[0]], "α")
                    for v in E:
                        if v is not x and v.binder is inner:
                            v.binder = R
                    if N.head == "ν":
                        body = N.args[0]
                    elif N.head in DUAL:  # ν ∃x (R ∧ ≥ a b) -> α x R < a b
                        body = Lst([App(DUAL[N.head], N.args)], "α")
                    else:  # ν ∃x (R ∧ α y R2 F2) -> α x R ∃y (R2 ∧ ν F2)
                        y, R2, F2 = N.args
                        body = Lst(R2.items + [App("ν", [F2])], "α")
                        F2.owner = "ν"
                        move_binders(msg, R2, body)
                        y.kind, y.binder = "ex", body
                    body.owner = "α"
                    x.kind, x.binder = "all", None
                    L.items[i] = App("α", [x, R, body])
                    return True
    return False


def enum_consts(it, x):
    """Конечная дизъюнкция равенств x с именами: = x c или ν (ν = x c1 ν = x c2 …) -> [c…]; иначе None."""
    def one(y):
        if isinstance(y, App) and y.head == "=":
            for p, q in (y.args, y.args[::-1]):
                if p is x and type(q) is Name and q.text != "t0":
                    return q
        return None
    if (c := one(it)) is not None:
        return [c]
    if isinstance(it, App) and it.head == "ν" and len(it.args[0].items) > 1:
        cs = [one(y.args[0].items[0]) if isinstance(y, App) and y.head == "ν" and len(y.args[0].items) == 1
              else None for y in it.args[0].items]
        if None not in cs:
            return cs
    return None


def expand_enum(msg, L, k, x, cs):
    """∃x (∨ x = c_i ∧ R) -> R_o ∧ ∨_i R_x[x:=c_i] (∨ — ν (ν … ν …)). R_x — элементы, связанные с x через ∃
    этой конъюнкции (их ∃ — свои в каждом дизъюнкте), R_o — остальные. False — R_x пуст (∃x Dis истинно)."""
    occ, lca = analyze(msg)
    E = {id(v) for v in bound_here(L, lca, msg)}
    rest = [y for j, y in enumerate(L.items) if j != k]
    vs = [{id(n) for n in iter_nodes([y]) if isinstance(n, Var)} for y in rest]
    ids, comp = {id(x)}, set()
    while True:
        new = {j for j, v in enumerate(vs) if j not in comp and v & ids}
        if not new:
            break
        comp |= new
        for j in new:
            ids |= vs[j] & E
    if not comp:
        return False
    part = [rest[j] for j in sorted(comp)]
    free = set().union(*(free_ids(y, lca) for y in part)) - E
    pin = {id(n): n for n in iter_nodes(part) if isinstance(n, Var) and id(n) in free}
    alts = []
    for c in cs:
        D = Lst([], "ν")
        D.items = copy.deepcopy(part, {**pin, id(x): Name(c.text), id(L): D})
        alts.append(App("ν", [D]))
    L.items = [y for j, y in enumerate(rest) if j not in comp] + [App("ν", [Lst(alts, "ν")])]
    return True


def parents(msg):
    return {id(ch): n for n in iter_nodes(msg.clauses) for ch in children(n)}


def absorb(parent, node, val):
    """node ≡ val (истина/ложь) в своей конъюнкции: истина удаляется, ложь делает конъюнкцию ложной, ν над ней —
    истинным, и так далее. None — поглощено; иначе значение, до которого выродилась формула, когда поглощать
    некуда (единственный элемент не под ν: клауза, рестриктор, тело)."""
    while True:
        P = parent[id(node)]
        if val and len(P.items) > 1:
            P.items = [x for x in P.items if x is not node]
            return None
        nu = parent.get(id(P))
        if not (isinstance(nu, App) and nu.head == "ν"):
            return val
        node, val = nu, not val


def absorbed(msg, L, i, val):
    """L.items[i] ≡ val: поглотить (absorb) или удалить из тела $ % & (пустое допустимо). None — сделано; иначе
    значение, до которого выродилась формула (True — тавтология, False — противоречие): отказ строит вызывающий,
    форм для ⊤ и ⊥ в языке нет."""
    r = absorb(parents(msg), L.items[i], val)
    if r is not None and L.owner in ("$", "%", "&"):
        del L.items[i]
        return None
    return r


def p_ground(msg):
    """Равенство двух констант (имён, чисел) — истина или ложь (имена различны, как в holds); поглощается absorb.
    Непоглощённое — отказ: тавтологии с разными именами дают один отказ, а не разные «каноны»."""
    for L in all_lists(msg):
        for i, it in enumerate(L.items):
            if isinstance(it, App) and it.head == "=" and all(isinstance(a, (Name, Num)) for a in it.args):
                same = eq(*it.args)
                r = absorbed(msg, L, i, same)
                if r is None:
                    return True
                a, b = sorted(fmt(x.val) if isinstance(x, Num) else x.text if isinstance(x, Kind) else qname(x.text)
                              for x in it.args)
                raise LangError(f"{'тавтология' if r else 'противоречие'}: «= {a} {b}» — константы "
                                f"{'равны' if same else 'различны'}, формула вырождается")
    return False


def p_enum(msg):
    """Квантор по конечной дизъюнкции равенств с именами раскрывается подстановкой: ∃x (x = a ∨ x = b) ∧ R(x)
    -> R(a) ∨ R(b); α x (Dis ∧ R') B — через ν∃ (∀ -> конъюнкция). Имя обозначает объект универсума.
    Переписывание принимается, только если итог разбирается (имя подходит месту, ≤ 11 переменных)."""
    if not any(isinstance(n, App) and n.head == "=" and any(type(a) is Name for a in n.args)
               for n in iter_nodes(msg.clauses)):
        return False
    occ, lca = analyze(msg)
    vs = all_vars(msg)
    for L in all_lists(msg):
        E = bound_here(L, lca, msg, vs)
        for i, it in enumerate(L.items):
            if isinstance(it, App) and it.head == "α":
                x = it.args[0]
                ks = [k for k, y in enumerate(it.args[1].items) if enum_consts(y, x)]
            else:
                x = next((v for v in E if enum_consts(it, v)), None)
                ks = [i] if x else []
            if ks and rewrite_enum(msg, L, i, x, ks[0]):
                return True
    return False


def rewrite_enum(msg, L, i, x, k):
    memo = {id(msg.names): msg.names}
    m2 = copy.deepcopy(msg, memo)
    L2, x2 = memo[id(L)], memo[id(x)]
    it = L2.items[i]
    if isinstance(it, App) and it.head == "α":  # α x R B -> ν ∃x (R ∧ ν B), дизъюнкция — на том же месте k
        _, R, B = it.args
        B.owner = "ν"
        nu_ex(m2, L2, i, [x2], [R], R.items + [App("ν", [B])])
        L2 = L2.items[i].args[0]
    cs = enum_consts(L2.items[k], x2)
    if not expand_enum(m2, L2, k, x2, cs):
        return False
    if msg.strict:  # ключ оракула судьи (holds.key) содержит значения, которые не разбираются
        try:
            parse(render(m2), msg.names)
        except LangError:
            return False
    msg.clauses = m2.clauses
    return True


ORACLE_HEADS = {"π", "κ", "μ", "η", "γ", "ψ", "δ", "ξ", "κ101", "κ114"}


def now_free(L):
    """В L нет значений, зависящих от момента оценки: χ-кодов (кроме χ101 χ114 χ462 — по событиям) и оракулов
    (их таблица не индексирована моментом — λ над ними не снимаем). Тело вложенного λ с не зависящим от момента
    T задаёт свой момент и не считается."""
    stack = [L]
    while stack:
        n = stack.pop()
        if isinstance(n, App):
            if n.head == "λ" and fixed(n.args[0]):
                continue
            if n.head in ORACLE_HEADS or (n.head[0] == "χ" and n.head in CODES and n.head not in ("χ101", "χ114", "χ462")):
                return False
        stack.extend(children(n))
    return True


def fixed(t):
    """Терм-момент/интервал не зависит от момента оценки."""
    if isinstance(t, (Var, Num, Name)) or (isinstance(t, App) and t.head == "ζ"):
        return True
    return isinstance(t, App) and ((t.head == "+" and isinstance(t.args[1], Num) and fixed(t.args[0]))
                                   or (t.head in ("χ101", "χ114") and fixed(t.args[0]))
                                   or (t.head == "~" and all(map(fixed, t.args))))


def bounds(t):
    """Момент как отрезок [lo; hi] в секундах от начала ζ 0, если известен без модели: ζ n — точка, t0 — в
    [0; 86400], + T s — сдвиг; иначе None."""
    if isinstance(t, Name) and t.text == "t0":
        return Decimal(0), Decimal(86400)
    if isinstance(t, App) and t.head == "ζ":
        return t.args[0].val * 86400, t.args[0].val * 86400
    if isinstance(t, App) and t.head == "+" and isinstance(t.args[1], Num) and (b := bounds(t.args[0])):
        return b[0] + t.args[1].val, b[1] + t.args[1].val
    return None


def safe(t):
    """Терм-момент/интервал всегда определён и непуст: t0, число ≥ 0 (интервал), ζ n, + safe s, ~ a b с safe
    концами и a ≤ b, видимым без модели (одна база со сдвигами или отрезки bounds)."""
    if isinstance(t, App) and t.head == "~" and len(t.args) == 2 and all(map(safe, t.args)):
        (ba, sa), (bb, sb) = map(offset, t.args)
        return (eq(ba, bb) and sa <= sb) or bool((x := bounds(t.args[0])) and (y := bounds(t.args[1])) and x[1] <= y[0])
    return ((isinstance(t, Num) and t.val >= 0) or (isinstance(t, Name) and t.text == "t0")
            or (isinstance(t, App) and t.head == "ζ")
            or (isinstance(t, App) and t.head == "+" and isinstance(t.args[1], Num) and safe(t.args[0])))


def p_lambda(msg):
    """λ T F: (1) λ t0 F -> F, где момент оценки — t0 (не под λ и не в теле β); (2) λ T (λ T2 F) -> λ T2 F,
    если T2 не зависит от момента и T = T2 или T всегда определён и непуст; (3) λ T F -> F, если в F нет
    значений, зависящих от момента, а T всегда определён и непуст."""
    if not any(isinstance(n, App) and n.head == "λ" for n in iter_nodes(msg.clauses)):
        return False
    occ, lca = analyze(msg)
    at_t0 = {}
    for n in iter_nodes(msg.clauses):  # λ 0 F = F в t0
        if isinstance(n, App) and n.head == "λ" and isinstance(n.args[0], Num) and n.args[0].val == 0:
            n.args[0] = Name("t0")
            return True

    def go(n, ok):  # момент — не t0: тело λ и β, места φ (начало события), аргумент оракула (самостоятельная формула)
        if isinstance(n, Lst):
            at_t0[id(n)] = ok
        for ch in children(n):
            go(ch, ok and not (isinstance(n, App) and (
                (n.head in ("λ", "β") or n.head in ORACLE_HEADS) and isinstance(ch, Lst)
                or n.head[0] == "φ" and n.head in CODES and ch is not n.args[0])))

    for r in msg.clauses + [v.restr for v in all_vars(msg) if v.kind == "the"]:  # θ-рестриктор — в t0
        go(r, True)
    for L in all_lists(msg):
        for i, it in enumerate(L.items):
            if not (isinstance(it, App) and it.head == "λ"):
                continue
            T, B = it.args
            one = B.items[0] if len(B.items) == 1 and not bound_here(B, lca, msg) else None
            if ((isinstance(T, Name) and T.text == "t0" and at_t0.get(id(L))) or (safe(T) and now_free(B))):
                L.items[i] = B  # группа: p_flatten растворит её вместе с ∃
                return True
            if (isinstance(one, App) and one.head == "λ" and fixed(one.args[0])
                    and (safe(T) or (fixed(T) and eq(T, one.args[0])))):
                L.items[i] = one
                return True
        lams = [it for it in L.items if isinstance(it, App) and it.head == "λ"]
        for a, b in itertools.combinations(lams, 2):
            if eq(a.args[0], b.args[0]):  # λ T F1 ∧ λ T F2 -> λ T (F1 ∧ F2): ∀ по моментам T распределяется по ∧
                move_binders(msg, b.args[1], a.args[1])
                a.args[1].items += b.args[1].items
                L.items = [x for x in L.items if x is not b]
                return True
    return False


def offset(t):
    """Момент как (база, сдвиг): + B s -> (B, s), иначе (t, 0)."""
    return (t.args[0], t.args[1].val) if isinstance(t, App) and t.head == "+" and isinstance(t.args[1], Num) \
        else (t, Decimal(0))


def day(t):
    """Номер суток n, если t — их начало: ζ n или + ζ (n−1) 86400; иначе None."""
    b, s = offset(t)
    if isinstance(b, App) and b.head == "ζ" and s % 86400 == 0:
        return b.args[0].val + s / 86400
    return None


def p_span(msg):
    """Терм-интервал ~ a b: при a > b, видимом без модели (одна база, сдвиги a > b), — отказ «пустой интервал»
    (как у сравнений); отрицательное число на месте интервала λ и τ ([t0−n; t0] пуст) — тоже. На месте интервала
    одна форма: ~ (+ t0 -n) t0 -> n; ~ ζ n ζ (n+1) и ~ ζ n (+ ζ n 86400) -> ζ n; ~ χ101 e χ114 e -> e (e — событие);
    + I 0 (момент — начало интервала I) -> χ101 ζ n, a у ~ a b, χ101 e."""
    for n in iter_nodes(msg.clauses):
        if isinstance(n, App) and n.head == "~" and len(n.args) == 2:
            (ba, sa), (bb, sb) = map(offset, n.args)
            if eq(ba, bb) and sa > sb:
                raise LangError("пустой интервал: ~ a b при a > b")
    known = None
    for L in all_lists(msg):
        for n in L.items:  # λ и τ — элементы конъюнкции
            j = {"λ": 0, "τ": 1}.get(n.head) if isinstance(n, App) else None
            I = n.args[j] if j is not None else None
            if isinstance(I, Num) and I.val < 0:
                raise LangError(f"пустой интервал: {n.head} {fmt(I.val)} — отрицательная длительность")
            if not (isinstance(I, App) and len(I.args) == 2 and I.head in ("~", "+")):
                continue
            if I.head == "+":
                T = I.args[0]
                if not (isinstance(I.args[1], Num) and I.args[1].val == 0):
                    continue
                if isinstance(T, App) and T.head in ("ζ", "~"):
                    n.args[j] = T.args[0] if T.head == "~" else App("χ101", [T])
                    return True
                known = event_vars(msg) if known is None else known
                if isinstance(T, Var) and T in known.get(id(L), ()):
                    n.args[j] = App("χ101", [T])
                    return True
                continue
            a, b = I.args
            (ba, sa), (bb, sb) = offset(a), offset(b)
            if isinstance(ba, Name) and ba.text == "t0" and sa <= 0 and isinstance(bb, Name) and bb.text == "t0" and sb == 0:
                n.args[j] = Num(-sa)
                return True
            if (d := day(a)) is not None and day(b) == d + 1 and sa == 0:
                n.args[j] = a
                return True
            if (isinstance(a, App) and isinstance(b, App) and (a.head, b.head) == ("χ101", "χ114")
                    and isinstance(a.args[0], Var) and a.args[0] is b.args[0]):
                known = event_vars(msg) if known is None else known
                if a.args[0] in known.get(id(L), ()):
                    n.args[j] = a.args[0]
                    return True
    return False


def is_moment(t):
    """Терм заведомо момента (не интервал и не событие): t0, + T s, χ101/χ114 x."""
    return (isinstance(t, Name) and t.text == "t0") or (isinstance(t, App) and t.head in ("+", "χ101", "χ114"))


def at_moment(t):
    """Интервал на месте момента — его начало: ~ a b -> a; χ101 ζ n -> ζ n; χ114 ζ n -> ζ (n+1). None — без изменений
    (~ на месте * у χ101/χ114 не разбирается)."""
    if isinstance(t, App) and t.head == "~" and len(t.args) == 2:
        return t.args[0]
    if isinstance(t, App) and t.head in ("χ101", "χ114") and isinstance(t.args[0], App) and t.args[0].head == "ζ":
        return t.args[0] if t.head == "χ101" else App("ζ", [Num(t.args[0].args[0].val + 1)])
    return None


def p_terms(msg):
    ch = False
    for n in list(iter_nodes(msg.clauses)):
        if not isinstance(n, App):
            continue
        if n.head in MIRROR or n.head in ("~", "+"):  # места моментов: сравнения, границы ~ t a b, концы ~ a b, база +
            for j, a in enumerate(n.args[:1] if n.head == "+" else n.args[1:] if n.head == "~" and len(n.args) == 3 else n.args):
                if (b := at_moment(a)) is not None:
                    n.args[j if n.head != "~" or len(n.args) == 2 else j + 1], ch = b, True
        for j, a in enumerate(n.args):
            if isinstance(a, App) and a.head == "×" and all(isinstance(x, Num) for x in a.args):  # × чисел — число
                n.args[j], ch = Num(a.args[0].val * a.args[1].val), True
            elif isinstance(a, App) and a.head == "+" and isinstance(a.args[1], Num):
                T, s = a.args
                if s.val == 0 and not (j == {"λ": 0, "τ": 1}.get(n.head) and not is_moment(T)):
                    n.args[j], ch = T, True  # на месте интервала + I 0 — момент, а I — интервал: там его сводит p_span
                elif isinstance(T, App) and T.head == "+" and isinstance(T.args[1], Num):
                    n.args[j], ch = App("+", [T.args[0], Num(T.args[1].val + s.val)]), True
    return ch


def ev_atom(it):
    """Событие, которое атом утверждает: место события φ или β (атом ложен, если это не событие)."""
    if isinstance(it, App) and (it.head == "β" or it.head[0] == "φ" and it.head in CODES) and isinstance(it.args[0], Var):
        return it.args[0]
    return None


def event_vars(msg):
    """id(Lst) -> переменные, которые в ней — события, если конъюнкция не ложна: событие атома φ/β этой или
    объемлющей конъюнкции, рестриктора своей связки (α → ω ++ : >>) или своего θ-рестриктора. Атом φ/β на
    не-событии — F (holds), значит, конъюнкция с ним ложна при любом значении сравнения внутри неё."""
    ev = lambda items: {x for x in map(ev_atom, items) if x is not None}  # noqa: E731
    the = {v for v in all_vars(msg) if v.kind in ("the", "val") and v.restr is not None and v in ev(v.restr.items)}
    out = {}

    def go(n, known):
        if isinstance(n, Lst):
            known = known | ev(n.items)
            out[id(n)] = known
        elif isinstance(n, App) and n.head in ORACLE_HEADS:
            known = the  # аргумент оракула — самостоятельная формула (его ключ — её canon): сведения извне не идут
        elif isinstance(n, App) and n.head in BINDERS and n.args[0] in ev(n.args[1].items):
            known = known | {n.args[0]}
        for ch in children(n):
            go(ch, known)

    for r in msg.clauses + [v.restr for v in all_vars(msg) if v.kind == "the"]:
        go(r, the)
    return out


ENDS = {"<": ("χ114", "χ101"), "≤": ("χ114", "χ101"), ">": ("χ101", "χ114"), "≥": ("χ101", "χ114")}


def ev_cmp(it, known):
    """Событие на месте момента — слева от < ≤ его конец, справа начало (у > ≥ наоборот): сторона «событие e»
    равна стороне «χ114/χ101 e». Канон: обе стороны события — короткая запись (< e1 e2); одна — явная граница
    χ114/χ101 (сравнение точек: под ν оно сводится к дуалу, α/ν∃ выбираются одинаково). None — без изменений."""
    if not (isinstance(it, App) and it.head in ENDS):
        return None
    ends, sides = ENDS[it.head], []
    for t, fn in zip(it.args, ends):
        x = t.args[0] if isinstance(t, App) and t.head == fn else t
        is_ev = (isinstance(x, Var) and x in known) or (isinstance(x, App) and (  # терм-событие: ^ S, χ231 x
            x.head == "^" or (x.head in CODES and CODES[x.head][1] == "e")))
        sides.append(x if is_ev else None)
    if None not in sides:
        new = sides
    else:
        new = [t if e is None else App(fn, [e]) for t, e, fn in zip(it.args, sides, ends)]
    return None if all(map(eq, it.args, new)) else App(it.head, new)


def p_cmp(msg):
    occ, lca = analyze(msg)
    known = event_vars(msg)
    for L in all_lists(msg):
        for i, it in enumerate(L.items):
            if not isinstance(it, App) or it.head not in MIRROR:
                continue
            a, b = it.args
            if (it.head == "=" and eq(a, b) and len(L.items) > 1 and (isinstance(a, (Num, Name)) or (
                    isinstance(a, Var) and a.kind != "the" and (a.kind != "ex" or len(occ[a]) > 2
                                                                or (a.binder or lca.get(a)) is not L)))):
                # = a a истинно, только если a определён и (для ∃ этой конъюнкции) встречается ещё где-то
                del L.items[i]
                return True
            if (is_const(a) and not is_const(b)) or (is_const(a) == is_const(b) and it.head in (">", "≥")):
                L.items[i] = App(MIRROR[it.head], [b, a])
                return True
            if (it.head == "<" and isinstance(a, App) and isinstance(b, App) and a.head == "χ114" and b.head == "χ101"
                    and isinstance(a.args[0], Var) and isinstance(b.args[0], Var)):  # N4a
                L.items[i] = App("<", [a.args[0], b.args[0]])
                return True
        for i, it in enumerate(L.items):  # N4a: ≥ χ101 x I ∧ ≤ χ114 x χ114 I -> τ x I
            if isinstance(it, App) and it.head == "≥" and isinstance(it.args[0], App) and it.args[0].head == "χ101":
                x, I = it.args[0].args[0], it.args[1]
                end = App("χ114", [I])
                end = at_moment(end) or end  # конец ζ n на месте момента уже записан как ζ (n+1)
                for j, jt in enumerate(L.items):
                    if (isinstance(jt, App) and jt.head == "≤" and eq(jt.args[0], App("χ114", [x]))
                            and eq(jt.args[1], end)):
                        L.items[i] = App("τ", [x, I])
                        del L.items[j]
                        return True
        for i, it in enumerate(L.items):  # после τ: его посылки — в форме χ101/χ114
            new = ev_cmp(it, known.get(id(L), ()))
            if new is not None:
                L.items[i] = new
                return True
        for i, it in enumerate(L.items):  # после ev_cmp: ≥ x a ∧ ≤ x b -> ~ x a b для точек (у событий это τ)
            if isinstance(it, App) and it.head == "≥" and all(map(is_point, it.args)) and dom(it.args[0]) != "angle":
                x = it.args[0]  # угол: ~ при a > b — дуга через 0, а не пустое ∧ (как в p_merge)
                for j, jt in enumerate(L.items):
                    if isinstance(jt, App) and jt.head == "≤" and eq(jt.args[0], x) and is_point(jt.args[1]):
                        L.items[i] = App("~", [x, it.args[1], jt.args[1]])
                        del L.items[j]
                        return True
        if p_merge(L, lambda t: akey(msg, occ, lca, t) if isinstance(t, App) else skey(t),
                   lambda a, b: same(lca, a, b)):
            return True
    return False


def _int_bound(v, closed, lower):
    from decimal import ROUND_CEILING, ROUND_FLOOR
    if lower:
        return v.to_integral_value(ROUND_CEILING) if closed else v.to_integral_value(ROUND_FLOOR) + 1
    return v.to_integral_value(ROUND_FLOOR) if closed else v.to_integral_value(ROUND_CEILING) - 1


def p_merge(L, key, same_term):
    """Сравнения одного терма с числами — в один интервал; термы равны с точностью до связанных имён:
    key — быстрый ключ, same_term — проверка α-эквивалентности."""
    groups = []
    for it in L.items:
        if (isinstance(it, App) and it.head in ("=", "<", ">", "≤", "≥", "~")
                and all(isinstance(x, Num) for x in it.args[1:]) and dom(it.args[0]) != "angle"):
            k = key(it.args[0])
            g = next((g for gk, g in groups if gk == k and same_term(g[0].args[0], it.args[0])), None)
            if g is None:
                groups.append((k, [it]))
            else:
                g.append(it)
    for _, g in groups:
        t, d = g[0].args[0], dom(g[0].args[0])
        dlo, dhi = DOM.get(d, (None, None))
        lo, hi, lc, hc = dlo, dhi, True, True
        for it in g:
            v = [x.val for x in it.args[1:]]
            cons = {"=": [(0, v[0], True), (1, v[0], True)], "<": [(1, v[0], False)], "≤": [(1, v[0], True)],
                    ">": [(0, v[0], False)], "≥": [(0, v[0], True)],
                    "~": [(0, v[0], True), (1, v[-1], True)]}[it.head]
            for side, val, cl in cons:
                if side == 0 and (lo is None or val > lo or (val == lo and not cl)):
                    lo, lc = val, cl
                if side == 1 and (hi is None or val < hi or (val == hi and not cl)):
                    hi, hc = val, cl
        if d == "int":
            if lo is not None:
                lo, lc = _int_bound(lo, lc, True), True
            if hi is not None:
                hi, hc = _int_bound(hi, hc, False), True
        if lo is not None and hi is not None and (lo > hi or (lo == hi and not (lc and hc))):
            raise LangError("пустой интервал: сравнения одного терма несовместны")
        keep_lo = lo is not None and not (dlo is not None and lo == dlo and lc)
        keep_hi = hi is not None and not (dhi is not None and hi == dhi and hc)
        if lo is not None and lo == hi:
            out = [App("=", [t, Num(lo)])]
        elif keep_lo and keep_hi and lc and hc:
            out = [App("~", [t, Num(lo), Num(hi)])]
        else:
            out = ([App("≥" if lc else ">", [t, Num(lo)])] if keep_lo else []) + \
                  ([App("≤" if hc else "<", [t, Num(hi)])] if keep_hi else [])
            if not out:  # обе границы — границы домена: остаётся «терм определён» (иначе U стало бы T)
                out = [App("≥", [t, Num(dlo)])]
        for o, it in zip(out, g):  # у каждого выхода — свой терм: связанные внутри имена не делятся
            o.args[0] = it.args[0]
        if len(out) != len(g) or not all(map(eq, out, g)):
            pos = next(k for k, x in enumerate(L.items) if x is g[0])
            L.items = [x for x in L.items if not any(x is y for y in g)]
            L.items[pos:pos] = out
            return True
    return False


def p_ilit(msg):
    one, zero = Decimal(1), Decimal(0)
    for n in iter_nodes(msg.clauses):
        if not (isinstance(n, App) and n.head == "π"):
            continue
        I = n.args[1]
        lo, lc, hi, hc = zero, True, one, True
        if I.rel in ("=", "~", ">", "≥"):
            lo, lc = max(I.a, zero), I.rel != ">" or I.a < zero
        if I.rel in ("=", "<", "≤"):
            hi, hc = min(I.a, one), I.rel != "<" or I.a > one
        if I.rel == "~":
            hi = min(I.b, one)
        if lo > hi or (lo == hi and not (lc and hc)):
            raise LangError("пустой интервал доверия")
        if lo == hi:
            new = ILit("=", lo)
        elif lo == zero and lc and hi == one and hc:
            raise LangError("тривиальный интервал доверия [0,1]")
        elif lo == zero and lc:
            new = ILit("≤" if hc else "<", hi)
        elif hi == one and hc:
            new = ILit("≥" if lc else ">", lo)
        else:
            new = ILit("~", lo, hi)
        if (new.rel, new.a, new.b) != (I.rel, I.a, I.b):
            n.args[1] = new
            return True
    return False


def p_sorts(msg):
    """Сортовый атом, выводимый из заголовка или из места кода, удаляется. В рестрикторе θ — и из места
    функции-терма (там важно только «R истинен», а без сорта функция не определена); вне θ — только из
    места атома: на чужом сорте атом ложен (замкнутый мир), а функция была бы U и меняла бы смысл под ν."""
    restr = {id(v.restr): v for v in all_vars(msg) if v.kind == "the"}
    for L in all_lists(msg):
        for i, it in enumerate(L.items):
            if not (isinstance(it, App) and it.head[0] == "σ"):
                continue
            a = it.args[0]
            lab = a.text if isinstance(a, Name) else a.name if isinstance(a, Var) and a.kind == "val" else None
            if lab is not None and msg.names.get(lab) == it.head:  # истина: поглощается, пока есть куда
                r = absorbed(msg, L, i, True)
                if r is None:
                    return True
                why = "тавтология по заголовку" if r else "противоречие с заголовком"  # полярность — по цепочке ν
                raise LangError(f"{why}: «{it.head} {lab}» — уже в заголовке, формула вырождается")
            if restr.get(id(L)) is a and it.head in implied_sorts(a, [o for o in L.items if o is not it]):
                del L.items[i]
                return True
            if isinstance(a, Var):
                for o in L.items:
                    if o is not it and isinstance(o, App) and o.head in CODES and o.head[0] != "σ":
                        if any(sl == it.head and x is a for sl, x in zip(CODES[o.head][0], o.args)):
                            del L.items[i]
                            return True
    return False


def p_count(msg):
    """N3: # ω v (∈ v S ∧ ν Q) = k  ->  # ω v (∈ v S ∧ Q) = n−k, если в рестрикторе θ-множества S есть = # S n."""
    occ, lca = analyze(msg)
    for L in all_lists(msg):
        for i, it in enumerate(L.items):
            if not (isinstance(it, App) and it.head in ("=", "<", ">", "≤", "≥", "~")
                    and all(isinstance(x, Num) for x in it.args[1:])):
                continue
            c = it.args[0]
            if not (isinstance(c, App) and c.head == "#" and isinstance(c.args[0], App) and c.args[0].head == "ω"):
                continue
            v, R = c.args[0].args
            if len(R.items) != 2:
                continue
            mem = [y for y in R.items if isinstance(y, App) and y.head == "∈" and y.args[0] is v
                   and isinstance(y.args[1], Var) and y.args[1].kind == "the"]
            neg = [y for y in R.items if isinstance(y, App) and y.head == "ν"]
            if len(mem) != 1 or len(neg) != 1:
                continue
            S = mem[0].args[1]
            ns = [y.args[1].val for y in S.restr.items if isinstance(y, App) and y.head == "="
                  and eq(y.args[0], App("#", [S])) and isinstance(y.args[1], Num)]
            inner = neg[0].args[0]
            if not ns or bound_here(inner, lca, msg):
                continue
            move_binders(msg, inner, R)
            R.items = [mem[0]] + inner.items
            k = [x.val for x in it.args[1:]]
            n = ns[0]
            L.items[i] = (App("~", [c, Num(n - k[1]), Num(n - k[0])]) if it.head == "~"
                          else App(MIRROR[it.head], [c, Num(n - k[0])]))
            return True
    return False


def subst(msg, old, new):
    for n in list(iter_nodes(msg.clauses)):
        seq = n.items if isinstance(n, Lst) else n.args if isinstance(n, App) else None
        if seq is not None:
            for j, x in enumerate(seq):
                if x is old:
                    seq[j] = new
        if isinstance(n, Clause):
            if n.val is old:
                n.val = new
            if n.r is old:
                n.r = new


def p_theta(msg):
    occ, lca = analyze(msg)
    r = Renderer(msg, occ, lca)
    seen = {}
    for v in all_vars(msg):
        if v.kind != "the":
            continue
        k = r.mrender(v.restr, v)
        if k in seen and seen[k] is not v:
            subst(msg, v, seen[k])
            return True
        seen[k] = v
    return False


def free_ids(it, lca):
    """id переменных, свободных в узле it (θ — всегда свободна: сравнивается по идентичности)."""
    nodes = list(iter_nodes([it]))
    inside = {id(n) for n in nodes}
    binds = {id(n.args[0]) for n in nodes if isinstance(n, App) and n.head in BINDERS}
    return {id(n) for n in nodes if isinstance(n, Var) and (  # val — значение, подставленное судьёй (holds.key)
        n.kind in ("the", "val") or (n.kind == "ex" and id(n.binder or lca.get(n)) not in inside)  # область: ε, иначе LCA
        or (n.kind in ("all", "agg") and id(n) not in binds))}


def local_ex(L, occ, lca, msg, vs=None):
    """id переменных ∃ с областью L, все вхождения которых — в одном конъюнкте L. При сравнении конъюнктов они
    связаны в своём конъюнкте, а не свободны: ∃x F(x) ∧ ∃y F(y) ≡ ∃x F(x)."""
    out = set()
    for v in bound_here(L, lca, msg, vs):
        its = {id(p[k + 1]) for p in occ[v] for k, n in enumerate(p[:-1]) if n is L}
        if len(its) == 1:
            out.add(id(v))
    return out


def akey(msg, occ, lca, it, local=frozenset()):
    """Быстрый ключ: маска связанных переменных (?), свободные — по идентичности. Равный ключ — ещё не
    α-эквивалентность (маска теряет, какая связанная где), её проверяет same()."""
    if not isinstance(it, App):
        return id(it)
    k = Keyer(msg, occ, lca)
    k.free = free_ids(it, lca) - local
    return k.mrender(it)


def alpha(a, b, free, m, local=frozenset()):
    """Отображение связанных переменных a -> b (биекция), при котором a и b совпадают; None — нет.
    Свободные — только тождественно; local (∃ конъюнкта, см. local_ex) — только между собой; конъюнкции —
    с точностью до порядка (перебор)."""
    if isinstance(a, Var) or isinstance(b, Var):
        if not (isinstance(a, Var) and isinstance(b, Var)):
            return None
        if id(a) in free or id(b) in free:
            return m if a is b else None
        if id(a) in m:
            return m if m[id(a)] is b else None
        if a.kind != b.kind or (id(a) in local) != (id(b) in local) or any(x is b for x in m.values()):
            return None
        return {**m, id(a): b}
    if type(a) is not type(b):
        return None
    if isinstance(a, App):
        if a.head != b.head or len(a.args) != len(b.args):
            return None
        orders = [b.args, b.args[::-1]] if a.head in ("=", "×") else [b.args]  # = и × симметричны
        for bargs in orders:
            m2 = m
            for x, y in zip(a.args, bargs):
                m2 = alpha(x, y, free, m2, local)
                if m2 is None:
                    break
            else:
                return m2
        return None
    if isinstance(a, Lst):
        return match(a.items, b.items, free, m, local) if len(a.items) == len(b.items) else None
    return m if eq(a, b) else None


def match(xs, ys, free, m, local=frozenset()):
    if not xs:
        return m
    for j, y in enumerate(ys):
        m2 = alpha(xs[0], y, free, m, local)
        if m2 is not None and (r := match(xs[1:], ys[:j] + ys[j + 1:], free, m2, local)) is not None:
            return r
    return None


def same(lca, a, b, ka=None, kb=None, local=frozenset()):
    """a и b α-эквивалентны (ka, kb — их akey, если уже посчитаны: неравные ключи отсекают перебор)."""
    if a is b or eq(a, b):
        return True
    if ka is not None and ka != kb:
        return False
    return alpha(a, b, (free_ids(a, lca) | free_ids(b, lca)) - local, {}, local) is not None


def p_dedupe(msg):
    """Повтор конъюнкта удаляется; равенство — с точностью до имён связанных внутри него переменных, включая ∃
    конъюнкции, живущие только в нём (local_ex)."""
    occ, lca = analyze(msg)
    vs = all_vars(msg)
    for L in all_lists(msg):
        loc = local_ex(L, occ, lca, msg, vs)
        ks = [akey(msg, occ, lca, it, loc) for it in L.items]
        keep = []
        for i in range(len(ks)):
            if not any(same(lca, L.items[i], L.items[j], ks[i], ks[j], loc) for j in keep):
                keep.append(i)
        if len(keep) < len(ks):
            L.items = [L.items[i] for i in keep]
            return True
    return False


def p_clauses(msg):
    for act in (None, "!"):
        cs = [c for c in msg.clauses if c.act == act and c.body is not None]
        if len(cs) > 1:
            for c in cs[1:]:
                move_binders(msg, c.body, cs[0].body)
                cs[0].body.items += c.body.items
                msg.clauses.remove(c)
            return True
    occ, lca = analyze(msg)
    for c in msg.clauses:  # ? = T x  ->  ? T
        if c.act == "?" and c.body is not None and len(c.body.items) == 1:
            it = c.body.items[0]
            if isinstance(it, App) and it.head == "=":
                for j in (0, 1):
                    v, T = it.args[j], it.args[1 - j]
                    if (isinstance(v, Var) and v.kind == "ex" and len(occ.get(v, [])) == 1
                            and not any(isinstance(y, Var) and y.binder is c.body for y in iter_nodes([T]))):
                        c.val, c.body = T, None  # у ∃ из T области в «? T» нет — тогда остаётся «? = T x»
                        return True
    return False


def p_time(msg):
    """Явная граница, совпадающая с умолчанием времени атома события x той же конъюнкции, удаляется:
    past (конец < t0) — < или ≤ (χ114 x | x) t0; future (t0 ≤ конец ≤ horizon) — ≥ χ114 x t0. Конец строго до t0
    в поручении (окно [t0; horizon] пусто) — отказ «пустой интервал»; ≤ t0 — конец ровно в t0, допустимо. Обратное
    (≥ χ114 x t0 в утверждении) — ложь, остаётся: ν < ≡ ≥ по моментам, пары канона на это опираются."""
    ctx = {id(n): c for n, _, c in time_ctx(msg)}
    for L in all_lists(msg):
        for i, it in enumerate(L.items):
            if not (isinstance(it, App) and it.head in ("<", "≤", "≥") and isinstance(it.args[1], Name)
                    and it.args[1].text == "t0"):
                continue
            x = it.args[0]
            end = isinstance(x, App) and x.head == "χ114"
            x = x.args[0] if end else x
            if not isinstance(x, Var) or (it.head == "≥" and not end):  # ≥ x t0 — о начале x, не о конце
                continue
            want = "future" if it.head == "≥" else "past"
            have = {ctx.get(id(o)) for o in L.items if isinstance(o, App) and o.head[0] == "φ" and o.head in CODES
                    and o.args[0] is x}
            if want in have:
                del L.items[i]
                return True
            if it.head == "<" and "future" in have:
                raise LangError(f"пустой интервал: конец события {x.name or '_'} до t0 в поручении")
    return False


def p_compr(msg):
    """{v | ∈ v ω y R} = {y | R}: рестриктор ω ++ : >> из одного ∈ v ω y R заменяется на R[y:=v]."""
    for n in iter_nodes(msg.clauses):
        if not (isinstance(n, App) and n.head in ("ω", "++", ":", ">>")):
            continue
        v, R = n.args[0], n.args[1]
        it = R.items[0] if len(R.items) == 1 else None
        if isinstance(it, App) and it.head == "∈" and it.args[0] is v and isinstance(it.args[1], App) \
                and it.args[1].head == "ω" and not any(x is v for x in iter_nodes([it.args[1]])):
            y, R2 = it.args[1].args
            subst(msg, y, v)
            move_binders(msg, R, R2)
            R2.owner = R.owner
            n.args[1] = R2
            return True
    return False


def p_eqvar(msg):
    """∃x (= x y ∧ F) -> F[x:=y]: x — переменная ∃ ровно этой конъюнкции, y — другая переменная, не θ."""
    occ, lca = analyze(msg)
    for L in all_lists(msg):
        if len(L.items) < 2:
            continue
        E = bound_here(L, lca, msg)
        for i, it in enumerate(L.items):
            if isinstance(it, App) and it.head == "=":
                for x, y in (it.args, it.args[::-1]):
                    if (any(x is e for e in E) and isinstance(y, Var) and y is not x and y.kind != "the"
                            and (len(occ[y]) > 1 or y.kind == "val")):  # y встречается и вне = (иначе пропало бы «∃ y»)
                        del L.items[i]
                        subst(msg, x, y)
                        return True
    return False


def fold_derived(msg):
    """N4b: ^ ω v (φ387 v _ x) -> χ231 x."""
    occ, _ = analyze(msg)

    def match(a):
        if not (isinstance(a, App) and a.head == "^" and isinstance(a.args[0], App) and a.args[0].head == "ω"):
            return None
        v, R = a.args[0].args
        if len(R.items) != 1 or not isinstance(R.items[0], App) or R.items[0].head != "φ387":
            return None
        e, u, x = R.items[0].args
        if e is not v or not isinstance(u, Var) or u.kind != "ex" or len(occ.get(u, [])) != 1:
            return None
        if any(n is v for n in iter_nodes([x])):
            return None
        if isinstance(x, Var) and x.kind == "ex" and len(occ.get(x, [])) == 1:
            return None  # χ231 _ при разборе раскрывается с ∃ внутри ω — область сменилась бы
        return App("χ231", [x])

    for n in list(iter_nodes(msg.clauses)):
        if isinstance(n, App):
            for j, a in enumerate(n.args):
                f = match(a)
                if f is not None:
                    n.args[j] = f
        if isinstance(n, Clause) and match(n.val) is not None:
            n.val = match(n.val)


# p_ground после p_neg (как p_sorts): α x (⊤) B с x не в B сначала становится ν∃ — там ⊤ поглощается, а не отказ;
# иначе α-форма и ν∃-форма одной подформулы (ключ оракула) расходились бы
PASSES = [p_flatten, p_enum, p_neg, p_ground, p_terms, p_span, p_lambda, p_cmp, p_ilit, p_sorts, p_count, p_theta, p_dedupe, p_clauses, p_time,
          p_compr, p_eqvar]


def normalize(msg):
    _, lca = analyze(msg)
    for v, L in lca.items():  # область каждой неявной ∃ закрепляется по разбору: правила, удаляющие или
        if v.binder is None:  # переставляющие узлы, больше не сдвигают её LCA (под ν, в рестриктор); сменить
            v.binder = L      # область может только явная правка binder (move_binders, p_neg)
    for _ in range(1000):
        if not any(p(msg) for p in PASSES):
            break
    else:
        raise LangError("нормализатор не сошёлся")
    check_orders(msg)  # допустимость — по канону: функция смысла, а не записи
    check_kinds(msg)
    fold_derived(msg)
    order(msg)
    return msg


# ---------------------------------------------------------------- рендер, порядок, имена
# λ — после τ: операторы времени β τ λ рядом; существующие каноны (без λ) не меняются
RANK = {"π": 4, "μ": 5, "η": 6, "γ": 7, "ψ": 8, "ξ": 9, "δ": 10, "β": 11, "τ": 12, "λ": 13, "ν": 15, "α": 16,
        "→": 17, "κ": 3}
ACTRANK = {None: 0, "$": 1, "%": 2, "&": 3, "!": 4, "?": 5}


def rank(it):
    if not isinstance(it, App):
        return (18, 0)
    h = it.head
    if h in RELS:
        return (14, RELS.index(h))
    if h in CODES:
        return ("σφχκ".index(h[0]), 0)
    return (RANK[h], 0)


def fmt(d):
    s = format(Decimal(d).normalize(), "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if s.startswith("0."):
        s = s[1:]
    elif s.startswith("-0."):
        s = "-" + s[2:]
    return "0" if s in ("-0", "") else s


def qname(t):
    try:
        if classify(t) == ("name", t):
            return t
    except LangError:
        pass
    return f'"{t}"'


def tok_is_term(t, mask):
    if mask and (t.startswith("?") or t == "§"):
        return True
    if t.startswith('"'):
        return True
    if t in ("(", ")"):
        return False
    try:
        return is_term_start(classify(t))
    except LangError:
        return False


def join(toks):
    s = ""
    for t in toks:
        s = t if not s else s + t if (t == ")" or s.endswith("(")) else s + " " + t
    return s


class Renderer:
    def __init__(self, msg, occ, lca):
        self.msg, self.occ, self.lca = msg, occ, lca
        self.cnt = {v: len(p) for v, p in occ.items()}
        self.tocc = {v: sum(1 for p in occ[v] if p[0] is not v.restr) for v in occ if v.kind == "the"}
        self.eps = {}
        for v in occ:
            if v.kind == "ex" and v.binder is not None and lca.get(v) is not v.binder:
                self.eps.setdefault(id(v.binder), []).append(v)
        self.cache, self.names, self.printed = {}, {}, set()

    def nm(self, v):
        if v not in self.names:
            if len(self.names) >= len(VARS):
                raise LangError(f"больше {len(VARS)} переменных в сообщении")
            self.names[v] = VARS[len(self.names)]
        return self.names[v]

    def mrender(self, node, selfv=None, stack=()):
        k = (id(node), id(selfv), tuple(id(x) for x in stack))
        if k not in self.cache:
            if isinstance(node, Lst):
                t = self.lst(node, True, selfv, stack)
            elif isinstance(node, App):
                t = self.app(node, True, selfv, stack)
            elif isinstance(node, Clause):
                t = self.clause(node, True)
            else:
                t = self.term(node, True, selfv, stack)
            self.cache[k] = " ".join(self.post(t, True))
        return self.cache[k]

    def itemkey(self, it, selfv=None, stack=()):
        return rank(it) + (self.mrender(it, selfv, stack),)

    def clausekey(self, c):
        return (ACTRANK[c.act], self.mrender(c))

    def post(self, toks, mask):
        out = []
        for i, t in enumerate(toks):
            if isinstance(t, tuple):
                nxt = next((x for x in toks[i + 1:] if not isinstance(x, tuple)), None)
                if nxt is not None and tok_is_term(nxt, mask):
                    out.append(self.tok(t[1], mask))
            else:
                out.append(t)
        return out

    def blank(self, v):
        """∃ с одним вхождением печатается _."""
        return v.kind == "ex" and self.cnt.get(v, 0) == 1 and (v.binder is None or self.lca.get(v) is v.binder)

    def mtok(self, v):
        return "?"

    def tok(self, v, mask):
        return self.mtok(v) if mask else self.nm(v)

    def is_sort_on(self, it, v):
        return isinstance(it, App) and it.head[0] == "σ" and it.args[0] is v

    def var(self, v, mask, selfv, stack):
        if v.kind == "val":  # значение судьи: печатается меткой
            return [qname(v.name)]
        if v.kind == "the":
            if mask:
                if v is selfv:
                    return ["§"]
                if v in stack:
                    return ["?"]
                return self.theta(v, mask, selfv, stack + (v,))
            if v in self.printed:
                return [self.nm(v)]
            self.printed.add(v)
            return self.theta(v, mask, selfv, stack)
        if self.blank(v):
            return ["_"]
        return [self.tok(v, mask)]

    def theta(self, v, mask, selfv, stack):
        R = v.restr
        if (self.tocc.get(v, 0) <= 1 and len(R.items) == 1 and self.is_sort_on(R.items[0], v)
                and self.cnt.get(v, 0) - self.tocc.get(v, 0) == 1):
            return ["θ", R.items[0].head]
        return ["θ", self.tok(v, mask)] + self.restr(R, v, mask, selfv, stack)

    def restr(self, R, v, mask, selfv, stack):
        if id(R) not in self.eps and len(R.items) == 1 and self.is_sort_on(R.items[0], v):
            return [R.items[0].head, ("SHORT", v)]
        return self.farg(R, mask, selfv, stack)

    def farg(self, L, mask, selfv, stack):
        t = self.lst(L, mask, selfv, stack)
        need = (len(L.items) != 1 or id(L) in self.eps or isinstance(L.items[0], Lst)
                or (isinstance(L.items[0], App) and L.items[0].head in RULES))
        return ["("] + t + [")"] if need else t

    def lst(self, L, mask, selfv, stack):
        items = sorted(L.items, key=lambda it: self.itemkey(it, selfv, stack)) if mask else L.items
        out = []
        for v in self.eps.get(id(L), []):
            out += ["ε", self.tok(v, mask)]
        for i, it in enumerate(items):
            if isinstance(it, Lst):
                t = ["("] + self.lst(it, mask, selfv, stack) + [")"]
            else:
                t = self.app(it, mask, selfv, stack)
                if it.head in RULES and i < len(items) - 1:
                    t = ["("] + t + [")"]
            out += t
        return out

    def term(self, x, mask, selfv, stack):
        if isinstance(x, Var):
            return self.var(x, mask, selfv, stack)
        if isinstance(x, Name):
            return [x.text if isinstance(x, Kind) else qname(x.text)]
        if isinstance(x, Num):
            return [fmt(x.val)]
        if isinstance(x, ILit):
            return [x.rel + fmt(x.a) + ("," + fmt(x.b) if x.b is not None else "")]
        if isinstance(x, At):
            return ["@"]
        return self.app(x, mask, selfv, stack)

    def app(self, n, mask, selfv, stack):
        h, a = n.head, n.args
        T = lambda x: self.term(x, mask, selfv, stack)  # noqa: E731
        bv = lambda v: [self.tok(v, mask)]  # noqa: E731
        if h in BINDERS:
            out = [h] + bv(a[0]) + self.restr(a[1], a[0], mask, selfv, stack)
            if h in ("α", "→"):
                return out + self.lst(a[2], mask, selfv, stack)
            if h == ":":
                return out + self.farg(a[2], mask, selfv, stack)
            return out + (T(a[2]) if len(a) > 2 else [])
        if mask and (h == "×" or (h == "=" and is_const(a[0]) == is_const(a[1]))):  # обе константы или обе нет
            a = sorted(a, key=lambda x: self.mrender(x, selfv, stack))
        out = [h]
        for x in a:
            out += self.farg(x, mask, selfv, stack) if isinstance(x, Lst) else T(x)
        return out

    def clause(self, c, mask):
        out = [] if c.act is None else [c.act]
        T = lambda x: self.term(x, mask, None, ())  # noqa: E731
        if c.r is not None:
            out += T(c.r)
        if c.val is not None:
            out += T(c.val)
        elif c.alts:
            for i, al in enumerate(c.alts):
                out += (["|"] if i else []) + self.lst(al, mask, None, ())
        elif c.body is not None:
            out += self.lst(c.body, mask, None, ())
        return out

    def render(self):
        self.names, self.printed = {}, set()
        return " ; ".join(join(self.post(self.clause(c, False), False)) for c in self.msg.clauses)


class Keyer(Renderer):
    """Рендер-ключ: свободные переменные (self.free) — по идентичности, связанные внутри — масками."""

    def var(self, v, mask, selfv, stack):
        return [f"#{id(v)}"] if id(v) in self.free else super().var(v, mask, selfv, stack)


class Colorer(Renderer):
    """Маска, в которой переменная печатается своим цветом (?N), а не ?."""

    def __init__(self, msg, occ, lca, color):
        super().__init__(msg, occ, lca)
        self.color = color

    def mtok(self, v):
        return self.color.get(v, "?")

    def whole(self):
        return tuple(sorted(self.clausekey(c) for c in self.msg.clauses))


def colored_order(msg, occ, lca, sort_all):
    """Ничьи сверх потолка перебора — поиск «индивидуализация — уточнение» (как в nauty). Цвет имени уточняется
    по контексту во всём сообщении (Вейсфейлер–Леман); первый класс из нескольких имён ветвится по всем его
    членам, рекурсивно; из листьев берётся минимальная строка. Отсечение — только по доказанным автоморфизмам:
    два листа с одной строкой дают автоморфизм (имя -> имя); ветвь v пропускается, если её переводит в уже
    пройденную ветвь u автоморфизм, неподвижный на уже индивидуализированных именах."""
    r0 = Renderer(msg, occ, lca)
    leaves, autos = {}, []

    def refine(color):
        while True:
            ctx = {v: (color[v], Colorer(msg, occ, lca, {**color, v: "?*"}).whole()) for v in color}
            rk = {k: i for i, k in enumerate(sorted(set(ctx.values())))}
            new = {v: f"?{rk[ctx[v]]}" for v in color}
            if len(set(new.values())) == len(set(color.values())):
                return new
            color = new

    def orbit(u, fixed):
        gens = [g for g in autos if all(g.get(p, p) is p for p in fixed)]
        seen, todo = {u}, [u]
        while todo:
            x = todo.pop()
            for g in gens:
                y = g.get(x, x)
                if y not in seen:
                    seen.add(y)
                    todo.append(y)
        return seen

    def search(color, fixed):
        cls = {}
        for v, c in color.items():
            cls.setdefault(c, []).append(v)
        multi = sorted(c for c, vs in cls.items() if len(vs) > 1)
        if not multi:
            sort_all(Colorer(msg, occ, lca, color))
            rr = Renderer(msg, *analyze(msg))  # свежий: порядок ε (и имена) — по текущему порядку узлов
            s = rr.render()
            lab = dict(rr.names)  # имя переменной -> буква
            if s in leaves:  # та же строка — автоморфизм: переменная листа 1 -> переменная листа 2 с той же буквой
                inv = {b: v for v, b in lab.items()}
                autos.append({v: inv[b] for v, b in leaves[s].items()})
            else:
                leaves[s] = lab
            return s, color
        best, done = None, []
        for v in cls[multi[0]]:
            if any(v in orbit(u, fixed) for u in done):
                continue
            res = search(refine({**color, v: multi[0] + "*"}), fixed + [v])
            if best is None or res[0] < best[0]:
                best = res
            done.append(v)
        return best

    color = refine({v: "?" for v in occ if v.kind in ("ex", "all", "agg") and not r0.blank(v)})
    sort_all(Colorer(msg, occ, lca, search(color, [])[1]))


def order(msg):
    """N5: сортировка по (ранг, строка с масками); ничьи — перебор, берётся минимальная строка."""
    occ, lca = analyze(msg)
    r = Renderer(msg, occ, lca)
    groups = []

    def sort_seq(seq, keyf):
        keys = [keyf(x) for x in seq]
        idx = sorted(range(len(seq)), key=lambda i: keys[i])
        seq[:] = [seq[i] for i in idx]
        ks = [keys[i] for i in idx]
        i = 0
        while i < len(seq):
            j = i
            while j + 1 < len(seq) and ks[j + 1] == ks[i]:
                j += 1
            if j > i:
                groups.append((seq, i, j + 1))
            i = j + 1

    def sort_all(rr):
        for L in all_lists(msg):
            sort_seq(L.items, rr.itemkey)
        for n in iter_nodes(msg.clauses):
            if isinstance(n, App) and (n.head == "×" or (n.head == "=" and is_const(n.args[0]) == is_const(n.args[1]))):
                sort_seq(n.args, rr.mrender)
        for c in msg.clauses:
            if c.alts:
                sort_seq(c.alts, rr.mrender)
        sort_seq(msg.clauses, rr.clausekey)

    sort_all(r)
    if not groups:
        return
    if math.prod(math.factorial(b - a) for _, a, b in groups) > 5000:  # потолок перебора
        colored_order(msg, occ, lca, sort_all)
        return
    base = [list(seq[a:b]) for seq, a, b in groups]
    perms = [list(itertools.permutations(range(b - a))) for seq, a, b in groups]
    best = None
    for combo in itertools.product(*perms):
        for (seq, a, b), orig, pm in zip(groups, base, combo):
            seq[a:b] = [orig[k] for k in pm]
        s = render(msg)  # свежий рендер, как итоговый: порядок ε зависит от перестановки
        if best is None or s < best[0]:
            best = (s, combo)
    for (seq, a, b), orig, pm in zip(groups, base, best[1]):
        seq[a:b] = [orig[k] for k in pm]


def render(msg):
    occ, lca = analyze(msg)
    return Renderer(msg, occ, lca).render()


def canon(s, names=None):
    return render(normalize(parse(s, names)))


# ---------------------------------------------------------------- служебное для проверок
# Умолчание времени событий по позиции — единственный источник (читают time_ctx, holds, генератор спеки).
# past: конец < t0; future: конец в окне [t0; horizon]; none: без умолчания; inherit: как у объемлющей позиции.
# Событие «внутри окна», если в окне лежит его конец. «До момента» — строго <.
TIME_DEFAULTS = {
    "assert": "past", "?": "past", "%": "past", "&": "past", "θ-restrictor": "past",
    "!": "future", "$": "future", "?alt": "future", "μ-arg": "future", "η-arg": "future",
    "→-trigger": "inherit",  # срабатывания x: контекст акта — future под ! и $, иначе past
    "→-body": "none",  # тело K: без умолчания; окно [end(x); start(следующего x)) накладывает сама → (holds.fits)
    "γ-arg": "none", "ψ-arg": "none", "κ114-arg": "none",
    "β": "inherit", "α-body": "inherit", "ω-body": "inherit", "++-body": "inherit", ":-body": "inherit",
    ">>-body": "inherit", "π": "inherit", "κ": "inherit", "δ": "inherit", "ν": "inherit",
    "λ-body": "inherit",  # λ T F: значения функций и состояния в F — в момент T; время событий не меняется
    # значение функции — в момент объемлющего контекста: t0; в месте события — его начало; в β — момент β;
    # в λ — момент T (на интервале — каждый его момент)
    "fn-value": "inherit",
}


def tpos(node, ch):
    """Позиция подформулы ch оператора node — ключ TIME_DEFAULTS."""
    h = node.head
    if h == "→":
        return "→-trigger" if ch is node.args[1] else "→-body"
    if h in BINDERS or h == "λ":
        return f"{h}-body"
    return f"{h}-arg" if h in ("μ", "η", "γ", "ψ") or h in CODES else h


def time_defaults(msg):
    """[(вид события или →, позиция, умолчание)] — умолчание past | future | none."""
    return [(n.head, pos, ctx) for n, pos, ctx in time_ctx(msg)]


def time_ctx(msg, heads=()):
    """[(узел-атом φ или правило →, ближайшая позиция, умолчание)] — единственное место вывода умолчания
    (его читает holds). Для → — умолчание его срабатываний x (позиция →-trigger). heads — ещё операторы,
    для которых нужна их собственная позиция (holds: контекст узла-оракула)."""
    res, seen = [], set()

    def go(node, pos, ctx):
        if isinstance(node, Var):
            if node.kind == "the" and id(node) not in seen:
                seen.add(id(node))
                go(node.restr, "θ-restrictor", TIME_DEFAULTS["θ-restrictor"])
            return
        if isinstance(node, App) and ((node.head[0] == "φ" and node.head in CODES) or node.head in heads):
            res.append((node, pos, ctx))
        if isinstance(node, App) and node.head == "→":
            d = TIME_DEFAULTS["→-trigger"]
            res.append((node, "→-trigger", ctx if d == "inherit" else d))
        for ch in children(node):
            if isinstance(node, App) and isinstance(ch, Lst):
                p = tpos(node, ch)
                d = TIME_DEFAULTS[p]
                go(ch, p, ctx if d == "inherit" else d)
            else:
                go(ch, pos, ctx)

    for c in msg.clauses:
        for a in c.alts or ():
            go(a, "?alt", TIME_DEFAULTS["?alt"])
        if not c.alts:
            p = c.act or "assert"
            go(c, p, TIME_DEFAULTS[p])
    return res


def ex_scopes(msg):
    """Имя переменной ∃ -> владелец её области (clause, γ, ν, α, …)."""
    occ, lca = analyze(msg)
    return {v.name: (v.binder or lca[v]).owner for v in lca if v.name}


class Wild(Renderer):
    """Генератор допустимых неканонических записей того же AST: перемешанный порядок, случайные имена,
    именованные вместо _, полные θ и рестрикторы, ν ν, лишние скобки, перевёрнутые сравнения."""

    def __init__(self, msg, rng):
        occ, lca = analyze(msg)
        super().__init__(msg, occ, lca)
        self.rng = rng
        self.pool = list(VARS)
        rng.shuffle(self.pool)
        need = {v for v in occ if not self.blank(v)} | {  # связка без вхождений (ω ц …) тоже печатается именем
            n.args[0] for n in iter_nodes(msg.clauses) if isinstance(n, App) and n.head in BINDERS}
        self.spare = len(VARS) - len(need)  # имена сверх обязательных — для _

    def nm(self, v):
        if v not in self.names:
            self.names[v] = self.pool[len(self.names)]
        return self.names[v]

    def var(self, v, mask, selfv, stack):
        if self.blank(v) and (v in self.names or (self.spare > 0 and self.rng.random() < .5)):
            if v not in self.names:
                self.spare -= 1
            return [self.nm(v)]
        return super().var(v, mask, selfv, stack)

    def theta(self, v, mask, selfv, stack):
        return ["θ", self.nm(v)] + self.farg(v.restr, mask, selfv, stack)

    def restr(self, R, v, mask, selfv, stack):
        return self.farg(R, mask, selfv, stack)

    def lst(self, L, mask, selfv, stack):
        q = [x for x in L.items if not (isinstance(x, App) and x.head in RULES)]
        tail = [x for x in L.items if isinstance(x, App) and x.head in RULES]
        self.rng.shuffle(q)
        seq = q + tail
        out = []
        for v in self.eps.get(id(L), []):
            out += ["ε", self.nm(v)]
        for i, it in enumerate(seq):
            if isinstance(it, Lst):  # группа в скобках: (α …) не последним
                out += ["("] + self.lst(it, mask, selfv, stack) + [")"]
                continue
            if (is_dual(it) and self.rng.random() < .3  # < a b как ν ≥ a b; ∃ этого списка ушла бы под ν
                    and not any(isinstance(v, Var) and v.kind == "ex" and (v.binder or self.lca.get(v)) is L
                                for v in iter_nodes([it]))):
                out += ["ν"] + self.app(App(DUAL[it.head], it.args), mask, selfv, stack)
                continue
            t = self.app(it, mask, selfv, stack)
            if it.head in RULES:
                if i < len(seq) - 1:
                    t = ["("] + t + [")"]
            elif isinstance(it, App) and str(it.head).startswith("κ"):
                pass  # второй аргумент δ — голый κ-атом по грамматике, не украшать
            else:
                x = self.rng.random()
                t = ["ν", "ν"] + t if x < .15 else ["("] + t + [")"] if x < .3 else t
            out += t
        return out

    def app(self, n, mask, selfv, stack):
        if n.head in MIRROR and self.rng.random() < .5:
            n = App(MIRROR[n.head], [n.args[1], n.args[0]])
        return super().app(n, mask, selfv, stack)

    def render(self):
        self.names, self.printed = {}, set()
        cl = list(self.msg.clauses)
        self.rng.shuffle(cl)
        return " ; ".join(join(self.post(self.clause(c, False), False)) for c in cl)


def wild(s, seed):
    import random
    return Wild(parse(s), random.Random(seed)).render()


def load_enc(path=DATA / "enc.txt"):
    out = {}
    for line in pathlib.Path(path).read_text().splitlines():
        m = re.match(r"^(M\d\d) \| (.+)$", line)
        if m:
            out[m[1]] = m[2]
    return out


# Пары «две записи одного смысла». Первая часть — заведомо неканоничная запись.
PAIRS = [
    # M08, итерация 2: ν∃ против ∀…ν с тавтологией
    ("ν (ε ж φ361 ж C main.py)", "α ж (φ361 ж C main.py) ν (= ж ж)"),
    # M15, итерация 2: ν∃(R ∧ ν∃) против α с явным ε
    ("ν (ε в σ361 в ν (ε ж χ404 ж в))", "α в σ361 ε ж χ404 ж в"),
    # M07: явные ε, другой порядок, раскрытое < через χ114/χ101, перевёрнутое
    ("ε ж ε д (φ387 д _ _ φ374 ж _ _ < χ114 ж χ101 д)", "φ374 л _ _ φ387 ц _ _ > χ101 ц χ114 л"),
    # M12 (Z1, Т3.5): «2 не отвечают» против «3 отвечают» и против обоих вместе
    ("= # ω в (χ358 в ∈ в θ д (σ215 д = # д 5)) 2", "= # ω ж (ν χ358 ж ∈ ж θ л (= # л 5 σ215 л)) 3"),
    ("= # ω в (χ358 в ∈ в θ д (σ215 д = # д 5)) 2",
     "= # ω в (χ358 в ∈ в θ д (σ215 д = # д 5)) 2 = # ω ж (ν χ358 ж ∈ ж θ л (σ215 л = # л 5)) 3"),
    # M22: θ-унификация двух одинаковых дескрипций
    ("π E >.5 χ156 θ σ257 π S ≤.5 χ156 θ σ257", "π S ~0,.5 χ156 θ ж σ257 π E >.5 χ156 ж"),
    # M11 (N4b): производный код против раскрытия
    ("α в (σ130 в χ257 в tests/) χ244 χ231 в", "α в (χ257 в tests/ σ130 в) χ244 ^ ω д φ387 д _ в"),
    # M35 (A1): явное ε в теле → избыточно; имена и скобки рестриктора
    ("! φ358 _ R T9 F → в φ101 в F T9 φ390 _ R S в", "! φ358 ц R T9 F → ж (φ101 ж F T9) ε л φ390 л R S ж"),
    # M03: константа слева, перевёрнутые сравнения
    ("φ316 в B д /src /dst τ в ζ -1 = # д 3 < χ462 в 1", "> 1 χ462 в = 3 # д φ316 в B д /src /dst τ в ζ -1"),
    # M10: объявление из заголовка, границы домена, две одинаковые θ σ114
    ("χ417 Иван θ в (σ404 в = χ446 в 0 ≤ χ459 в χ143 θ σ114 10 ≥ χ433 в .5 ~ χ420 в 345 15)",
     "σ387 Иван χ417 Иван θ в (~ χ420 в 345 15 ≥ χ433 в .5 ≤ χ433 в 1 σ404 в ≤ χ459 в χ143 θ σ114 10 "
     "≥ χ459 в χ143 θ σ114 0 = χ446 в 0)"),
    # M29: ? = T x -> ? T
    ("? χ332 θ σ185", "? = χ332 θ σ185 _"),
    # M36 (Т3.7): порядок альтернатив и утверждений
    ("η S φ299 _ S θ в σ260 η S φ303 _ S ; ? φ299 _ S в | φ303 _ S",
     "? φ303 _ S | φ299 _ S θ ж σ260 ж ; η S φ303 _ S η S φ299 _ S ж"),
    # M30: ν < -> ≥
    ("$ @ ≥ χ202 @ ζ 1", "$ @ ν < χ202 @ ζ 1"),
    # M21: точечный интервал доверия
    ("π S =.8 (φ127 в _ ξ в θ д φ404 д _)", "π S ~.8,.8 (ξ ж θ ц φ404 ц _ φ127 ж _)"),
    # M39: сорт, вынужденный сигнатурой χ361, удаляется
    ("φ286 _ B в χ361 в users", "φ286 _ B ж σ244 ж χ361 ж users"),
    # M04: другой порядок и имена
    ("φ156 в _ _ φ169 д в φ404 ж в ξ д ж", "ξ л ж φ169 л в φ404 ж в φ156 в _ _"),
    # M32: порядок счётчиков и конъюнктов
    ("& @ = # ω в (φ273 д S в χ488 д @) 2 = # ω ж (χ228 ж @ ν φ273 _ _ ж) 1",
     "& @ = # ω л (ν φ273 _ _ л χ228 л @) 1 = # ω ц (χ488 ш @ φ273 ш S ц) 2"),
    # M34: константа слева
    ("! ≤ ++ в φ260 в R _ χ303 в 10 ν φ257 _ R main", "! ν φ257 _ R main ≥ 10 ++ в φ260 в R _ χ303 в"),
    # M37: двойное отрицание
    ("φ329 _ A README", "ν ν φ329 _ A README"),
    # M27: сдвиг времени складывается
    ("! φ228 в R \"#42\" < χ114 в + ζ 0 64800", "! < χ114 в + + ζ 0 60000 4800 φ228 в R \"#42\""),
    # M24: лишние скобки
    ("δ χ169 θ в σ361 κ S = # ω д (φ215 д в τ д χ172 χ169 в) 2",
     "δ χ169 θ в σ361 (κ S (= # ω д (τ д χ172 χ169 в φ215 д в) 2))"),
    # M16: полная форма θ-рестриктора
    ("= >> в (σ332 в χ257 в θ σ169) χ260 χ390 в data.bin", "= >> в (χ257 в θ ж σ169 ж σ332 в) χ260 χ390 в data.bin"),
    # M33: ~ из двух сравнений
    ("φ244 в _ θ σ198 = χ345 в 137 ~ χ462 в 270 330", "φ244 в _ θ σ198 ≥ χ462 в 270 ≤ χ462 в 330 = χ345 в 137"),
    # M25: константа слева внутри β и в теле →
    ("! → в β в > χ299 θ д σ361 д .9 = # ω ж φ185 ж R д 1",
     "! → ж β ж < .9 χ299 θ л σ361 л = 1 # ω ц (φ185 ц R л)"),
    # → в середине конъюнкции печатается последним; утверждение «всякий раз» — тот же знак
    ("! ν φ257 _ R main → в φ101 в F T9 φ390 _ R S в", "! (→ ж φ101 ж F T9 φ390 _ R S ж) ν φ257 _ R main"),
]

REJECT = [
    ("φ329 _ А README", "двойник"),             # кириллическая А вместо латинской
    ("φ329 _ A REАDME", "смешение"),            # смешение письменностей в одном токене
    ("= x260 χ390 config.yaml 0", "двойник кода"),  # латинская x вместо χ: двойник кода, с позицией
    ("v φ361 _ C main.py", "формул"),           # латинская v вместо ν
    ("φ417 _ A README", "неизвестный код"),     # действительный номер, но кода нет
    ("φ328 _ A README", "контрольн"),           # неверная контрольная цифра
    ("φ32 _ A README", "3 цифры"),              # потеря цифры (Т3.2)
    ("φ3290 _ A README", "3 цифры"),            # вставка цифры (Т3.2)
    ("φ329 _ A notes.txt", "не объявлено"),      # литерал без сорта
    ("φ332 _ A log.txt", "месте вида b"),       # имя файла там, где нужно содержимое
    ("χ404 T3 parse", "не допускается"),        # задача на месте ответственного
    ("φ329 _ A", "конец"),                      # синтаксис: не хватает аргумента
    ("(φ329 _ A README", "конец"),              # синтаксис: незакрытая скобка
    ("φ329 г A README", "кириллица"),           # г — двойник γ, не переменная
    ("α в σ361 χ404 _ в α в σ130 χ244 в", "повторно"),  # имя переменной переиспользовано
    ("φ244 в _ θ σ198 = χ462 в 5 < χ462 в 3", "пустой"),  # несовместные сравнения
    ("π S >1 χ156 θ σ257", "пустой"),            # пустой интервал доверия
    ("δ χ130 θ σ101 φ143 _ A θ σ101", "κ"),      # δ без κ-атома
    ("! α в φ101 в F T9 φ390 _ R S в", "через →"),  # условное поручение — только через →
    ("ν → в φ101 в F T9 φ390 _ R S в", "аргумента"),  # → в позиции аргумента: нужны скобки
]

M20_SHARED = "γ (φ130 в _ θ д σ156 = # χ185 в 0) ν γ (φ130 в _ д φ404 _ в)"

def selfcheck() -> int:
    """Самопроверка прототипа; возвращает число пройденных assert'ов."""
    N = [0]

    def ok(cond, label):
        assert cond, label
        N[0] += 1

    enc = load_enc()
    ok(len(enc) == 40, f"в enc.txt {len(enc)} строк, нужно 40")
    for mid, x in sorted(enc.items()):
        c = canon(x)
        ok(c == x, f"{mid}: не канонична\n  enc:   {x}\n  canon: {c}")
        ok(canon(c) == c, f"{mid}: не идемпотентна")
        for seed in range(6):  # механическая проверка сходимости N0–N5 на вариантах
            w = wild(x, seed)
            cw = canon(w)
            ok(cw == x, f"{mid} seed {seed}: вариант не склеился\n  var:   {w}\n  canon: {cw}\n  enc:   {x}")
            ok(canon(cw) == cw, f"{mid} seed {seed}: не идемпотентна")
    for a, b in PAIRS:
        ca, cb = canon(a), canon(b)
        ok(ca == cb, f"пара не склеилась:\n  {a}\n  -> {ca}\n  {b}\n  -> {cb}")
        ok(canon(ca) == ca, f"не идемпотентна: {ca}")
    ok(canon(PAIRS[3][0]) == enc["M12"], "M12 2/3 совпадает с enc")
    for s, why in REJECT:
        try:
            canon(s)
        except LangError as e:
            ok(why in str(e), f"отказ по другой причине: {s!r}: {e}")
        else:
            ok(False, f"не отвергнуто: {s!r}")
    # Т3.2: никакие два действительных номера не отличаются одной заменой; вставка/потеря меняет длину
    valid = [f"{n}" for n in range(100, 1000) if check_ok(f"{n}")]
    ok(all(sum(x != y for x, y in zip(a, b)) >= 2 for a, b in itertools.combinations(valid, 2)), "замена цифры")
    ok(not any((i < len(a) and check_ok(a[:i] + a[i + 1:])) or check_ok(a[:i] + d + a[i:])
               for a in valid for i in range(len(a) + 1) for d in "0123456789"), "вставка/потеря цифры")
    # Т3.1: в M20 два независимых ∃ внутри γ; одинаковое имя даёт общую переменную и другой смысл
    ok(ex_scopes(parse(enc["M20"])) == {"в": "γ", "ж": "γ"}, "M20: области ∃")
    ok(ex_scopes(parse(M20_SHARED)) == {"в": "clause"}, "M20 с общим именем: ∃ на уровне клаузы")
    ok(canon(M20_SHARED) != enc["M20"], "M20 с общим именем — другой смысл")
    # Z4: события поручения — после t0; утверждения — до t0; внутри γ — без умолчания
    ok(sorted(time_defaults(parse(enc["M35"]))) == [("φ101", "→-trigger", "future"), ("φ358", "!", "future"),
       ("φ390", "→-body", "none"), ("→", "→-trigger", "future")], "M35: срабатывания — будущее, тело — окно →")
    ok(all(c == "future" for *_, c in time_defaults(parse(enc["M34"]))), "M34: будущее")
    ok(time_defaults(parse(enc["M08"])) == [("φ361", "ν", "past")], "M08: прошлое")
    ok({c for *_, c in time_defaults(parse(enc["M20"]))} == {"none"}, "M20: без умолчания")
    # заголовок: двойники имён
    for bad in ("σ358 C С", "σ358 v"):
        try:
            load_header(bad)
        except LangError:
            ok(True, "")
        else:
            ok(False, f"заголовок не отвергнут: {bad}")
    return N[0]


if __name__ == "__main__":
    print(f"OK: {selfcheck()} asserts")

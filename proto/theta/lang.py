"""ТЭТА: парсер, нормализатор и рендер прототипа. Только stdlib.

parse(s) -> AST (недопустимое — LangError с причиной); normalize(ast) -> AST; render(ast) -> str;
canon(s) = render(normalize(parse(s))). Спецификация: notes/artifacts/proto-theta.md.
"""
import itertools, pathlib, re, sys
from decimal import Decimal

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from dictionary import CODES, SORTS, BUILTIN_NAMES, check_ok, parse_header  # noqa: E402

HERE = pathlib.Path(__file__).parent


class LangError(ValueError):
    pass


# ---------------------------------------------------------------- лексика
OPS = set("αβγδεζηθκμνξπτψω")
GREEK = OPS | set("σφχ")
VARS = "бджлцшщыэюя"
RELS = ["=", "<", ">", "≤", "≥", "~", "∈"]
SVC = {"!", "?", "$", "%", "&", "@", "#", "+", "++", ":", ">>", "^", "×", "*", ";", "|"}
CYR = set("АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя")
WL = {chr(c) for c in range(0x20, 0x7F)} | GREEK | CYR | set("≤≥∈×")
NUM = r"(?:\d+(?:\.\d+)?|\.\d+)"
NUM_RE = re.compile(rf"^-?{NUM}$")
ILIT_RE = re.compile(rf"^(=|<|>|≤|≥)({NUM})$|^~({NUM}),({NUM})$")
CODE_RE = re.compile(r"^([σφχκ])(\d+)$")
LAT_RE = re.compile(r"^[A-Za-z0-9._/\-]+$")
CYR_NAME_RE = re.compile(r"^[А-ЯЁ][А-ЯЁа-яё]*$")
# двойники (упрощённый скелет UTS #39 для используемого алфавита)
CONF = dict(zip("АВЕКМНОРСТХУаеорсухбзαγεηικμνορτχω", "ABEKMHOPCTXYaeopcyx63ayeniKuvoptxw"))


def skeleton(s):
    return "".join(CONF.get(c, c) for c in s)


CORE_SKEL = {skeleton(c) for c in OPS | set(VARS)}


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
        return ("name", t)
    raise LangError(f"неизвестный знак {t!r}")


def lex(s):
    for ch in s:
        if ch not in WL:
            raise LangError(f"недопустимый символ U+{ord(ch):04X} {ch!r}")
    toks, i, n = [], 0, len(s)
    while i < n:
        ch = s[i]
        if ch == " ":
            i += 1
        elif ch in "()":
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
                raise LangError(f"смешение письменностей в {body!r}")
            toks.append(("name", body))
            i = j + 1
        else:
            j = i
            while j < n and s[j] not in ' ()"':
                j += 1
            toks.append(classify(s[i:j]))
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
    __slots__ = ("clauses", "names")

    def __init__(self, clauses, names):
        self.clauses, self.names = clauses, names


BINDERS = {"α", "*", "ω", "++", ":", ">>"}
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
        _HEADER = load_header((HERE / "header.txt").read_text())
    return _HEADER


def load_header(text):
    names = parse_header(text)
    seen = {}
    for n in names:
        for c in n:
            if c not in WL:
                raise LangError(f"заголовок: недопустимый символ в {n!r}")
        k = skeleton(n)
        if k in CORE_SKEL:
            raise LangError(f"заголовок: имя {n!r} — двойник знака ядра")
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
            if (k, t) in (("op", "α"), ("svc", "*")):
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
        v = self.bind("all" if t == "α" else "agg")
        restr = self.restrictor(v, t)
        if t == "*":
            p = self.term("n")
            return App("*", [v, restr, p, self.items("*", stop)])
        return App("α", [v, restr, self.items("α", stop)])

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
            if t in ("α", "ε"):
                raise LangError(f"{t} в позиции аргумента: заключите в скобки")
            raise LangError(f"оператор {t} не начинает формулу")
        if k == "rel":
            n = 3 if t == "~" else 2
            return App(t, [self.term("?") for _ in range(n)])
        if k == "code":
            slots, res = CODES[t][0], CODES[t][1]
            if res is not None:
                raise LangError(f"{t} — функция (терм), а не формула")
            return App(t, [self.farg(t) if sl == "f" else self.term(sl) for sl in slots])
        if (k, t) == ("svc", "*"):
            raise LangError("* в позиции аргумента: заключите в скобки")
        raise LangError(f"ожидалась формула, а не {t!r}")

    def term(self, slot):
        k, t = self.next()
        if k == "var":
            return self.vars.get(t) or self.vars.setdefault(t, Var("ex", t))
        if k == "blank":
            return Var("ex")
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
            if t == "+":
                return App("+", [self.term("t"), self.term("n")])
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
        if k == "code" and is_fn(t):
            if t == "χ231":  # производный код: раскрытие ^ ω v φ387 v _ x
                x = self.term(CODES[t][0][0])
                v = Var("agg")
                return App("^", [App("ω", [v, Lst([App("φ387", [v, Var("ex"), x])], "ω")])])
            return App(t, [self.term(sl) for sl in CODES[t][0]])
        raise LangError(f"ожидался терм, а не {t!r}")


def check_literals(p, clauses):
    names = p.names
    decl = {}
    for node in iter_nodes(clauses):
        if isinstance(node, App) and node.head[0] == "σ" and isinstance(node.args[0], Name):
            n, c = node.args[0].text, node.head
            if names.get(n, c) != c or decl.get(n, c) != c:
                raise LangError(f"имя {n!r} объявлено с другим сортом")
            if n not in names:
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
            if skeleton(n) in CORE_SKEL:
                raise LangError(f"имя {n!r} — двойник знака ядра")
            if skeleton(n) in skel:
                raise LangError(f"имя {n!r} — двойник объявленного имени {skel[skeleton(n)]!r}")
            raise LangError(f"необъявленное имя {n!r}: нужен атом сорта (σNNN {n}) или заголовок")
        srt = known[n]
        if slot in ("n", "e", "b", "r", "s", "v", "t", "f"):
            raise LangError(f"имя {n!r} в месте вида {slot}")
        allowed = {"a": "σ358|σ387|σ390"}.get(slot, slot)
        if allowed not in ("*", "?") and srt not in allowed.split("|"):
            raise LangError(f"имя {n!r} сорта {srt} не допускается на месте {allowed}")
    return decl


def parse(s, names=None):
    names = default_header() if names is None else names
    p = Parser(lex(s), names)
    clauses = p.message()
    check_literals(p, clauses)
    msg = Msg(clauses, names)
    analyze(msg)  # проверка областей действия
    return msg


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


def bound_here(L, lca, msg):
    """Переменные ∃, чья область — ровно список L."""
    return [v for v in all_vars(msg) if v.kind == "ex" and (v.binder is L or (v.binder is None and lca.get(v) is L))]


def is_const(t):
    if isinstance(t, (Num, Name, At)):
        return True
    if isinstance(t, App):
        if t.head == "ζ" or (is_fn(t.head) and not CODES[t.head][0]):
            return True
        if t.head == "+":
            return all(map(is_const, t.args))
    return False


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
    ch = False
    for L in all_lists(msg):
        if any(isinstance(it, Lst) for it in L.items):
            new = []
            for it in L.items:
                if isinstance(it, Lst):
                    move_binders(msg, it, L)
                    new.extend(it.items)
                else:
                    new.append(it)
            L.items, ch = new, True
    return ch


def p_neg(msg):
    occ, lca = analyze(msg)
    for L in all_lists(msg):
        for i, it in enumerate(L.items):
            if not isinstance(it, App):
                continue
            if it.head == "α":  # α x R ν F  ->  ν ∃x (R ∧ F)
                x, R, B = it.args
                if (len(B.items) == 1 and isinstance(B.items[0], App) and B.items[0].head == "ν"
                        and not any(v.binder is B for v in all_vars(msg))):
                    G = Lst(R.items + [B.items[0].args[0]], "ν")
                    move_binders(msg, R, G)
                    x.kind, x.binder = "ex", G
                    L.items[i] = App("ν", [G])
                    return True
            if it.head != "ν":
                continue
            inner = it.args[0]
            E = bound_here(inner, lca, msg)
            one = inner.items[0] if len(inner.items) == 1 else None
            if isinstance(one, App) and not E:
                if one.head == "ν":  # ν ν F -> F
                    L.items[i] = one.args[0]
                    return True
                if one.head in DUAL:  # ν < a b -> ≥ a b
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
            negs = [j for j, y in enumerate(inner.items) if isinstance(y, App) and y.head == "ν"]
            if len(negs) == 1 and len(inner.items) > 1 and E:  # ν ∃x (R ∧ ν F) -> α x R F
                N = inner.items[negs[0]]
                inN = [v for v in E if any(any(n is N for n in p) for p in occ.get(v, []))]
                if len(inN) == 1:
                    x = inN[0]
                    R = Lst([y for j, y in enumerate(inner.items) if j != negs[0]], "α")
                    for v in E:
                        if v is not x and v.binder is inner:
                            v.binder = R
                    body = N.args[0]
                    body.owner = "α"
                    x.kind, x.binder = "all", None
                    L.items[i] = App("α", [x, R, body])
                    return True
    return False


def p_terms(msg):
    ch = False
    for n in list(iter_nodes(msg.clauses)):
        if not isinstance(n, App):
            continue
        for j, a in enumerate(n.args):
            if isinstance(a, App) and a.head == "+" and isinstance(a.args[1], Num):
                T, s = a.args
                if s.val == 0:
                    n.args[j], ch = T, True
                elif isinstance(T, App) and T.head == "+" and isinstance(T.args[1], Num):
                    n.args[j], ch = App("+", [T.args[0], Num(T.args[1].val + s.val)]), True
    return ch


def p_cmp(msg):
    for L in all_lists(msg):
        for i, it in enumerate(L.items):
            if not isinstance(it, App) or it.head not in MIRROR:
                continue
            a, b = it.args
            if it.head == "=" and eq(a, b):
                del L.items[i]
                return True
            if (is_const(a) and not is_const(b)) or (not is_const(a) and not is_const(b) and it.head in (">", "≥")):
                L.items[i] = App(MIRROR[it.head], [b, a])
                return True
            if (it.head == "<" and isinstance(a, App) and isinstance(b, App) and a.head == "χ114" and b.head == "χ101"
                    and isinstance(a.args[0], Var) and isinstance(b.args[0], Var)):  # N4a
                L.items[i] = App("<", [a.args[0], b.args[0]])
                return True
        for i, it in enumerate(L.items):  # N4a: ≥ χ101 x I ∧ ≤ χ114 x χ114 I -> τ x I
            if isinstance(it, App) and it.head == "≥" and isinstance(it.args[0], App) and it.args[0].head == "χ101":
                x, I = it.args[0].args[0], it.args[1]
                for j, jt in enumerate(L.items):
                    if (isinstance(jt, App) and jt.head == "≤" and eq(jt.args[0], App("χ114", [x]))
                            and eq(jt.args[1], App("χ114", [I]))):
                        L.items[i] = App("τ", [x, I])
                        del L.items[j]
                        return True
        if p_merge(L):
            return True
    return False


def _int_bound(v, closed, lower):
    from decimal import ROUND_CEILING, ROUND_FLOOR
    if lower:
        return v.to_integral_value(ROUND_CEILING) if closed else v.to_integral_value(ROUND_FLOOR) + 1
    return v.to_integral_value(ROUND_FLOOR) if closed else v.to_integral_value(ROUND_CEILING) - 1


def p_merge(L):
    groups = {}
    for it in L.items:
        if (isinstance(it, App) and it.head in ("=", "<", ">", "≤", "≥", "~")
                and all(isinstance(x, Num) for x in it.args[1:]) and dom(it.args[0]) != "angle"):
            groups.setdefault(skey(it.args[0]), []).append(it)
    for g in groups.values():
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
    for L in all_lists(msg):
        for i, it in enumerate(L.items):
            if not (isinstance(it, App) and it.head[0] == "σ"):
                continue
            a = it.args[0]
            if isinstance(a, Name) and msg.names.get(a.text) == it.head:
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


def p_dedupe(msg):
    """Повтор конъюнкта удаляется; равенство — с точностью до имён связанных внутри него переменных."""
    occ, lca = analyze(msg)

    class Keyer(Renderer):  # свободные переменные — по идентичности, связанные внутри — масками
        def var(self, v, mask, selfv, stack):
            return [f"#{id(v)}"] if id(v) in self.free else super().var(v, mask, selfv, stack)

    def key(it):
        nodes = list(iter_nodes([it]))
        inside = {id(n) for n in nodes}
        binds = {id(n.args[0]) for n in nodes if isinstance(n, App) and n.head in BINDERS}
        free = set()
        for n in nodes:
            if isinstance(n, Var):
                if (n.kind == "the" or (n.kind == "ex" and id(lca.get(n)) not in inside)
                        or (n.kind in ("all", "agg") and id(n) not in binds)):
                    free.add(id(n))
        if not isinstance(it, App):
            return id(it)
        k = Keyer(msg, occ, lca)
        k.free = free
        return k.mrender(it)

    for L in all_lists(msg):
        ks = [key(it) for it in L.items]
        for i in range(1, len(ks)):
            if ks[i] in ks[:i] or any(eq(L.items[i], L.items[j]) for j in range(i)):
                del L.items[i]
                return True
    return False  # ponytail: связанные переменные сравниваются масками — не полная α-эквивалентность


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
                    if isinstance(v, Var) and v.kind == "ex" and len(occ.get(v, [])) == 1:
                        c.val, c.body = T, None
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
        return App("χ231", [x])

    for n in list(iter_nodes(msg.clauses)):
        if isinstance(n, App):
            for j, a in enumerate(n.args):
                f = match(a)
                if f is not None:
                    n.args[j] = f
        if isinstance(n, Clause) and match(n.val) is not None:
            n.val = match(n.val)


PASSES = [p_flatten, p_neg, p_terms, p_cmp, p_ilit, p_sorts, p_count, p_theta, p_dedupe, p_clauses]


def normalize(msg):
    for _ in range(1000):
        if not any(p(msg) for p in PASSES):
            break
    else:
        raise LangError("нормализатор не сошёлся")
    fold_derived(msg)
    order(msg)
    return msg


# ---------------------------------------------------------------- рендер, порядок, имена
RANK = {"π": 4, "μ": 5, "η": 6, "γ": 7, "ψ": 8, "ξ": 9, "δ": 10, "β": 11, "τ": 12, "ν": 14, "α": 15, "*": 16, "κ": 3}
ACTRANK = {None: 0, "$": 1, "%": 2, "&": 3, "!": 4, "?": 5}


def rank(it):
    if not isinstance(it, App):
        return (17, 0)
    h = it.head
    if h in RELS:
        return (13, RELS.index(h))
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
    if mask and t in ("?", "§"):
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
                    out.append("?" if mask else self.nm(t[1]))
            else:
                out.append(t)
        return out

    def is_sort_on(self, it, v):
        return isinstance(it, App) and it.head[0] == "σ" and it.args[0] is v

    def var(self, v, mask, selfv, stack):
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
        if v.kind == "ex" and self.cnt.get(v, 0) == 1 and (v.binder is None or self.lca.get(v) is v.binder):
            return ["_"]
        return ["?"] if mask else [self.nm(v)]

    def theta(self, v, mask, selfv, stack):
        R = v.restr
        if (self.tocc.get(v, 0) <= 1 and len(R.items) == 1 and self.is_sort_on(R.items[0], v)
                and self.cnt.get(v, 0) - self.tocc.get(v, 0) == 1):
            return ["θ", R.items[0].head]
        return ["θ", "?" if mask else self.nm(v)] + self.restr(R, v, mask, selfv, stack)

    def restr(self, R, v, mask, selfv, stack):
        if id(R) not in self.eps and len(R.items) == 1 and self.is_sort_on(R.items[0], v):
            return [R.items[0].head, ("SHORT", v)]
        return self.farg(R, mask, selfv, stack)

    def farg(self, L, mask, selfv, stack):
        t = self.lst(L, mask, selfv, stack)
        need = (len(L.items) != 1 or id(L) in self.eps or isinstance(L.items[0], Lst)
                or (isinstance(L.items[0], App) and L.items[0].head in ("α", "*")))
        return ["("] + t + [")"] if need else t

    def lst(self, L, mask, selfv, stack):
        items = sorted(L.items, key=lambda it: self.itemkey(it, selfv, stack)) if mask else L.items
        out = []
        for v in self.eps.get(id(L), []):
            out += ["ε", "?" if mask else self.nm(v)]
        for i, it in enumerate(items):
            if isinstance(it, Lst):
                t = ["("] + self.lst(it, mask, selfv, stack) + [")"]
            else:
                t = self.app(it, mask, selfv, stack)
                if it.head in ("α", "*") and i < len(items) - 1:
                    t = ["("] + t + [")"]
            out += t
        return out

    def term(self, x, mask, selfv, stack):
        if isinstance(x, Var):
            return self.var(x, mask, selfv, stack)
        if isinstance(x, Name):
            return [qname(x.text)]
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
        bv = lambda v: ["?" if mask else self.nm(v)]  # noqa: E731
        if h in BINDERS:
            out = [h] + bv(a[0]) + self.restr(a[1], a[0], mask, selfv, stack)
            if h == "α":
                return out + self.lst(a[2], mask, selfv, stack)
            if h == "*":
                return out + T(a[2]) + self.lst(a[3], mask, selfv, stack)
            if h == ":":
                return out + self.farg(a[2], mask, selfv, stack)
            return out + (T(a[2]) if len(a) > 2 else [])
        if mask and (h == "×" or (h == "=" and not is_const(a[0]) and not is_const(a[1]))):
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

    for L in all_lists(msg):
        sort_seq(L.items, r.itemkey)
    for n in iter_nodes(msg.clauses):
        if isinstance(n, App) and (n.head == "×" or (n.head == "=" and not is_const(n.args[0]) and not is_const(n.args[1]))):
            sort_seq(n.args, r.mrender)
    for c in msg.clauses:
        if c.alts:
            sort_seq(c.alts, r.mrender)
    sort_seq(msg.clauses, r.clausekey)
    if not groups:
        return
    base = [list(seq[a:b]) for seq, a, b in groups]
    perms = [list(itertools.permutations(range(b - a))) for seq, a, b in groups]
    total = 1
    for p in perms:
        total *= len(p)
    combos = itertools.product(*perms) if total <= 5000 else [tuple(p[0] for p in perms)]  # ponytail: потолок перебора
    best = None
    for combo in combos:
        for (seq, a, b), orig, pm in zip(groups, base, combo):
            seq[a:b] = [orig[k] for k in pm]
        s = r.render()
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
FREE = {"γ", "ψ", "*", "κ114", "β"}
FUTURE = {"μ", "η"}


def time_defaults(msg):
    """[(вид события, умолчание времени)] — past: конец < t0; future: начало ≥ t0; free: без умолчания."""
    res, seen = [], set()

    def go(node, ctx):
        if isinstance(node, Var):
            if node.kind == "the" and id(node) not in seen:
                seen.add(id(node))
                go(node.restr, "past")
            return
        if isinstance(node, App) and node.head[0] == "φ" and node.head in CODES:
            res.append((node.head, ctx))
        for ch in children(node):
            sub = ctx
            if isinstance(node, App) and isinstance(ch, Lst):
                sub = "free" if node.head in FREE else "future" if node.head in FUTURE else ctx
            go(ch, sub)

    for c in msg.clauses:
        base = "future" if c.act in ("!", "$") else "past"
        if c.alts:
            for a in c.alts:
                go(a, "future")
        else:
            go(c, base)
    return res


def ex_scopes(msg):
    """Имя переменной ∃ -> владелец её области (clause, γ, ν, α, …)."""
    occ, lca = analyze(msg)
    return {v.name: lca[v].owner for v in lca if v.name}


class Wild(Renderer):
    """Генератор допустимых неканонических записей того же AST: перемешанный порядок, случайные имена,
    именованные вместо _, полные θ и рестрикторы, ν ν, лишние скобки, перевёрнутые сравнения."""

    def __init__(self, msg, rng):
        occ, lca = analyze(msg)
        super().__init__(msg, occ, lca)
        self.rng = rng
        self.pool = list(VARS)
        rng.shuffle(self.pool)

    def nm(self, v):
        if v not in self.names:
            self.names[v] = self.pool[len(self.names)]
        return self.names[v]

    def var(self, v, mask, selfv, stack):
        if (v.kind == "ex" and self.cnt.get(v, 0) == 1 and (v.binder is None or self.lca.get(v) is v.binder)
                and self.rng.random() < .5):
            return [self.nm(v)]
        return super().var(v, mask, selfv, stack)

    def theta(self, v, mask, selfv, stack):
        return ["θ", self.nm(v)] + self.farg(v.restr, mask, selfv, stack)

    def restr(self, R, v, mask, selfv, stack):
        return self.farg(R, mask, selfv, stack)

    def lst(self, L, mask, selfv, stack):
        q = [x for x in L.items if not (isinstance(x, App) and x.head in ("α", "*"))]
        tail = [x for x in L.items if isinstance(x, App) and x.head in ("α", "*")]
        self.rng.shuffle(q)
        seq = q + tail
        out = []
        for v in self.eps.get(id(L), []):
            out += ["ε", self.nm(v)]
        for i, it in enumerate(seq):
            t = self.app(it, mask, selfv, stack)
            if it.head in ("α", "*"):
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


def load_enc(path=HERE / "enc.txt"):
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
    ("ν (ε б σ361 б ν (ε ж χ404 ж б))", "α б σ361 ε ж χ404 ж б"),
    # M07: явные ε, другой порядок, раскрытое < через χ114/χ101, перевёрнутое
    ("ε ж ε д (φ387 д _ _ φ374 ж _ _ < χ114 ж χ101 д)", "φ374 л _ _ φ387 ц _ _ > χ101 ц χ114 л"),
    # M12 (Z1, Т3.5): «2 не отвечают» против «3 отвечают» и против обоих вместе
    ("= # ω б (χ358 б ∈ б θ д (σ215 д = # д 5)) 2", "= # ω ж (ν χ358 ж ∈ ж θ л (= # л 5 σ215 л)) 3"),
    ("= # ω б (χ358 б ∈ б θ д (σ215 д = # д 5)) 2",
     "= # ω б (χ358 б ∈ б θ д (σ215 д = # д 5)) 2 = # ω ж (ν χ358 ж ∈ ж θ л (σ215 л = # л 5)) 3"),
    # M22: θ-унификация двух одинаковых дескрипций
    ("π E >.5 χ156 θ σ257 π S ≤.5 χ156 θ σ257", "π S ~0,.5 χ156 θ ж σ257 π E >.5 χ156 ж"),
    # M11 (N4b): производный код против раскрытия
    ("α б (σ130 б χ257 б tests/) χ244 χ231 б", "α б (χ257 б tests/ σ130 б) χ244 ^ ω д φ387 д _ б"),
    # M35 (A1): явное ε в теле α избыточно
    ("! φ358 _ R T9 F α б φ101 б F T9 φ390 д R S б < б д",
     "! φ358 ц R T9 F α ж (φ101 ж F T9) ε л (φ390 л R S ж < ж л)"),
    # M03: константа слева, перевёрнутые сравнения
    ("φ316 б B д /src /dst τ б ζ -1 = # д 3 < χ462 б 1", "> 1 χ462 б = 3 # д φ316 б B д /src /dst τ б ζ -1"),
    # M10: объявление из заголовка, границы домена, две одинаковые θ σ114
    ("χ417 Иван θ б (σ404 б = χ446 б 0 ≤ χ459 б χ143 θ σ114 10 ≥ χ433 б .5 ~ χ420 б 345 15)",
     "σ387 Иван χ417 Иван θ б (~ χ420 б 345 15 ≥ χ433 б .5 ≤ χ433 б 1 σ404 б ≤ χ459 б χ143 θ σ114 10 "
     "≥ χ459 б χ143 θ σ114 0 = χ446 б 0)"),
    # M29: ? = T x -> ? T
    ("? χ332 θ σ185", "? = χ332 θ σ185 _"),
    # M36 (Т3.7): порядок альтернатив и утверждений
    ("η S φ299 _ S θ б σ260 η S φ303 _ S ; ? φ299 _ S б | φ303 _ S",
     "? φ303 _ S | φ299 _ S θ ж σ260 ж ; η S φ303 _ S η S φ299 _ S ж"),
    # M30: ν < -> ≥
    ("$ @ ≥ χ202 @ ζ 1", "$ @ ν < χ202 @ ζ 1"),
    # M21: точечный интервал доверия
    ("π S =.8 (φ127 б _ ξ б θ д φ404 д _)", "π S ~.8,.8 (ξ ж θ ц φ404 ц _ φ127 ж _)"),
    # M39: сорт, вынужденный сигнатурой χ361, удаляется
    ("φ286 _ B б χ361 б users", "φ286 _ B ж σ244 ж χ361 ж users"),
    # M04: другой порядок и имена
    ("φ156 б _ _ φ169 д б φ404 ж б ξ д ж", "ξ л ж φ169 л б φ404 ж б φ156 б _ _"),
    # M32: порядок счётчиков и конъюнктов
    ("& @ = # ω б (φ273 д S б χ488 д @) 2 = # ω ж (χ228 ж @ ν φ273 _ _ ж) 1",
     "& @ = # ω л (ν φ273 _ _ л χ228 л @) 1 = # ω ц (χ488 ш @ φ273 ш S ц) 2"),
    # M34: константа слева
    ("! ≤ ++ б φ260 б R _ χ303 б 10 ν φ257 _ R main", "! ν φ257 _ R main ≥ 10 ++ б φ260 б R _ χ303 б"),
    # M37: двойное отрицание
    ("φ329 _ A README", "ν ν φ329 _ A README"),
    # M27: сдвиг времени складывается
    ("! φ228 б R \"#42\" < χ114 б + ζ 0 64800", "! < χ114 б + + ζ 0 60000 4800 φ228 б R \"#42\""),
    # M24: лишние скобки
    ("δ χ169 θ б σ361 κ S = # ω д (φ215 д б τ д χ172 χ169 б) 2",
     "δ χ169 θ б σ361 (κ S (= # ω д (τ д χ172 χ169 б φ215 д б) 2))"),
    # M16: полная форма θ-рестриктора
    ("= >> б (σ332 б χ257 б θ σ169) χ260 χ390 б data.bin", "= >> б (χ257 б θ ж σ169 ж σ332 б) χ260 χ390 б data.bin"),
    # M33: ~ из двух сравнений
    ("φ244 б _ θ σ198 = χ345 б 137 ~ χ462 б 270 330", "φ244 б _ θ σ198 ≥ χ462 б 270 ≤ χ462 б 330 = χ345 б 137"),
    # M25: константа слева внутри β
    ("! α б β б > χ299 θ д σ361 д .9 = # ω ж (φ185 ж R д χ475 ж б) 1",
     "! α б β б < .9 χ299 θ д σ361 д = 1 # ω ж (χ475 ж б φ185 ж R д)"),
]

REJECT = [
    ("φ329 _ А README", "двойник"),             # кириллическая А вместо латинской
    ("φ329 _ A REАDME", "смешение"),            # смешение письменностей в одном токене
    ("= x260 χ390 config.yaml 0", "ожидалась формула"),  # латинская x вместо χ: отвергается разбором (x260 — не код)
    ("v φ361 _ C main.py", "формул"),           # латинская v вместо ν
    ("φ417 _ A README", "неизвестный код"),     # действительный номер, но кода нет
    ("φ328 _ A README", "контрольн"),           # неверная контрольная цифра
    ("φ32 _ A README", "3 цифры"),              # потеря цифры (Т3.2)
    ("φ3290 _ A README", "3 цифры"),            # вставка цифры (Т3.2)
    ("φ329 _ A notes.txt", "необъявленное"),    # литерал без сорта
    ("φ332 _ A log.txt", "месте вида b"),       # имя файла там, где нужно содержимое
    ("χ404 T3 parse", "не допускается"),        # задача на месте ответственного
    ("φ329 _ A", "конец"),                      # синтаксис: не хватает аргумента
    ("(φ329 _ A README", "конец"),              # синтаксис: незакрытая скобка
    ("φ329 г A README", "кириллица"),           # г — двойник γ, не переменная
    ("α б σ361 χ404 _ б α б σ130 χ244 б", "повторно"),  # имя переменной переиспользовано
    ("φ244 б _ θ σ198 = χ462 б 5 < χ462 б 3", "пустой"),  # несовместные сравнения
    ("π S >1 χ156 θ σ257", "пустой"),            # пустой интервал доверия
    ("δ χ130 θ σ101 φ143 _ A θ σ101", "κ"),      # δ без κ-атома
]

M20_SHARED = "γ (φ130 б _ θ д σ156 = # χ185 б 0) ν γ (φ130 б _ д φ404 _ б)"

if __name__ == "__main__":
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
    ok(ex_scopes(parse(enc["M20"])) == {"б": "γ", "ж": "γ"}, "M20: области ∃")
    ok(ex_scopes(parse(M20_SHARED)) == {"б": "clause"}, "M20 с общим именем: ∃ на уровне клаузы")
    ok(canon(M20_SHARED) != enc["M20"], "M20 с общим именем — другой смысл")
    # Z4: события поручения — после t0; утверждения — до t0; внутри γ — без умолчания
    ok(all(c == "future" for _, c in time_defaults(parse(enc["M35"]))), "M35: будущее")
    ok(all(c == "future" for _, c in time_defaults(parse(enc["M34"]))), "M34: будущее")
    ok(time_defaults(parse(enc["M08"])) == [("φ361", "past")], "M08: прошлое")
    ok({c for _, c in time_defaults(parse(enc["M20"]))} == {"free"}, "M20: без умолчания")
    # заголовок: двойники имён
    for bad in ("σ358 C С", "σ358 v"):
        try:
            load_header(bad)
        except LangError:
            ok(True, "")
        else:
            ok(False, f"заголовок не отвергнут: {bad}")
    print(f"OK: {N[0]} asserts")

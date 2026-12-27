"""ТЭТА: обратная глосса RU/EN (Z9: сверка перевода человеком). Только stdlib.

gloss(s) — детерминированный текст по canon-форме: сначала canon, потом текст, поэтому записи одного смысла
дают одну глоссу. Кванторы развёрнуты явно (∃ — «где в — некоторые», ∀ — «для каждого»), время событий — по
умолчаниям позиций из lang.TIME_DEFAULTS (через lang.time_ctx), а не по своей таблице.
"""
import re

from .dictionary import CODES
from .lang import App, At, Kind, Lst, Name, Num, Var, analyze, canon, dom, fmt, iter_nodes, parse, qname, \
    time_ctx

W = {
    "ru": {
        "q": "«{}»", "and": " и ", "some": " (где {} — некоторые)", "a": "кто-то", "*": "что-то",
        "!": "S поручает R: добиться, чтобы {}", "?": "S спрашивает R: верно ли, что {}?",
        "?val": "S спрашивает R: каково значение {}?",
        "?alt": "S спрашивает R: какую ровно одну из альтернатив S должен сделать истинной: {}?",
        "$": "S принимает поручение {} и обязуется его выполнить", "$+": "; принятые условия: {}",
        "%": "S отклоняет поручение {}", "%+": "; причина невыполнимости: {}",
        "&": "S сообщает, что выполнил поручение {} до t0", "&+": ", и утверждает: {}",
        "@": "@ (последнее поручение R к S)", "t0": "t0 (момент отправки)",
        "ν": "неверно, что {}", "or": " или ", "α": "для каждого {x}, такого что {R}: {B}",
        "→": "всякий раз, когда {D}, в окне от конца {x} до начала следующего такого {x}: {K}",
        "θ": "тот самый объект {x}, такой что {R}", "θσ": "тот самый объект «{n}»",
        "ω": "множество всех {x}, таких что {R}", "#": "число элементов {}",
        "#0": "в {} ни одного элемента", "#1": "в {} ровно один элемент",
        "^": "последнее по концу событие из {}", "++": "сумма {X} по всем {x}, таким что {R}",
        ":": "доля тех {x}, для которых {X}, среди всех {x}, таких что {R}",
        ">>": "тот единственный {x} из таких, что {R}, у которого {X} строго наибольшее",
        "×": "{} × {}", "+": "{} плюс {} с", "start": "начало {}", "end": "конец {}",
        "ζ": {-1: "вчерашние сутки UTC", 0: "сегодняшние сутки UTC", 1: "завтрашние сутки UTC"},
        "ζn": "сутки UTC с номером day(t0){:+d}",
        "τ": "{} целиком внутри интервала {}", "τn": "{} целиком внутри последних {} с до t0",
        "β": "{} — момент, когда становится истинным: {}", "ξ": "{} — причина {}",
        "~I": "[{}; {}]", "λ": "в момент {}: {}", "λI": "в каждый момент интервала {}: {}", "λn": "в каждый момент последних {} с до t0: {}",
        "π": "доверие {} к тому, что {}, — {}", "κ": "{} знает, что {}",
        "μ": "{} намерен добиться, чтобы {}", "η": "{} способен добиться, чтобы {}",
        "γ": "в некотором допустимом исполнении: {}", "ψ": "при вмешательстве, делающем истинным «{}», истинно «{}»",
        "δ": "{}, и это знание получено из информации в {}, а не прямым наблюдением",
        "σ": "{} — {}", "σs": "все элементы {} — {}", "kind": "вид событий {} («{}»)",
        "=": "{} равно {}", "∈": "{} входит в {}",
        "~": "{} от {} до {} включительно", "~arc": "{} на дуге через 0 от {} до {} включительно",
        "n<": "{} строго меньше, чем {}", "n≤": "{} не больше, чем {} (включительно)",
        "n>": "{} строго больше, чем {}", "n≥": "{} не меньше, чем {} (включительно)",
        "t<": "{} строго раньше, чем {}", "t≤": "{} не позже, чем {} (включительно)",
        "t>": "{} строго позже, чем {}", "t≥": "{} не раньше, чем {} (включительно)",
        "I": {"=": "ровно {}", "<": "строго меньше {}", ">": "строго больше {}",
              "≤": "не больше {} (включительно)", "≥": "не меньше {} (включительно)", "~": "от {} до {} включительно"},
        "ev": "событие {}", "past": "конец — до t0", "future": "конец — в окне [t0; горизонт]",
        "win": "конец — в окне срабатывания", "none": "время не ограничено",
    },
    "en": {
        "q": "{}", "and": " and ", "some": " (for some {})", "a": "someone", "*": "something",
        "!": "S instructs R: make it so that {}", "?": "S asks R: is it true that {}?",
        "?val": "S asks R: what is the value of {}?",
        "?alt": "S asks R: which exactly one alternative should S make true: {}?",
        "$": "S accepts order {} and commits to fulfil it", "$+": "; accepted conditions: {}",
        "%": "S declines order {}", "%+": "; reason it cannot be done: {}",
        "&": "S reports having fulfilled order {} before t0", "&+": ", and asserts: {}",
        "@": "@ (the last order from R to S)", "t0": "t0 (moment of sending)",
        "ν": "it is not the case that {}", "or": " or ", "α": "for every {x} such that {R}: {B}",
        "→": "whenever {D}, within the window from the end of {x} to the start of the next such {x}: {K}",
        "θ": "the very {x} such that {R}", "θσ": "the very {n}",
        "ω": "the set of all {x} such that {R}", "#": "the number of elements of {}",
        "#0": "{} has no elements at all", "#1": "{} has exactly one element",
        "^": "the event of {} that ended last", "++": "the sum of {X} over all {x} such that {R}",
        ":": "the fraction of {x} with {X} among all {x} such that {R}",
        ">>": "the unique {x} such that {R} with strictly the greatest {X}",
        "×": "{} × {}", "+": "{} plus {} s", "start": "the start of {}", "end": "the end of {}",
        "ζ": {-1: "yesterday (UTC day)", 0: "today (UTC day)", 1: "tomorrow (UTC day)"},
        "ζn": "UTC day number day(t0){:+d}",
        "τ": "{} lies entirely within {}", "τn": "{} lies entirely within the last {} s before t0",
        "β": "{} is the moment when this becomes true: {}", "ξ": "{} causes {}",
        "~I": "[{}; {}]", "λ": "at the moment {}: {}", "λI": "at every moment of {}: {}", "λn": "at every moment of the last {} s before t0: {}",
        "π": "the credence of {} that {} is {}", "κ": "{} knows that {}",
        "μ": "{} intends to make it so that {}", "η": "{} is able to make it so that {}",
        "γ": "in some admissible execution: {}", "ψ": "under an intervention making «{}» true, «{}» holds",
        "δ": "{}, and this knowledge comes from information in {}, not from direct observation",
        "σ": "{} is a {}", "σs": "all elements of {} are a {}", "kind": "event kind {} («{}»)",
        "=": "{} equals {}", "∈": "{} is in {}",
        "~": "{} is from {} to {} inclusive", "~arc": "{} is on the arc through 0 from {} to {} inclusive",
        "n<": "{} is strictly less than {}", "n≤": "{} is less than or equal to {} (inclusive)",
        "n>": "{} is strictly greater than {}", "n≥": "{} is greater than or equal to {} (inclusive)",
        "t<": "{} is strictly earlier than {}", "t≤": "{} is no later than {} (inclusive)",
        "t>": "{} is strictly later than {}", "t≥": "{} is no earlier than {} (inclusive)",
        "I": {"=": "exactly {}", "<": "strictly less than {}", ">": "strictly greater than {}",
              "≤": "at most {} (inclusive)", "≥": "at least {} (inclusive)", "~": "from {} to {} inclusive"},
        "ev": "event {}", "past": "ended before t0", "future": "ends within [t0; horizon]",
        "win": "ends within the trigger window", "none": "any time",
    },
}
ALT = re.compile(r"\{([^{}|]*)\|([^{}]*)\}")
ARG = re.compile(r"\{(\d+)\}")
INTERVAL = {"ζ", "χ172", "~"}  # термы-интервалы: на месте момента — своё начало
OPEN = {"ν", "α", "→", "κ", "μ", "η", "γ", "β", "λ", "κ114"}  # текст кончается аргументом-формулой


def gloss(s: str, lang: str = "ru", names: dict | None = None) -> str:
    """Глосса записи s по её canon-форме; names — заголовок сессии, как у canon."""
    return _Gloss(parse(canon(s, names), names), lang).message()


class _Gloss:
    def __init__(self, msg, lang):
        self.msg, self.w, self.lang = msg, W[lang], lang
        self.ctx = {id(n): c for n, _, c in time_ctx(msg)}
        occ, lca = analyze(msg)
        self.scope = {}  # id(Lst) -> имена ∃, связанных этой конъюнкцией
        for v in occ:
            if v.kind == "ex" and v.name:
                self.scope.setdefault(id(v.binder or lca[v]), []).append(v.name)
        self.events = {id(n.args[0]) for n in iter_nodes(msg.clauses)
                       if isinstance(n, App) and (n.head == "β" or (n.head[0] == "φ" and n.head in CODES))}
        self.printed, self.trigger, self.window = set(), False, False

    # ------------------------------------------------ акты
    def message(self):
        return ". ".join(self.clause(c) for c in self.msg.clauses)

    def clause(self, c):
        w = self.w
        if c.val is not None:
            return w["?val"].format(self.term(c.val))
        if c.alts:
            return w["?alt"].format("; ".join(f"({i}) {self.lst(a)}" for i, a in enumerate(c.alts, 1)))
        if c.act in ("$", "%", "&"):
            out = w[c.act].format(self.term(c.r))
            return out + (w[c.act + "+"].format(self.lst(c.body)) if c.body.items else "")
        body = self.lst(c.body)
        return w[c.act].format(body) if c.act else body

    # ------------------------------------------------ формулы
    def lst(self, L):
        parts = []
        for i, it in enumerate(L.items):
            t = f"({self.lst(it)})" if isinstance(it, Lst) else self.form(it)
            if isinstance(it, App) and ((it.head in OPEN and (i < len(L.items) - 1 or id(L) in self.scope))
                                        or (self.is_or(it) and len(L.items) > 1)):
                t = f"({t})"  # хвост формулы иначе поглотил бы следующий конъюнкт или «где … — некоторые»
            parts.append(t)
        out = self.w["and"].join(parts)
        if id(L) in self.scope:
            out += self.w["some"].format(", ".join(sorted(self.scope[id(L)])))
        return out

    def block(self, L):
        """Аргумент-формула: в скобках, если это не один атом без своих ∃."""
        t = self.lst(L)
        return f"({t})" if len(L.items) > 1 or id(L) in self.scope or self.is_or(L.items[0]) else t

    def is_or(self, n):
        """ν (ν A ν B …) без своих ∃ — дизъюнкция «A или B»."""
        return (isinstance(n, App) and n.head == "ν" and len(n.args[0].items) > 1 and id(n.args[0]) not in self.scope
                and all(isinstance(y, App) and y.head == "ν" for y in n.args[0].items))

    def form(self, n):
        h, a, w = n.head, n.args, self.w
        if self.is_or(n):
            return w["or"].join(self.block(y.args[0]) for y in a[0].items)
        if h in CODES:
            if h[0] == "σ":
                x = a[0]
                return w["σs" if isinstance(x, App) and x.head == "ω" else "σ"].format(self.term(x), self.card(h))
            return self.atom(n)
        if h == "ν":
            return w["ν"].format(self.block(a[0]))
        if h == "α":
            return w["α"].format(x=a[0].name, R=self.block(a[1]), B=self.block(a[2]))
        if h == "→":
            fut, self.trigger = self.trigger, self.ctx[id(n)] == "future"
            D = self.block(a[1])
            self.trigger, win, self.window = fut, self.window, True
            K = self.block(a[2])
            self.window = win
            return w["→"].format(x=a[0].name, D=D, K=K)
        if h in ("κ", "μ", "η"):
            return w[h].format(self.term(a[0]), self.block(a[1]))
        if h == "π":
            return w["π"].format(self.term(a[0]), self.block(a[2]), self.ilit(a[1]))
        if h == "γ":
            return w["γ"].format(self.block(a[0]))
        if h == "ψ":
            return w["ψ"].format(self.block(a[0]), self.block(a[1]))
        if h == "δ":
            return w["δ"].format(self.block(a[1]), self.q(a[0]))
        if h == "β":
            return w["β"].format(self.term(a[0]), self.block(a[1]))
        if h == "λ":  # число — последние n с до t0; ζ, χ172, событие — интервал; иначе момент
            T = a[0]
            if isinstance(T, Num):
                return w["λn"].format(fmt(T.val), self.block(a[1]))
            iv = self.is_event(T) or (isinstance(T, App) and T.head in INTERVAL)
            return w["λI" if iv else "λ"].format(self.q(T), self.block(a[1]))
        if h in ("ξ", "∈", "τ"):
            return w["τn"].format(self.term(a[0]), fmt(a[1].val)) if h == "τ" and isinstance(a[1], Num) else \
                w[h].format(*map(self.q, a))
        if h == "~":
            arc = dom(a[0]) == "angle" and all(isinstance(x, Num) for x in a[1:]) and a[1].val > a[2].val
            return w["~arc" if arc else "~"].format(*map(self.term, a))
        if h == "=":
            x, y = a
            if isinstance(x, App) and x.head == "#" and isinstance(y, Num) and y.val in (0, 1):
                return w["#" + fmt(y.val)].format(self.q(x.args[0]))
            return w["="].format(self.term(x), self.term(y))
        # < > ≤ ≥: для событий и моментов — «раньше/позже» (конец левого против начала правого)
        x, y = a
        if not (self.timeish(x) or self.timeish(y)):
            return w["n" + h].format(self.term(x), self.term(y))
        lo, hi = (x, y) if h in ("<", "≤") else (y, x)
        tl, th = self.point(lo, "end"), self.point(hi, "start")
        return w["t" + h].format(*((tl, th) if h in ("<", "≤") else (th, tl)))

    def atom(self, n):
        """Атом кода (φ, χ-предикат, κ) по шаблону карточки; у φ — событие и время (умолчание позиции)."""
        h, a = n.head, n.args
        slots = CODES[h][0]
        args = [self.block(x) if sl == "f" else self.q(x, sl) for x, sl in zip(a, slots)]
        tmpl = self.card(h)
        fut = h[0] == "φ" and self.trigger and self.ctx[id(n)] == "future"
        out = ARG.sub(lambda m: args[int(m[1])], ALT.sub(lambda m: m[2] if fut else m[1], tmpl))
        if h[0] != "φ":
            return out
        c = self.ctx[id(n)]
        tags = [] if isinstance(a[0], Var) and a[0].name is None else [self.w["ev"].format(args[0])]
        tags.append(self.w["win" if c == "none" and self.window else c])
        return f"{out} ({'; '.join(tags)})"

    def card(self, code):
        return CODES[code][4 if self.lang == "ru" else 5]

    def ilit(self, x):
        t = self.w["I"][x.rel]
        return t.format(fmt(x.a), fmt(x.b)) if x.b is not None else t.format(fmt(x.a))

    # ------------------------------------------------ термы
    def timeish(self, t):
        return (self.is_event(t) or (isinstance(t, Name) and t.text == "t0") or
                (isinstance(t, App) and (t.head in ("ζ", "+", "~") or (t.head in CODES and CODES[t.head][1] == "t"))))

    def is_event(self, t):
        return id(t) in self.events or (isinstance(t, App) and t.head == "^")

    def point(self, t, which):
        """Событие на месте момента — его конец (слева от <) или начало (справа); интервал — начало."""
        if self.is_event(t):
            return self.w[which].format(self.q(t))
        if isinstance(t, App) and t.head in INTERVAL:
            return self.w["start"].format(self.q(t))
        return self.term(t)

    def term(self, t, slot="*"):
        w = self.w
        if isinstance(t, Var):
            return self.var(t, slot)
        if isinstance(t, Kind):
            blanks = [w["a" if sl == "a" else "*"] for sl in CODES[t.text][0]]  # карточка вида с пустыми местами
            return w["kind"].format(t.text, ARG.sub(lambda m: blanks[int(m[1])], ALT.sub(r"\1", self.card(t.text))))
        if isinstance(t, Name):
            return w["t0"] if t.text == "t0" else qname(t.text)
        if isinstance(t, Num):
            return fmt(t.val)
        if isinstance(t, At):
            return w["@"]
        h, a = t.head, t.args
        if h == "ω":
            return w["ω"].format(x=a[0].name, R=self.block(a[1]))
        if h in ("++", ">>", ":"):
            X = self.block(a[2]) if h == ":" else self.q(a[2])
            return w[h].format(x=a[0].name, R=self.block(a[1]), X=X)
        if h == "^" and isinstance(a[0], App) and a[0].head == "ω" and a[0].args[0].name is None:  # раскрытие производного χ231 (разбор)
            return ARG.sub(lambda m: self.q(a[0].args[1].items[0].args[2]), self.card("χ231"))
        if h in ("#", "^"):
            return w[h].format(self.q(a[0]))
        if h == "×":
            return w["×"].format(*map(self.term, a))
        if h == "+":
            return w["+"].format(self.point(a[0], "start"), self.term(a[1]))
        if h == "~":
            return w["~I"].format(*(self.point(x, "start") for x in a))
        if h == "ζ":
            n = int(a[0].val)
            return w["ζ"].get(n) or w["ζn"].format(n)
        return self.atom(t)  # функция χ

    def q(self, t, slot="*"):
        """Составной терм на месте аргумента — в кавычках (RU: падеж не согласуется)."""
        s = self.term(t, slot)
        return self.w["q"].format(s) if isinstance(t, App) else s

    def var(self, v, slot):
        if v.kind == "the":
            if v.name in self.printed:
                return v.name
            if v.name:
                self.printed.add(v.name)
            R = v.restr.items
            if len(R) == 1 and isinstance(R[0], App) and R[0].head[0] == "σ" and R[0].args[0] is v:
                return self.w["θσ"].format(n=self.card(R[0].head)) + (f" {v.name}" if v.name else "")
            return self.w["θ"].format(x=v.name, R=self.block(v.restr))
        if v.name is None:  # _ — ∃ с одним вхождением, область — ближайшая конъюнкция
            return self.w["a" if slot == "a" else "*"]
        return v.name

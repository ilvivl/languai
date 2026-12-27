"""ТЭТА: истинность записи на конечной модели мира — судья для правил нормализатора и семантики времени.

Оценивается разобранная, но НЕ нормализованная запись: holds(a, m) == holds(b, m) проверяет равносильность.
Логика трёхзначная (Клини): F < U < T, U — атом с неопределённым термом (нет значения функции, θ не
единственна, конец идущего события). ν U = U, поэтому неопределённое ложно и под ν; итог True только для T.
Модальности, κ101, κ114 и ξ — по оракулу модели: ключ = canon подформулы со значениями свободных переменных.
"""
import copy
import functools
import math
import random
from dataclasses import dataclass, field
from itertools import product
from typing import NamedTuple

from .dictionary import AGENT, CODES
from .lang import TIME_DEFAULTS, App, LangError, At, Clause, Lst, Msg, Name, Num, Var, analyze, default_header, dom, \
    implied_sorts, iter_nodes, normalize, parse, render, time_ctx

F, U, T = 0, 1, 2
UNI0 = "o∅"  # единственный объект модели, где иначе пусто
ORACLE = {"π", "κ", "μ", "η", "γ", "ψ", "δ", "ξ", "κ101", "κ114"}
COMPUTED = {"χ101", "χ114", "χ462"}  # считаются по событиям и интервалам, не по funcs


@dataclass(frozen=True)
class Event:
    id: str
    kind: str  # φ-код
    args: tuple  # места кода после самого события
    start: float
    end: float | None  # None — идёт в t0


@dataclass
class Model:
    """Универсум — объекты сортов, события, их места и места/значения функций; пустой дополняется UNI0."""
    t0: float
    sorts: dict[str, set[str]]  # σ-код -> id объектов
    events: list[Event]
    funcs: dict[tuple[str, tuple], list[tuple[float, object]]]  # (χ-код, args) -> [(с момента, значение)] ↑
    focus: dict[str, object] = field(default_factory=dict)  # θ: σ/φ-код -> обсуждаемый объект (или множество)
    oracle: dict[str, bool] = field(default_factory=dict)  # canon подформулы под π κ μ η γ ψ δ ξ -> истинность
    horizon: float = math.inf  # конец наблюдаемой истории (для поручений)


class Iv(NamedTuple):
    """Интервал времени [a; b]."""
    a: float
    b: float


def holds(s: str, m: Model, names: dict | None = None) -> bool:
    """Истинность записи на m. Только parse: допустимость (пустой интервал, «через →») определяет canon/normalize,
    holds судит и записи, которые canon отвергнет."""
    return _Eval(_parsed(s, None if names is None else tuple(sorted(names.items()))), m).message()


@functools.lru_cache(maxsize=4096)
def _parsed(s, names):
    """Разбор кэшируется: одну запись судят на десятках моделей, а _Eval дерево не меняет (ключ оракула — копия)."""
    return parse(s, None if names is None else dict(names))


def num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def at(entries, now):
    """Значение ступенчатой функции в момент now (последняя запись с since ≤ now) или None."""
    v = None
    for since, val in entries or ():
        if since > now:
            break
        v = val
    return v


def label(x):
    return "{" + ",".join(sorted(map(label, x))) + "}" if isinstance(x, frozenset) else str(x)


def is_num_term(t):
    """Терм числового вида (не момент): число, × # ++ :, функция → n. Такой терм на месте интервала — длительность."""
    return isinstance(t, Num) or (isinstance(t, App) and (t.head in ("×", "#", "++", ":")
                                                          or (t.head in CODES and CODES[t.head][1] == "n")))


class _Eval:
    def __init__(self, msg, m):
        self.msg, self.m = msg, m
        self.ev = {e.id: e for e in m.events}
        self.ctx = {id(n): c for n, _, c in time_ctx(msg, ORACLE)}  # и позиция узла-оракула — для ключа
        occ, lca = analyze(msg)
        self.scope = {}  # id(Lst) -> переменные ∃, связанные этой конъюнкцией
        for v in occ:
            if v.kind == "ex":
                self.scope.setdefault(id(v.binder or lca[v]), []).append(v)
        u = set()
        for s in m.sorts.values():
            u |= s
        for e in m.events:
            u.add(e.id)
            u.update(e.args)
        for (_, args), vals in m.funcs.items():
            u.update(args)
            u.update(v for _, v in vals)
        lits = {n.text for n in iter_nodes(msg.clauses) if type(n) is Name and n.text != "t0"}
        u.update(lits)  # имя записи — объект универсума
        self.named = lits | set(msg.names)  # метки значений, которые в ключе оракула становятся именами
        self.ticks = {}  # id(тело λ) -> моменты смены значений функций, встречающихся в теле
        self.uni = sorted((x for x in u if x is not None and not isinstance(x, bool)), key=repr)
        if not self.uni:  # допущение языка: универсум непуст (∀x (R → B) без x = R → B); объект вне всех сортов
            self.uni = [UNI0]
        self.vars, self.theta_memo, self.keys, self.memo = {}, {}, {}, {}
        self.win = None  # окно тела → [lo; hi): сужает умолчание none (его ставит rule_whenever)

    # ------------------------------------------------ время (единственное место правила умолчания)
    def fits(self, c, e):
        """Умолчание c из TIME_DEFAULTS: критерий окна — конец события; идущее в t0 (end None) не в окне.
        none внутри тела → — окно текущего срабатывания self.win."""
        if c == "none" and self.win is None:
            return True
        if e.end is None:
            return False
        if c == "none":
            return self.win[0] <= e.end < self.win[1]
        if c == "past":
            return e.end < self.m.t0
        assert c == "future", f"умолчание {c!r} не разрешено time_ctx"
        return self.m.t0 <= e.end <= self.m.horizon

    def when(self, node, e):
        return self.fits(self.ctx[id(node)], e)

    # ------------------------------------------------ сообщение и конъюнкции
    def message(self):
        return all(self.clause(c) for c in self.msg.clauses)

    def clause(self, c):
        t0 = self.m.t0
        if c.val is not None:  # ? T — содержимое истинно, если у T есть значение
            return self.term(c.val, {}, t0) is not None
        if c.alts:  # ? A | B — истинна ровно одна альтернатива
            return sum(self.lst(a, {}, t0) == T for a in c.alts) == 1
        return self.lst(c.body, {}, t0) == T

    def vars_of(self, node):
        k = id(node)
        if k not in self.vars:
            self.vars[k] = {n for n in iter_nodes(node) if isinstance(n, Var)}
        return self.vars[k]

    def lst(self, L, env, now):
        k = (id(L), tuple((id(v), env[v]) for v in self.vars_of(L) if v in env), now, self.win)  # значение конъюнкции
        if k not in self.memo:  # зависит лишь от связанных снаружи переменных, момента и окна
            self.memo[k] = self.search(L.items, self.scope.get(id(L), []), env, now)
        return self.memo[k]

    def search(self, items, xs, env, now):
        """∃xs ∧items: элементы с уже связанными xs считаются сразу, остальные — перебором кандидатов."""
        val, rest = T, []
        for it in items:
            if all(v in env for v in self.vars_of(it) if v in xs):
                val = min(val, self.form(it, env, now))
                if val == F:
                    return F
            else:
                rest.append(it)
        if not rest:
            return val
        free = [v for v in xs if v not in env]
        v, cands = next(((v, c) for v in free if (c := self.cands(v, rest, env, now)) is not None),
                        (free[0], self.uni))
        best = F
        for c in cands:
            best = max(best, self.search(rest, xs, {**env, v: c}, now))
            if best == T:
                break
        return min(val, best)

    def closed(self, t, env):
        return all(v in env or v.kind == "the" for v in self.vars_of(t))

    def cands(self, v, items, env, now):
        """Значения v, вне которых конъюнкция items ложна (F, не U); None — генератора нет."""
        for it in items:
            if isinstance(it, Lst):
                r = self.cands(v, it.items, env, now)
                if r is not None:
                    return r
                continue
            h, a = it.head, it.args
            if h[0] == "σ" and a[0] is v:
                return [u for u in self.uni if self.sort(h, u) == T]
            if h == "∈" and a[0] is v and self.closed(a[1], env):
                S = self.term(a[1], env, now)
                if isinstance(S, frozenset):
                    return list(S)
                continue
            if h == "=" and any(x is v for x in a):  # = v T, T определён: единственный кандидат — его значение
                other = a[1] if a[0] is v else a[0]  # (значение вне конечного универсума — множество, длительность —
                if other is not v and self.closed(other, env) and (val := self.term(other, env, now)) is not None:
                    return [val]  # иначе ∃x (x = T) было бы ложно; ? = T x ≡ ? T)
                continue
            pred = h[0] == "χ" and CODES[h][1] is None
            if (h[0] != "φ" and not pred) or not any(x is v for x in a):
                continue
            pat = []  # для каждого места: v, None (подстановка) или значение
            for x in a:
                if x is v:
                    pat.append(v)
                elif isinstance(x, Var) and x not in env and x.kind != "the":
                    pat.append(None)
                elif h[0] == "φ" and isinstance(x, App):
                    pat.append(None)  # fn-value: место — на начало своего события, по now отсекать нельзя
                elif self.closed(x, env):
                    pat.append(self.term(x, env, now))
                    if pat[-1] is None:
                        break  # неопределённое место: атом U при любом v, отсекать нельзя
                else:
                    break
            else:
                if pred:
                    rows = [args for (c, args) in self.m.funcs if c == h and len(args) == len(pat)]
                else:
                    rows = [(e.id,) + e.args for e in self.m.events if e.kind == h and self.when(it, e)
                            and len(e.args) + 1 == len(pat)]
                out = set()
                for row in rows:
                    if all(p is None or p is v or p == r for p, r in zip(pat, row)):
                        vs = {r for p, r in zip(pat, row) if p is v}
                        if len(vs) == 1:
                            out |= vs
                return list(out)
        return None

    # ------------------------------------------------ формулы
    def form(self, n, env, now):
        if isinstance(n, Lst):
            return self.lst(n, env, now)
        h, a = n.head, n.args
        if h in ORACLE:
            return self.oracle(n, env)
        if h == "ν":  # отрицание Клини; над сравнением событий — тоже отрицание, а не двойственное сравнение
            return T - self.lst(a[0], env, now)
        if h == "α":
            v, R, B = a
            r = T
            for c in self.binder_cands(v, R, env, now):
                e = {**env, v: c}
                rv = self.lst(R, e, now)
                if rv != F:  # Клини: R → B = max(ν R, B); рестриктор U даёт U, а не исключение
                    r = min(r, max(T - rv, self.lst(B, e, now)))
                    if r == F:
                        break
            return r
        if h == "→":
            return self.rule_whenever(n, env, now)
        if h == "β":  # e — момент, когда F становится истинной (функции — в момент e)
            e = self.evt(self.term(a[0], env, now))
            if e is None:
                return F
            return min(self.lst(a[1], env, e.start), T - self.lst(a[1], env, math.nextafter(e.start, -math.inf)))
        if h == "λ":  # F в момент T; на интервале I — в каждый момент I (Клини: min)
            I = self.span(a[0], env, now)
            if I is None:
                return U
            if not isinstance(I, Iv):
                return self.lst(a[1], env, I)
            if I.a > I.b:  # пустой интервал (n < 0, ~ a b при a > b) — не определён, а не «истинно всегда»
                return U
            # F зависит от момента только через ступенчатые функции (at: значение с since ≤ now), поэтому F
            # постоянна между соседними since своих функций; на [a; b] достаточно a и всех таких since из (a; b]
            r = T
            for t in [I.a] + [s for s in self.ticks_of(a[1]) if I.a < s <= I.b]:
                r = min(r, self.lst(a[1], env, t))
                if r == F:
                    break
            return r
        if h == "τ":
            x = self.term(a[0], env, now)
            I = self.span(a[1], env, now)
            e = self.evt(x)
            if x is None or I is None:
                return U
            if e is None:
                return F
            if not isinstance(I, Iv) or e.end is None:
                return U
            return T if I.a <= e.start and e.end <= I.b else F
        if h[0] == "φ":  # места события — в момент его начала (fn-value); атом = ∧ по местам
            x = self.term(a[0], env, now)
            if x is None:
                return U
            e = self.evt(x)
            if not e or e.kind != h or len(e.args) != len(a) - 1 or not self.when(n, e):
                return F
            r = T
            for y, z in zip(a[1:], e.args):
                v = self.term(y, env, e.start)
                r = min(r, U if v is None else T if v == z else F)
            return r
        vals = [self.term(y, env, now) for y in a]
        if h in ("<", ">", "≤", "≥", "=", "~", "∈"):
            return self.cmp(h, vals, a)
        if None in vals:
            return U
        if h[0] == "σ":
            return self.sort(h, vals[0])
        return T if at(self.m.funcs.get((h, tuple(vals))), now) else F  # χ-предикат; нет записи — ложь

    def sort(self, h, x):
        objs = self.m.sorts.get(h, set())
        if isinstance(x, frozenset):  # σN над множеством — все элементы сорта σN
            return T if x <= objs else F
        return T if x in objs else F

    def cmp(self, h, vals, args):
        if None in vals:
            return U
        x, y = vals[0], vals[1]
        if h == "=":  # интервал на месте момента — его начало (спека §5), и в =
            x, y = (v.a if isinstance(v, Iv) else v for v in (x, y))
            return T if x == y else F
        if h == "∈":
            return (T if x in y else F) if isinstance(y, frozenset) else U
        if h == "~":
            t, lo, hi = map(self.startpt, vals)  # интервал в границе — его начало
            if None in (t, lo, hi):
                return U
            if lo > hi and dom(args[0]) == "angle":  # оттенок: дуга через 0
                return T if t >= lo or t <= hi else F
            return T if lo <= t <= hi else F
        if h in (">", "≥"):
            x, y = y, x
        lo, hi = self.endpt(x), self.startpt(y)  # для событий: конец левого против начала правого
        if lo is None or hi is None:
            return U
        return T if (lo < hi if h in ("<", ">") else lo <= hi) else F

    def span(self, t, env, now):
        """Место интервала у λ и τ: числовой терм n — [t0−n; t0]; событие — [начало; конец] (идущее в t0 — None);
        интервал; момент; иначе None (не определено)."""
        x = self.term(t, env, now)
        if is_num_term(t):
            return Iv(self.m.t0 - x, self.m.t0) if num(x) is not None else None
        e = self.evt(x)
        if e:
            return None if e.end is None else Iv(e.start, e.end)
        return x if isinstance(x, Iv) or num(x) is not None else None

    def ticks_of(self, L):
        k = id(L)
        if k not in self.ticks:
            cs = {n.head for n in iter_nodes([L]) if isinstance(n, App) and n.head in CODES}
            self.ticks[k] = sorted({s for (c, _), vals in self.m.funcs.items() if c in cs for s, _ in vals if s > -math.inf})
        return self.ticks[k]

    def evt(self, x):
        return self.ev.get(x) if isinstance(x, str) else None

    def startpt(self, x):
        e = self.evt(x)
        return e.start if e else x.a if isinstance(x, Iv) else num(x)

    def endpt(self, x):
        e = self.evt(x)
        return e.end if e else x.a if isinstance(x, Iv) else num(x)  # интервал на месте момента — начало

    def binder_cands(self, v, R, env, now):
        c = self.cands(v, R.items, env, now)
        return self.uni if c is None else c

    def members(self, v, R, env, now):
        """{x | R}; None — множество не определено (R = U хотя бы для одного x)."""
        out = set()
        for c in self.binder_cands(v, R, env, now):
            r = self.lst(R, {**env, v: c}, now)
            if r == U:
                return None
            if r == T:
                out.add(c)
        return frozenset(out)

    def rule_whenever(self, n, env, now):
        """→ x D K: для каждого x с D (умолчание →-trigger) K истинно в окне [end(x); start(следующего x));
        у последнего x — до horizon включительно. Окна вложенных → пересекаются."""
        v, D, K = n.args
        S = self.members(v, D, env, now)
        X = [self.evt(c) for c in S or ()]
        if S is None or None in X:
            return U  # множество срабатываний (а значит, и окна) не определено
        c = self.ctx[id(n)]
        X = sorted((e for e in X if e.end is not None and self.fits(c, e)), key=lambda e: (e.start, e.end))
        outer, r = self.win, T
        for i, e in enumerate(X):
            lo, hi = e.end, X[i + 1].start if i + 1 < len(X) else math.nextafter(self.m.horizon, math.inf)
            self.win = (lo, hi) if outer is None else (max(lo, outer[0]), min(hi, outer[1]))
            try:
                r = min(r, self.lst(K, {**env, v: e.id}, now))
            finally:
                self.win = outer
            if r == F:
                break
        return r

    # ------------------------------------------------ термы (None — не определён)
    def term(self, t, env, now):
        if isinstance(t, Var):
            return env[t] if t in env else self.theta(t)
        if isinstance(t, Name):
            return self.m.t0 if t.text == "t0" else t.text
        if isinstance(t, Num):
            return float(t.val)
        if isinstance(t, At):
            return "@"
        h, a = t.head, t.args
        if h == "ω":
            return self.members(a[0], a[1], env, now)
        if h in ("++", ":", ">>"):
            v, R, X = a
            S = self.members(v, R, env, now)
            if S is None:
                return None
            S = list(S)
            if h == ":":
                vals = [self.lst(X, {**env, v: c}, now) for c in S]
                return None if not S or U in vals else vals.count(T) / len(S)
            vals = [num(self.term(X, {**env, v: c}, now)) for c in S]
            if None in vals:
                return None
            if h == "++":
                return sum(vals)
            best = [c for c, x in zip(S, vals) if x == max(vals)]
            return best[0] if len(best) == 1 else None
        vals = [self.term(y, env, now) for y in a]
        if None in vals:
            return None
        x = vals[0] if vals else None
        if h == "#":
            return len(x) if isinstance(x, frozenset) else None
        if h == "^":  # событие множества с наибольшим концом
            evs = [self.evt(y) for y in x] if isinstance(x, frozenset) else [None]
            if not evs or None in evs or any(e.end is None for e in evs):
                return None
            best = [e for e in evs if e.end == max(e.end for e in evs)]
            return best[0].id if len(best) == 1 else None
        if h == "×":
            return vals[0] * vals[1] if None not in map(num, vals) else None
        if h == "~":  # терм-интервал [a; b]; интервал или событие на месте момента — его начало
            lo, hi = self.startpt(vals[0]), self.startpt(vals[1])
            return None if lo is None or hi is None or lo > hi else Iv(lo, hi)
        if h == "+":
            s = self.startpt(x)
            return None if s is None or num(vals[1]) is None else s + vals[1]
        if h == "ζ":  # сутки UTC day(t0)+n
            d = math.floor(self.m.t0 / 86400) + int(x)
            return Iv(d * 86400.0, (d + 1) * 86400.0)
        if h in COMPUTED:
            e = self.evt(x)
            if h == "χ101":
                return e.start if e else x.a if isinstance(x, Iv) else None
            if h == "χ114":
                return e.end if e else x.b if isinstance(x, Iv) else None
            return e.end - e.start if e and e.end is not None else None
        key = (h, tuple(vals))
        if not a and key not in self.m.funcs:
            return h  # константа без записи в модели (χ374, χ387) — сама себя
        return at(self.m.funcs.get(key), now)

    def theta(self, v):
        """θ v R — обсуждаемый: m.focus[σ], если R задаёт сорт v (lang.implied_sorts) и R на нём истинен;
        иначе единственный объект с R. None — не определён (нет фокуса, R не T, не единственный, R = U)."""
        k = id(v)
        if k not in self.theta_memo:
            self.theta_memo[k] = None  # защита от цикла
            R, f = v.restr, self.m.focus
            sorts = implied_sorts(v, R.items)
            if sorts:
                hits = [d for d in {f[s] for s in sorts if s in f} if self.lst(R, {v: d}, self.m.t0) == T]
            else:
                hits = list(self.members(v, R, {}, self.m.t0) or ())
            self.theta_memo[k] = hits[0] if len(hits) == 1 else None
        return self.theta_memo[k]

    # ------------------------------------------------ оракул
    def oracle(self, n, env):
        if not self.m.oracle:
            return F
        the = {v: x for v in self.vars_of(n) if v.kind == "the" and (x := self.theta(v)) is not None}
        return T if self.m.oracle.get(self.key(n, {**the, **env})) else F  # определённое θ — значением в ключе

    def key(self, n, env):
        """Ключ оракула — canon подформулы n со значениями свободных переменных (θ — описанием). Подформула
        нормализуется сама по себе, как и в нормализаторе (сведения извне в аргумент оракула не идут), с умолчанием
        времени своей позиции. Значение — Var вида val: константа (is_const) с меткой-именем, но без области и
        без разбора: так одинаково нормализуются и переменная записи, и имя, подставленное p_enum в каноне."""
        free = {v: env[v] for v in self.vars_of(n) if v in env}
        k = (id(n), frozenset((id(v), label(x)) for v, x in free.items()))
        if k not in self.keys:
            vals = {}  # одно значение — один узел (как одно имя): повтор конъюнкта склеивается
            for v, x in free.items():
                if label(x) not in vals:
                    if label(x) in self.named:  # имя записи/заголовка — имя и в ключе (как подставляет p_enum)
                        vals[label(x)] = Name(label(x))
                        continue
                    w = vals[label(x)] = Var("val", label(x))
                    if (e := self.evt(x)) is not None:  # значение — событие: это знает и θ с φ в рестрикторе
                        w.restr = Lst([App(e.kind, [w] + [Var("ex") for _ in e.args])], "θ")
            sub = copy.deepcopy(n, {id(v): vals[label(x)] for v, x in free.items()})
            ctx = self.ctx[id(n)]
            c = Clause("$" if ctx == "future" else None)  # умолчание времени позиции: $ — future, γ — none
            if c.act:
                c.r = At()
            c.body = Lst([sub] if ctx != "none" else [App("γ", [Lst([sub], "γ")])], "clause")
            m = Msg([c], self.msg.names, strict=False)
            try:
                normalize(m)
                self.keys[k] = render(m)
            except LangError as e:  # после подстановки подформула вырождена: ключ — её значение ⊤ (тавтология,
                # тривиальный интервал доверия) или ⊥ (противоречие, пустой интервал), а не недонормализованная запись
                # и не текст отказа: и то и другое зависит от исходной формы (какой из атомов выродился первым)
                self.keys[k] = "⊤" if "тавтология" in str(e) or "тривиальный" in str(e) else "⊥"
        return self.keys[k]


# ---------------------------------------------------------------- случайная модель
BYTES = ("B:0", "B:1", "B:2")


class RandomOracle(dict):
    """Оракул случайной модели: явные записи, иначе — случайный bool, детерминированный по (seed, ключ).
    Равносильные записи дают один ключ (canon), значит, и одно значение — это и проверяется."""

    def __init__(self, seed):
        super().__init__()
        self.seed = seed

    def __bool__(self):
        return True

    def get(self, key, default=None):
        return super().get(key, random.Random(f"{self.seed}|{key}").random() < .5)


def slot_sorts(sl):
    return AGENT.split("|") if sl == "a" else sl.split("|") if sl[0] == "σ" else []


def random_model(seed: int, codes: set[str]) -> Model:
    """Детерминированная по seed маленькая модель: ≤4 объекта на сорт, ≤6 событий, случайный оракул,
    фокус сорта — объект или (реже) подмножество сорта.
    codes — коды записи; имена заголовка из него (токены записи) — всегда в своём сорте (≤ 4)."""
    rng = random.Random(seed)
    t0 = 864000.0 + rng.randrange(0, 86400, 60)
    toks, codes = codes, sorted(c for c in codes if c in CODES)
    hdr = {}
    for n, s in default_header().items():
        hdr.setdefault(s, []).append(n)
    need = {c for c in codes if c[0] == "σ"} | {s for s, ns in hdr.items() if toks.intersection(ns)}
    for c in codes:
        for sl in CODES[c][0]:
            need.update(slot_sorts(sl))
    sorts = {}
    for i, s in enumerate(sorted(need)):
        named = sorted(hdr.get(s, []))
        k = rng.choice([0, 1, 2, 3, 4, 4])
        got = [n for n in named if n in toks][:4]  # модель согласна с заголовком: имена записи — в своём сорте
        k = max(k, len(got))
        rest = [n for n in named if n not in got] + [f"o{i}.{j}" for j in range(3)]
        sorts[s] = set(got + rng.sample(rest, min(k - len(got), len(rest))))
    objs = sorted(set().union(*sorts.values()))
    kinds = [c for c in codes if c[0] == "φ"]
    ids = [f"e{i}" for i in range(rng.randint(1, 6) if kinds else 0)]

    def pool(sl, own=None):
        if sl == "e":
            return [i for i in ids if i != own] or ids
        if sl == "r":
            return ["@"]
        if sl == "b":
            return list(BYTES)
        if sl == "v":
            return ["χ374", "χ387"]
        if sl == "*":
            return objs + ids
        return sorted(set().union(*(sorts.get(s, set()) for s in slot_sorts(sl))))

    def value(code):
        res, d = CODES[code][1], CODES[code][2]
        if res is None:
            return rng.random() < .6
        if res == "n":
            return rng.choice({"unit": [0, .1, .4, .5, .9, 1], "angle": [0, 10, 200, 350], "int": [0, 1, 3, 1000],
                               "nonneg": [0, .12, .5, 1, 3, 5, 9, 10, 137, 300, 21600]}.get(d, [-1, 0, 1, 137]))
        if res == "t":
            return rng.choice([t0 + rng.randrange(-86400, 2 * 86400, 3600), Iv(t0 - 86400, t0)])
        if res == "k":
            return rng.choice(kinds) if kinds else None
        if res == "s":
            return frozenset(rng.sample(objs + ids, rng.randint(0, min(3, len(objs + ids)))))
        p = pool(res)
        return rng.choice(p) if p else None

    events = []
    for i in ids:
        k = rng.choice(kinds)
        pools = [[frozenset(rng.sample(objs, rng.randint(0, min(3, len(objs)))))] if sl == "s" else pool(sl, i)
                 for sl in CODES[k][0][1:]]
        if not all(pools):  # пустой сорт места: событий такого вида в модели нет (сигнатура кода — часть карточки)
            continue
        start = t0 + rng.randrange(-2 * 86400, 86400, 600)
        end = None if start < t0 and rng.random() < .15 else start + rng.choice([.5, 60, 300, 1200, 3600])
        events.append(Event(i, k, tuple(rng.choice(p) for p in pools), start, end))
    funcs = {}
    for c in codes:
        slots = CODES[c][0]
        if c[0] != "χ" or c in COMPUTED or c == "χ231" or not slots:
            continue
        rows = list(product(*(pool(sl) for sl in slots)))
        rng.shuffle(rows)
        rows.sort(key=lambda r: sum(x not in toks for x in r))  # сначала строки с именами записи
        for row in rows[:8]:
            if rng.random() < .8:
                ent = [(-math.inf, value(c))]
                if rng.random() < .3:
                    ent.append((t0 - rng.randrange(1, 86400), value(c)))
                funcs[(c, row)] = ent
    focus = {}
    for s in sorted(sorts):
        if sorts[s] and rng.random() < .7:
            focus[s] = rng.choice(sorted(sorts[s])) if rng.random() < .7 else \
                frozenset(rng.sample(sorted(sorts[s]), rng.randint(0, len(sorts[s]))))
    for k in kinds:
        evs = [e.id for e in events if e.kind == k]
        if evs and rng.random() < .5:
            focus[k] = rng.choice(evs)
    return Model(t0=t0, sorts=sorts, events=events, funcs=funcs, focus=focus, oracle=RandomOracle(seed),
                 horizon=t0 + 2 * 86400)

"""Task 7: покрытие и корректность нормализатора — склейка пар, равносильность, конфлюэнтность."""
import itertools
import math
import os
import pathlib
import random
import re
import time
import unittest

from translator import canon
from translator.holds import Event, Model, holds, random_model
from translator.lang import VARS, LangError, lex, load_enc, parse, wild

from tests.test_holds import m19

REF = load_enc()
INF = math.inf
DAY = 86400.0
PAIRS = [tuple(ln.split(" ≡ ")) for ln in (pathlib.Path(__file__).parent / "data" / "kanon_pairs.txt")
         .read_text().splitlines() if ln and not ln.startswith("#")]


VERBOSE = os.environ.get("THETA_VERBOSE") == "1"


def codes(s):
    return {t for _, t in lex(s)}


class Gen:
    """Случайная небольшая формула для проверки правил N, которых wild не порождает.
    2–6 свободных ∃ (всего ≤ 8 имён), ν / конъюнкция / скобки, α ω θ ε, →, =, сравнения событий и моментов,
    # и ++, ∈ ω (p_compr), ^ ω (χ231), θ с σ-рестриктором (p_sorts), имена заголовка, κ под оракулом,
    дубликаты конъюнкта с другой областью ∃. Task 10c: λ (момент, интервал, ζ, событие, ~ a b), «или» по именам,
    событие против момента (и терм-событие ^ S). Каждая связка — своим новым именем."""
    ATOMS = ["φ387 {x} _ _", "φ374 {x} _ _", "φ404 {x} {y}", "χ257 {x} {y}", "χ358 {x}", "σ130 {x}", "χ244 {x}",
             "< {x} {y}", "≤ {x} {y}", "= {x} {y}", "< χ462 {x} 60", "> χ303 {x} 3", "= χ303 {x} 3",
             "< χ114 {x} t0", "≥ χ114 {x} t0", "≤ χ114 {x} t0", "< {x} t0", "≥ χ101 {x} t0", "ξ {x} {y}",
             "χ257 {x} tests/", "φ329 {x} A README", "φ361 {x} C main.py", "χ244 ^ ω {z} (φ387 {z} _ {x})",
             "< {x} + t0 3600", "≤ {x} ζ 0", "> {x} ζ -1", "< χ114 {x} χ114 ζ -1", "< ^ ω {z} (φ374 {z} _ _) ζ 0",
             "≥ χ101 {x} ~ ζ -1 t0", "λ t0 χ358 {x}", "λ ζ -1 χ358 {x}", "λ {x} χ358 {y}", "λ ~ ζ -1 ζ 0 χ244 {x}",
             "λ ~ + t0 -600 t0 χ244 {x}", "λ + ζ -1 21600 χ244 {x}", "λ 3600 > χ303 {x} 3", "λ {x} (λ t0 χ358 {y})",
             "ν (ν = {x} README ν = {x} main.py)", "= {x} log.txt", "φ329 _ A {x}", "≥ χ420 {x} 350", "≤ χ420 {x} 10"]
    THETAS = ["θ σ130", "θ {z} (σ130 {z} χ257 {z} tests/)", "θ {z} (σ404 {z} ≥ χ433 {z} .5)", "θ {z} (φ387 {z} _ _)"]
    LAMBDAS = ["t0", "ζ -1", "ζ 0", "3600", "+ ζ -1 43200", "~ + ζ -1 3600 t0", "~ ζ -1 ζ 0", "{x}", "χ172 χ169 {x}"]

    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.free = self.rng.sample("вджлэюя", self.rng.randint(2, 6))
        # у свободных ∃ — атом-генератор на верхнем уровне, кроме ≤ 2 «голых»: без него ∃ перебирает весь
        # универсум (6 таких имён — десятки секунд holds); голые остаются с областью внутри ν и α
        self.bare = self.rng.sample(self.free, min(len(self.free), self.rng.randint(0, 2)))
        self.fresh = list("цш")  # ≤2 связки: три вложенных ω α θ по универсуму — десятки секунд holds

    def new(self):
        return self.fresh.pop() if self.fresh else None

    def var(self, scope):
        r = self.rng
        if r.random() < .08 and self.fresh:
            return r.choice(self.THETAS).format(z=self.new())
        return r.choice(scope)

    def atom(self, scope):
        a = self.rng.choice(self.ATOMS)
        if "{z}" in a:
            z = self.new()
            if z is None:
                return self.atom(scope)
            a = a.replace("{z}", z)
        return a.format(x=self.var(scope), y=self.var(scope))

    def item(self, scope, d):
        r, k = self.rng, self.rng.random()
        if d <= 0 or k < .4:
            return self.atom(scope)
        if k < .52:
            return f"ν ({self.conj(scope, d - 1)})"
        if k < .58:
            return f"({self.conj(scope, d - 1)})"
        if k < .64:  # точный дубликат ν(X) ν(X) над голыми ∃ (p_dedupe не должен сдвигать их область)
            sc = self.bare or scope
            if r.random() < .4:  # дубликат с _: ∃x F(x) ∧ ∃y F(y) ≡ ∃x F(x) (I1)
                x = r.choice([a for a in self.ATOMS if "_" in a and "{z}" not in a]).format(x=r.choice(scope), y=r.choice(scope))
                return f"{x} {x}"
            x = " ".join(r.choice([a for a in self.ATOMS if "{z}" not in a]).format(x=r.choice(sc), y=r.choice(sc))
                         for _ in range(r.randint(1, 2)))
            return f"ν ({x}) ν ({x})"
        z = self.new()
        if z is None:
            return self.atom(scope)
        if k < .70:  # дубликат с другой областью ∃: F(y) и (ε z F(z)), часто под ν
            f = self.item(scope, d - 1)
            y = next((v for v in scope if re.search(rf"(?<![^ (]){v}(?![^ )])", f)), None)
            g = f if y is None else re.sub(rf"(?<![^ (]){y}(?![^ )])", z, f)
            return f"{f} (ε {z} {g})"
        if k < .79:
            return f"(α {z} ({self.conj([z] + scope, d - 1, 1)}) {self.conj([z] + scope, d - 1)})"
        if k < .86:
            return f"{r.choice('=<>≤≥')} # ω {z} ({self.conj([z] + scope, d - 1)}) {r.randint(0, 2)}"
        if k < .90:
            w = self.new()
            if w is None:
                return f"≤ ++ {z} ({self.conj([z] + scope, d - 1)}) χ303 {z} 5"
            return f"= # ω {z} (∈ {z} ω {w} ({self.conj([w] + scope, d - 1)})) {r.randint(0, 2)}"
        if k < .93:
            return f"κ S ({self.conj(scope, d - 1)})"  # под оракулом: ключ RandomOracle обязан пережить canon
        if k < .96:
            return f"λ {r.choice(self.LAMBDAS).format(x=r.choice(scope))} ({self.conj(scope, d - 1)})"
        return f"(ε {z} {self.conj([z] + scope, d - 1)})"

    def conj(self, scope, d, hi=2):
        return " ".join(self.item(scope, d) for _ in range(self.rng.randint(1, hi)))

    GENS = ["φ387 {x} _ _", "φ374 {x} _ _", "σ130 {x}", "χ257 {x} tests/", "φ404 {x} _", "σ332 {x}", "χ358 {x}"]

    def formula(self):
        r = self.rng
        gens = " ".join(r.choice(self.GENS).format(x=v) for v in self.free if v not in self.bare)
        if r.random() < .12 and self.fresh:  # условное поручение
            z = self.new()
            return f"! {self.conj(self.free, 1)} (→ {z} (φ374 {z} _ _) {self.conj([z] + self.free, 1)})"
        return (r.choice(["", "", "", "! "]) + self.conj(self.free, 2, 3) + " " + gens).strip()


def random_formulas(n, start=0, gen=Gen):
    """Допустимые формулы подряд с seed = start, start+1, … (недопустимые — по canon — отбрасываются)."""
    seed = start
    while n:
        s, seed = gen(seed).formula(), seed + 1
        try:
            canon(s)
        except LangError:
            continue
        n -= 1
        yield s


class Yes(dict):
    """Оракул «всё истинно»: модальности и ξ не мешают свидетелю."""

    def __bool__(self):
        return True

    def get(self, key, default=None):
        return True


def targets():
    """Модели-свидетели для эталонов, которые на случайных моделях всегда ложны."""
    t3, y = 10 * DAY + 3600.0, 9 * DAY + 100.0
    srv = [f"s{i}" for i in range(8)]
    car = lambda c, hue: {("χ459", (c, "door")): [(-INF, 5)], ("χ446", (c,)): [(-INF, 0)],  # noqa: E731
                          ("χ433", (c,)): [(-INF, .7)], ("χ420", (c,)): [(-INF, hue)]}
    return {
        "M03": Model(t3, {"σ358": {"B"}, "σ345": {"/src", "/dst"}, "σ332": {"a", "b", "c"}},
                     [Event("e", "φ316", ("B", frozenset("abc"), "/src", "/dst"), y, y + .5)], {}),
        "M04": Model(1000.0, {"σ358": {"A"}}, [Event("b", "φ156", ("A", "o"), 100.0, 300.0),
                                               Event("d", "φ169", ("b",), 150.0, 160.0),
                                               Event("c", "φ404", ("b",), 300.0, 300.5)], {}, oracle=Yes()),
        "M09": Model(1000.0, {"σ231": {"dc"}, "σ329": {"Frankfurt am Main"}, "σ185": {"db1"}}, [],
                     {("χ316", ("dc", "Frankfurt am Main")): [(-INF, True)], ("χ316", ("db1", "dc")): [(-INF, True)]}),
        # два автомобиля подходят под рестриктор: θ — обсуждаемый (фокус), а не единственный
        "M10": Model(1000.0, {"σ387": {"Иван"}, "σ404": {"car1", "car2"}, "σ114": {"bld"}}, [],
                     {("χ417", ("Иван", "car1")): [(-INF, True)], ("χ143", ("bld",)): [(-INF, "door")],
                      **car("car1", 350), **car("car2", 10)}, focus={"σ404": "car1", "σ114": "bld"}),
        "M12": Model(1000.0, {"σ215": set(srv)}, [], {("χ358", (x,)): [(-INF, True)] for x in ("s0", "s1", "s6")},
                     focus={"σ215": frozenset(srv[:5])}),
        "M17": Model(t3, {"σ202": {"sys"}},
                     [Event(f"q{i}", "φ202", ("u", "sys"), t3 - 1000 - 10 * i, t3 - 995 - 10 * i) for i in range(5)],
                     {("χ286", ("q0",)): [(-INF, True)], ("χ286", ("q1",)): [(-INF, True)]}, focus={"σ202": "sys"}),
        "M19": m19(10 * DAY, [1000.0, 1200.0, 1400.0]),
        "M27": Model(t3, {}, [Event("r", "φ228", ("R", "#42"), t3 - 60, t3 + 120)], {}, horizon=t3 + DAY),  # начато до t0
        "M32": Model(1000.0, {"σ358": {"S", "A"}, "σ172": {"b1", "b2", "b3"}},
                     [Event("d1", "φ273", ("S", "b1"), 100.0, 200.0), Event("d2", "φ273", ("S", "b2"), 300.0, 400.0),
                      Event("d3", "φ273", ("A", "b3"), 500.0, 600.0)],
                     {("χ488", ("d1", "@")): [(-INF, True)], ("χ488", ("d2", "@")): [(-INF, True)],
                      ("χ491", ("b1",)): [(200.0, True)], ("χ491", ("b2",)): [(400.0, True)],
                      ("χ491", ("b3",)): [(600.0, True), (700.0, False)],
                      **{("χ228", (b, "@")): [(-INF, True)] for b in ("b1", "b2", "b3")}}),
        "M33": Model(1000.0, {"σ358": {"A"}, "σ198": {"cmd"}}, [Event("e", "φ244", ("A", "cmd"), 100.0, 400.0)],
                     {("χ345", ("e",)): [(-INF, 137)]}, focus={"σ198": "cmd"}),
        "M35": Model(1000.0, {"σ358": {"R", "S", "F"}, "σ374": {"T9"}},
                     [Event("a", "φ358", ("R", "T9", "F"), 1100.0, 1101.0),
                      Event("d", "φ101", ("F", "T9"), 1200.0, 1201.0),
                      Event("n", "φ390", ("R", "S", "d"), 1300.0, 1301.0)], {}, horizon=5000.0),
        "M36": Model(1000.0, {"σ358": {"S"}, "σ260": {"c1"}}, [Event("h", "φ303", ("S",), 1100.0, 1200.0)], {},
                     focus={"σ260": "c1"}, oracle=Yes(), horizon=5000.0),
        "M39": Model(1000.0, {"σ358": {"B"}, "σ244": {"i1"}, "σ303": {"users"}},
                     [Event("e", "φ286", ("B", "i1"), 100.0, 200.0)], {("χ361", ("i1", "users")): [(-INF, True)]}),
    }


TARGETS = targets()
# контраст: компиляция и прогон перекрываются — ν ν < в д ≠ < в д, если ν над сравнением событий двойственна
OVERLAP = Model(1000.0, {"σ358": {"A"}}, [Event("c", "φ374", ("A", "x"), 100.0, 200.0),
                                         Event("t", "φ387", ("A", "y"), 150.0, 250.0)], {})


def models(s, n):
    """n случайных моделей по кодам записи, модели-свидетели и контраст."""
    return [random_model(seed, codes(s)) for seed in range(n)] + list(TARGETS.values()) + [OVERLAP]


def report(name, seen):
    both = [k for k, v in seen.items() if len(v) == 2]
    never = sorted(k for k, v in seen.items() if True not in v)
    if VERBOSE:
        print(f"\n{name}: оба значения у {len(both)}/{len(seen)}; True не встретился ({len(never)}): {never[:8]}")
    return len(both)


def rename(s, rng):
    p = list(VARS)
    rng.shuffle(p)
    m = dict(zip(VARS, p))
    return re.sub(rf"(?<![^ (])([{VARS}])(?![^ )])", lambda x: m[x[1]], s)


class TestNormalizer(unittest.TestCase):
    def test_pairs_file(self):
        self.assertGreaterEqual(len(PAIRS), 40)
        self.assertTrue(all(len(p) == 2 for p in PAIRS))

    def test_pairs_merge(self):
        for a, b in PAIRS:
            self.assertEqual(canon(a), canon(b), f"\n  {a}\n  {b}")

    def test_pairs_equivalent(self):
        """Пары, где расхождение целиком под оракулом (μ δ κ π η γ ψ ξ: M18, M21, M22, faset/signatura M24),
        здесь ничего не доказывают: ключ оракула — canon подформулы, и склеенные пары совпадают по построению.
        Их правила (p_time future, p_merge) проверяются по смыслу парами без оракула (M27 под ! и $)."""
        seen = {}
        for a, b in PAIRS:
            for m in models(a + " " + b, 50):
                x = holds(a, m)
                self.assertIs(x, holds(b, m), f"\n  {a}\n  {b}")
                seen.setdefault(a, set()).add(x)
        report("пары", seen)

    def test_targets_witness(self):
        for mid, m in TARGETS.items():
            self.assertIs(holds(REF[mid], m), True, mid)

    def test_rename_invariance(self):
        rng = random.Random(7)
        for mid, s in REF.items():
            for _ in range(20):
                r = rename(s, rng)
                self.assertEqual(canon(r), canon(s), f"{mid}: {r}")

    def test_confluence_10k(self):
        for mid, s in REF.items():
            c = canon(s)
            for seed in range(250):
                w = wild(s, seed)
                self.assertEqual(canon(w), c, f"{mid} seed {seed}: {w}")

    def test_normalizer_preserves_meaning(self):
        seen = {}
        for mid, s in REF.items():
            seen[mid] = {holds(s, m) for m in models(s, 50)}
            ms = models(s, 20)
            for seed in range(25):
                w = wild(s, seed)
                cw = canon(w)
                for i, m in enumerate(ms):
                    self.assertIs(holds(w, m), holds(cw, m), f"{mid} seed {seed} model {i}: {w}")
        self.assertGreaterEqual(report("эталоны", seen), 30)

    def test_event_order_negation(self):
        """ν над сравнением событий — отрицание, а не двойственное сравнение (task-2-report.md:33)."""
        m = OVERLAP
        lt, nlt, ge = "φ374 в _ _ φ387 д _ _ < в д", "φ374 в _ _ φ387 д _ _ ν < в д", "φ374 в _ _ φ387 д _ _ ≥ в д"
        self.assertEqual([holds(s, m) for s in (lt, nlt, ge)], [False, True, False])
        self.assertNotEqual(canon(nlt), canon(ge))
        self.assertEqual(canon("φ374 в _ _ φ387 д _ _ ν ν < в д"), canon(lt))
        a, b = "φ387 д _ _ α в (φ374 в _ _) ν < в д", "φ387 д _ _ ν (φ374 в _ _ < в д)"
        self.assertEqual(canon(a), canon(b))
        self.assertIs(holds(a, m), holds(b, m))
        self.assertEqual(canon("ν < χ114 в t0 φ374 в _ _"), canon("≥ χ114 в t0 φ374 в _ _"))  # моменты: ν < = ≥

    def test_rule_guards(self):
        """Границы новых правил: где переписывание меняло бы смысл, запись остаётся."""
        self.assertIn("∈", canon("= # ω в (∈ в ω ж (χ257 ж в)) 1"))           # {в | в ∈ {ж | ж часть в}}
        self.assertIn("t0", canon("! φ332 в A χ390 log.txt ≥ χ101 в t0"))      # начало после t0 — не умолчание
        self.assertIn("t0", canon("! φ332 в A χ390 log.txt ≥ в t0"))           # ≥ в t0 — о начале в
        with self.assertRaisesRegex(LangError, "пустой интервал"):              # past-граница в поручении: окно пусто
            canon("! φ332 в A χ390 log.txt < χ114 в t0")
        self.assertIn("t0", canon("! φ332 в A χ390 log.txt ≤ χ114 в t0"))      # конец ровно в t0 — допустимо
        self.assertIn("=", canon("φ345 _ в θ σ332 = в θ σ358"))                # равенство с θ не подставляется
        self.assertIn("σ404", canon("α в (σ404 в ≥ χ433 в .5) χ417 Иван в"))    # вне θ сорт по функции не снимается

    # контрпримеры ревью: p_eqvar уводил ∃ под ν; p_merge склеивал не α-эквивалентные счётчики
    REVIEW = ["= ж в ν (φ387 ж _ _)", "= ж в ν (χ257 ж ж)", "φ374 д _ _ = ж в ν (φ387 ж _ _ < д ж)",
              "≥ # ω в (χ257 в ж χ257 ж ж) 1 ≤ # ω л (χ257 ц л χ257 ц ц) 2",
              "≥ # ω в (χ257 в ж χ257 ж ж) 1 ν ≥ # ω л (χ257 ц л χ257 ц ц) 1",
              "= # ω в (χ257 в ж χ257 ж ж) 1 = # ω л (χ257 ц л χ257 ц ц) 1"]
    # найдены генератором (раздел «Исправления» отчёта)
    FOUND = ["! (ε щ (ε ш < χ114 ш t0 φ374 в _ _)) > χ303 д 3",               # p_flatten по выпавшим спискам
             "≥ χ101 д t0 > χ303 θ щ (= щ щ) 3", "= χ303 в 3 ν (= д д)",     # = a a: пустой список
             "(ε щ (α ш (χ244 д) ξ θ ц (χ358 ц) ж = д д))",                   # = a a: ∃д ушла в рестриктор
             "(α щ (ξ в щ) (α ш (ξ щ ш) ≥ χ114 л t0)) (ε ц = д ц)",           # p_eqvar: пропало «∃ y»
             "≥ # ω щ (≤ χ114 щ t0) 0 ν (≤ д д ≤ χ114 д t0) ≤ χ114 д t0",     # граница домена: U стало T
             "= χ303 ж 3 (α ш ((α ц (< д t0) χ244 ж)) ν (< л t0 φ374 д _ _))",  # α…ν → ν∃: ∃д ушла под ν
             # раунд 2
             "= ж д ν (χ257 ж ж) ν (χ257 в в)", "(ε д ν (χ257 д д)) ν (χ257 в в)",   # free_ids без binder
             "φ374 л _ _ = ж д ν (χ257 ж ж) ν (χ257 в в)", "χ257 л л = ж д ν (χ257 ж ж) ν (χ257 в в)",
             "(ε ш χ244 ^ ω ц (φ387 ц _ ш)) φ387 я _ _ ν (≤ χ114 д t0 > χ303 я 3)",  # χ231 _: ∃ш ушла в ω
             "! (α ц (χ257 ц э) = χ303 л 3) χ257 д д (→ ш (φ374 ш _ _) = ш э = э ш)",  # = несимметричен в dedupe
             # раунд 3: p_dedupe удалял точный дубликат, LCA общей ∃ уходила под ν
             "ν (φ404 д в) ν (φ404 д в)", "ν (φ387 в _ _) ν (φ387 в _ _)", "= ж д ν (φ404 ж в) ν (φ404 д в)",
             "ν (φ404 д в) ν (φ404 д в) φ387 в _ _", "? = χ303 д _",
             "ν (= ж э σ130 э) ν (= ж э σ130 э)",  # order(): перебор рендерил с устаревшим порядком ε
             # финальная волна: дубликат с ∃ и ∃ шире ν — не дубликат; ground-равенства; слияние λ
             "ε в ν (φ387 в _ _) ν (φ387 д _ _)", "ν (ν = README log.txt ν = main.py log.txt) φ387 в _ _",
             "λ ζ -1 (φ387 в _ _) λ ζ -1 (φ387 д _ _) χ244 в", "λ ζ -1 (ε в χ244 в) λ ζ -1 (χ244 д)"]
    POLICY = ("пустой интервал", "через →", "вырождается")  # отказы по правилам языка, а не правила N

    def test_rules_on_random_formulas(self):
        """Правила N на формулах, которых wild не порождает: смысл, идемпотентность, отказ только по правилу
        языка или на невыполнимом. Формулы с одним значением на всех моделях отбрасываются (их доля — VERBOSE)."""
        m3 = Model(1000.0, {"σ130": {"c", "l1", "l2"}}, [], {("χ257", (x, y)): [(-INF, True)] for x, y in
                                                            [("c", "c"), ("c", "l1"), ("c", "l2")]})
        t, kept, flat, kappa = time.perf_counter(), 0, 0, 0
        fixed = self.REVIEW + self.FOUND
        for s in itertools.chain(fixed, random_formulas(10 ** 6)):
            if kept >= 300 + len(fixed):
                break
            ms = [random_model(seed, codes(s)) for seed in range(20)] + [m3, OVERLAP]
            vals = [holds(s, m) for m in ms]
            try:
                c = canon(s)
            except LangError as e:  # отказ: по правилу языка или на невыполнимой записи
                if not any(p in str(e) for p in self.POLICY):
                    self.assertFalse(any(vals), f"{s}: {e}")
                continue
            self.assertEqual(canon(c), c, s)
            if len(set(vals)) < 2 and s not in fixed:
                flat += 1
                for m, x in zip(ms[:3], vals):  # дёшево: на трёх моделях
                    self.assertIs(x, holds(c, m), f"\n  {s}\n  {c}")
                continue
            kappa += "κ" in s  # ключ оракула (RandomOracle) — canon подформулы: обязан совпасть у записи и канона
            kept += 1
            for i, (m, x) in enumerate(zip(ms, vals)):
                self.assertIs(x, holds(c, m), f"model {i}\n  {s}\n  {c}")
        if VERBOSE:
            print(f"\nслучайные формулы: проверено по смыслу {kept}, из них с κ {kappa}, "
                  f"отброшено с одним значением {flat} ({flat / (kept + kappa + flat):.0%}), "
                  f"{time.perf_counter() - t:.1f} с")
        self.assertLess(time.perf_counter() - t, 30)

    def test_wild_of_canon_random(self):
        """Task 9b: один смысл — одна строка. Вариант wild канона случайной формулы склеивается в тот же канон
        (P7-1: α против ν∃), и wild не падает ни на каком каноне (P7-2)."""
        n = 0
        for s in random_formulas(400, start=10 ** 5):
            try:
                c = canon(s)
            except LangError:
                continue
            n += 1
            for seed in range(4):
                w = wild(c, seed)
                self.assertEqual(canon(w), c, f"seed {seed}\n  {s}\n  {w}")
        self.assertGreaterEqual(n, 300)

    def test_symmetric_above_cap(self):
        """Ревью: ξ по циклам C3+C4 (7! > 5000) — имена не влияют на canon: 40 переименований, один результат."""
        E, rng, out = [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 6), (6, 3)], random.Random(1), set()
        t = time.perf_counter()
        for _ in range(40):
            v = rng.sample(VARS, 7)
            es = E[:]
            rng.shuffle(es)
            out.add(canon(" ".join(f"ξ {v[a]} {v[b]}" for a, b in es)))
        self.assertEqual(len(out), 1, out)
        self.assertLess(time.perf_counter() - t, 2.0)

    def test_regular_graph_canon(self):
        """Ревью раунда 2: 4-регулярный граф на 10 вершинах (ξ в обе стороны, 40 атомов) — отсечение по равному
        цветному рендеру давало 2 canon; по доказанным автоморфизмам — один."""
        E = [(4, 9), (3, 7), (0, 2), (0, 5), (1, 6), (2, 5), (6, 8), (4, 5), (3, 9), (4, 8), (3, 6), (0, 1), (0, 7),
             (2, 4), (1, 2), (7, 9), (3, 8), (5, 8), (1, 7), (6, 9)]
        E += [(b, a) for a, b in E]
        rng, out = random.Random(1), set()
        for _ in range(10):
            v = rng.sample(VARS, 10)
            rng.shuffle(E)
            out.add(canon(" ".join(f"ξ {v[a]} {v[b]}" for a, b in E)))
        self.assertEqual(len(out), 1, out)

    def test_final_fixes_one_canon(self):
        """Финальная волна: дубликат конъюнкта с ∃ (I1, пара H13), слияние λ с одним Т (M4), равенство имён
        после p_enum (M7) — одна запись, смысл сохранён (holds)."""
        groups = [("φ345 _ A log.txt φ345 _ A log.txt", "φ345 _ A log.txt"),
                  ("α в (ν (ν = в T3 ν = в T7)) φ101 _ S в ν φ101 _ S T9 φ358 _ S T9 F",
                   "φ358 _ S T9 F ν φ101 _ S T9 α в (ν (ν = в T3 ν = в T7)) φ101 _ S в"),
                  ("λ ζ -1 χ358 db1 λ ζ -1 χ358 main", "λ ζ -1 (χ358 db1 χ358 main)"),
                  ("χ358 в ν (ν = в db1 ν = в main) ν = в db1", "χ358 main")]
        # свидетель H13 (S завершил T3 и T7, назначил T9 F, T9 не завершил): holds-проверка нетривиальна
        h13 = Model(1000.0, {"σ358": {"S", "F"}, "σ374": {"T3", "T7", "T9"}},
                    [Event("a", "φ101", ("S", "T3"), 100.0, 200.0), Event("b", "φ101", ("S", "T7"), 300.0, 400.0),
                     Event("c", "φ358", ("S", "T9", "F"), 500.0, 600.0)], {})
        self.assertTrue(all(holds(s, h13) for s in groups[1]))
        for group in groups:
            cs = {canon(s) for s in group}
            self.assertEqual(len(cs), 1, group)
            c = cs.pop()
            self.assertEqual(canon(c), c)
            self.assertLessEqual(c.count("φ358"), 1, c)
            for i, m in enumerate(models(group[0], 40)):
                for s in group:
                    self.assertIs(holds(s, m), holds(c, m), f"model {i}\n  {s}\n  {c}")

    def test_long_message_fast(self):
        """Review Focus 5: 9 переменных, 30 атомов, симметричные по перестановке имён."""
        v = "вджлцшщыэ"
        s = " ".join([f"φ387 {x} _ _ < χ462 {x} 60 χ244 {x}" for x in v] + ["ξ в э ξ д ж ξ л ц"])
        self.assertEqual(len(v), 9)
        self.assertEqual(len(parse(s).clauses[0].body.items), 30)
        t = time.perf_counter()
        c = canon(s)
        self.assertLess(time.perf_counter() - t, 2.0)
        self.assertEqual(canon(c), c)
        for seed in range(20):  # сверх потолка перебора порядок не зависит от входного
            self.assertEqual(canon(wild(s, seed)), c, seed)


if __name__ == "__main__":
    unittest.main()

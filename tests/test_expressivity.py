"""Task 10b: дыры выразимости и каноничности из ревью спеки — λ (значения в момент/на интервале), «или» по
именам, canon всегда разбирается, β как реакция в политике «через →». Пары п.2–3 — в data/kanon_pairs.txt."""
import math
import re
import unittest

from translator import canon
from translator.gloss import gloss
from translator.holds import Event, Model, holds, random_model
from translator.lang import LangError, parse, wild

from tests.test_normalizer import Gen, codes, random_formulas

INF, DAY = math.inf, 86400.0
T0 = 10 * DAY + 5 * 3600  # 05:00 сегодня (UTC)


def file_size(points):
    """Размер log.txt по шагам points [(с момента, байт)]."""
    return Model(T0, {"σ332": {"log.txt"}}, [], {("χ390", ("log.txt",)): [(-INF, "B:1")],
                                                 ("χ260", ("B:1",)): [(-INF, 7)] + points})


def latency(points):
    return Model(T0, {"σ202": {"sys"}}, [], {("χ329", ("sys",)): [(-INF, .1)] + points}, focus={"σ202": "sys"})


def down(points, events=()):
    return Model(T0, {"σ185": {"db1"}, "σ358": {"A"}}, list(events), {("χ358", ("db1",)): [(-INF, False)] + points})


class GenH(Gen):
    """Gen с именами заголовка: сорт имени (σ332 README), «или» по именам — для п.3 и п.4."""
    ATOMS = Gen.ATOMS + ["σ332 README", "σ358 A", "ν (ν = {x} README ν = {x} main.py)", "= {x} log.txt",
                         "φ329 _ A {x}", "(ε {z} χ358 {z} χ257 {x} {z} ν (ν = {z} README ν = {z} main.py))",
                         "(α {z} (ν (ν = {z} README ν = {z} log.txt)) ν (χ257 {z} {x}))",
                         "(ε {z} = {z} log.txt χ358 {z} ν φ329 {x} A {z})"]
    GENS = Gen.GENS + ["χ358 {x}", "σ332 {x}"]


class TestLambda(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(canon("λ ζ -1 χ358 db1"), "λ ζ -1 χ358 db1")
        for bad in ("λ ζ -1", "λ db1 χ358 db1", "ν λ ζ -1 χ358 db1 λ"):
            with self.assertRaises(LangError, msg=bad):
                parse(bad)

    def test_moment(self):
        """«в 06:00 вчера размер файла был 0»: значения — в момент T, а не в t0."""
        y06 = 9 * DAY + 6 * 3600
        s = "λ + ζ -1 21600 = χ260 χ390 log.txt 0"
        self.assertIs(holds(s, file_size([(y06 - 60, 0), (y06 + 60, 7)])), True)
        self.assertIs(holds("= χ260 χ390 log.txt 0", file_size([(y06 - 60, 0), (y06 + 60, 7)])), False)
        self.assertIs(holds(s, file_size([(y06 + 1, 0)])), False)
        self.assertIs(holds("λ χ202 @ χ358 db1", down([(-INF, True)])), False)    # момент не определён: U
        self.assertIs(holds("ν λ χ202 @ χ358 db1", down([(-INF, True)])), False)

    def test_interval(self):
        """«в каждый момент вчера задержка < 300 мс»: ∀ по моментам интервала (Клини: min)."""
        s = "λ ζ -1 < χ329 θ σ202 .3"
        self.assertIs(holds(s, latency([])), True)
        self.assertIs(holds(s, latency([(9 * DAY + 43200, .5), (9 * DAY + 43260, .1)])), False)  # пик вчера
        self.assertIs(holds(s, latency([(T0 - 600, .5), (T0 - 500, .1)])), True)                # пик сегодня
        self.assertIs(holds("ν " + s, latency([(9 * DAY + 43200, .5), (9 * DAY + 43260, .1)])), True)
        self.assertIs(holds(s, latency([(9 * DAY - 1, .5), (9 * DAY, .1)])), True)              # до начала суток

    def test_since_2am(self):
        """«с 02:00 сегодня до t0 всё время не отвечает»: число n — [t0−n; t0] (t0 − 02:00 = 10800 с)."""
        s = "λ 10800 χ358 db1"
        self.assertIs(holds(s, down([(10 * DAY + 7000, True)])), True)
        self.assertIs(holds(s, down([(10 * DAY + 7000, True), (T0 - 100, False), (T0 - 50, True)])), False)
        self.assertIs(holds(s, down([(10 * DAY + 7300, True)])), False)   # с 02:01:40
        self.assertIs(holds(s, down([(10 * DAY + 7000, True), (T0, False)])), False)  # t0 входит

    def test_event_interval(self):
        """Событие на месте T — интервал [начало; конец]; идущее в t0 — U."""
        run = lambda end: Event("e", "φ244", ("A", "c"), 1000.0, end)  # noqa: E731
        s = "φ244 в _ _ λ в χ358 db1"
        self.assertIs(holds(s, down([(500.0, True)], [run(2000.0)])), True)
        self.assertIs(holds(s, down([(500.0, True), (1500.0, False), (1600.0, True)], [run(2000.0)])), False)
        self.assertIs(holds("φ244 в _ _ ν λ в χ358 db1", down([(500.0, True)], [run(None)])), False)

    def test_nested_and_events(self):
        """Вложенный λ перекрывает внешний; время событий (φ) λ не сдвигает."""
        m = down([(T0 - 3600, True)])
        self.assertIs(holds("λ ζ -1 (λ t0 χ358 db1)", m), True)
        self.assertIs(holds("λ ζ -1 χ358 db1", m), False)
        ev = Event("e", "φ329", ("A", "README"), T0 - 100, T0 - 50)  # сегодня, до t0
        m = Model(T0, {"σ358": {"A"}, "σ332": {"README"}}, [ev], {})
        self.assertIs(holds("λ ζ -1 φ329 _ A README", m), True)

    def test_normalize(self):
        for a, b in [("λ t0 χ358 db1", "χ358 db1"), ("λ ζ -1 (λ ζ -1 χ358 db1)", "λ ζ -1 χ358 db1"),
                     ("λ ζ -1 φ329 _ A README", "φ329 _ A README"), ("λ ζ -1 (λ t0 χ358 db1)", "χ358 db1"),
                     ("λ + t0 0 χ358 db1", "χ358 db1"),
                     ("< χ462 в 5 λ ζ -1 χ358 db1 τ в ζ -1 φ387 в _ _",
                      "φ387 в _ _ τ в ζ -1 λ ζ -1 χ358 db1 < χ462 в 5")]:  # ранг: β < τ < λ < сравнения
            self.assertEqual(canon(a), b, a)
        # где снятие λ меняло бы смысл, λ остаётся: в β момент — начало события; T, зависящий от момента
        self.assertIn("λ t0", canon("φ215 в _ β в (λ t0 χ358 db1)"))
        self.assertEqual(canon("λ χ172 χ169 db1 (λ χ172 χ169 db1 χ358 db1)").count("λ"), 2)
        with self.assertRaisesRegex(LangError, "пустой интервал"):  # n < 0: [t0−n; t0] пуст, видно без модели
            canon("λ -5 φ329 _ A README")

    def test_rules_random(self):
        """Правила λ на случайных формулах: смысл (holds) и идемпотентность; wild канона склеивается."""
        TS = ["t0", "ζ -1", "ζ 0", "3600", "+ ζ -1 43200", "χ172 χ169 db1", "~ + ζ -1 3600 t0", "~ + t0 -600 t0"]
        kept = 0
        for k, s in enumerate(random_formulas(40, start=3 * 10 ** 5)):
            s = s.removeprefix("! ")
            T, T2 = TS[k % len(TS)], TS[(k // len(TS) + 1) % len(TS)]
            for x in (f"λ {T} ({s})", f"λ {T} (λ {T} ({s}))", f"λ {T} (λ {T2} ({s}))",
                      f"φ215 ы _ β ы (λ t0 ({s}))"):
                try:
                    c = canon(x)
                except LangError:
                    continue
                self.assertEqual(canon(c), c, x)
                self.assertEqual(canon(wild(c, k)), c, x)
                kept += 1
                for seed in range(6):  # с κ — тоже: ключ оракула (RandomOracle) обязан пережить canon
                    m = random_model(seed, codes(x))
                    self.assertIs(holds(x, m), holds(c, m), f"seed {seed}\n  {x}\n  {c}")
        self.assertGreater(kept, 100)

    def test_gloss(self):
        self.assertIn("в каждый момент", gloss("λ ζ -1 χ358 db1"))
        self.assertIn("в момент", gloss("λ + ζ -1 21600 χ358 db1"))
        self.assertIn("последних 10800 с", gloss("λ 10800 χ358 db1"))
        self.assertIn("at every moment", gloss("λ ζ -1 χ358 db1", "en"))
        self.assertIn("at the moment", gloss("λ + ζ -1 21600 χ358 db1", "en"))


class TestIntervalTerm(unittest.TestCase):
    """Раунд 1 (Ruling): терм-интервал ~ a b = [a; b]; формула ~ t a b — в позиции формулы."""

    def test_parse(self):
        for s in ("λ ~ + ζ 0 7200 t0 χ358 db1", "φ244 в _ _ τ в ~ + ζ 0 7200 t0", "? ~ χ329 θ σ202 .1 .2"):
            self.assertEqual(canon(s), s)
        self.assertEqual(len(parse("~ χ329 θ σ202 .1 .2").clauses[0].body.items[0].args), 3)  # формула
        for bad in ("χ358 ~ t0 t0", "λ ~ t0 χ358 db1"):
            with self.assertRaises(LangError, msg=bad):
                parse(bad)
        with self.assertRaisesRegex(LangError, "пустой интервал"):
            canon("λ ~ + ζ 0 7200 + ζ 0 3600 χ358 db1")

    def test_since_2am(self):
        """«с 02:00 сегодня до t0 сервер всё время не отвечает» (t0 = 05:00)."""
        s = "λ ~ + ζ 0 7200 t0 χ358 db1"
        self.assertIs(holds(s, down([(10 * DAY + 7200, True)])), True)
        self.assertIs(holds(s, down([(10 * DAY + 7201, True)])), False)   # 02:00 входит
        self.assertIs(holds(s, down([(10 * DAY + 7000, True), (T0 - 100, False), (T0 - 50, True)])), False)
        self.assertIs(holds(s, down([(10 * DAY + 7000, True), (T0, False)])), False)  # t0 входит
        ev = Event("e", "φ244", ("A", "c"), 10 * DAY + 8000, 10 * DAY + 9000)
        self.assertIs(holds("φ244 в _ _ τ в ~ + ζ 0 7200 t0", down([], [ev])), True)
        self.assertIs(holds("φ244 в _ _ τ в ~ + ζ 0 8500 t0", down([], [ev])), False)

    def test_empty_at_runtime(self):
        """a > b, не видимое без модели: интервал не определён (U), а не «истинно всегда»."""
        ev = Event("e", "φ244", ("A", "c"), 1000.0, 2000.0)
        for s in ("φ244 в _ _ λ ~ χ114 в χ101 в χ358 db1", "φ244 в _ _ ν λ ~ χ114 в χ101 в χ358 db1"):
            self.assertIs(holds(s, down([(-INF, True)], [ev])), False, s)

    def test_normalize(self):
        for a, b in [("λ ~ + t0 -10800 t0 χ358 db1", "λ 10800 χ358 db1"), ("λ ~ t0 t0 χ358 db1", "χ358 db1"),
                     ("φ244 в _ _ τ в ~ + t0 -60 t0", "φ244 в _ _ τ в 60"),
                     ("λ ~ + + ζ 0 3600 3600 t0 χ358 db1", "λ ~ + ζ 0 7200 t0 χ358 db1")]:
            self.assertEqual(canon(a), b, a)
        for a in ("λ ~ + t0 -10800 t0 χ358 db1", "φ244 в _ _ τ в ~ + t0 -60 t0"):
            for seed in range(20):
                m = random_model(seed, codes(a))
                self.assertIs(holds(a, m), holds(canon(a), m), a)

    def test_gloss(self):
        g = gloss("λ ~ + ζ 0 7200 t0 χ358 db1")
        self.assertIn("; t0 (момент отправки)]", g)
        self.assertNotIn("с начало", g)  # падеж: интервал печатается как [a; b]
        self.assertIn("; t0 (moment of sending)]", gloss("λ ~ + ζ 0 7200 t0 χ358 db1", "en"))


class TestCanonParses(unittest.TestCase):
    def test_header_sort_trivial(self):
        """п.4: σN имя из заголовка удаляется; если конъюнкция пустеет — формула тривиальна: отказ с причиной."""
        for s, why in [("ν σ332 README", "противоречие"), ("σ332 README", "тавтология"),
                       ("χ358 db1 ν (σ332 README)", "противоречие"), ("α в (σ332 README) χ358 в", "тавтология")]:
            with self.assertRaisesRegex(LangError, why, msg=s):
                canon(s)
        self.assertEqual(canon("$ @ σ332 README"), "$ @")
        self.assertEqual(canon("χ358 db1 σ332 README"), "χ358 db1")
        m = Model(T0, {"σ332": {"README"}}, [], {}, oracle={"-": True})  # ключ оракула после подстановки в := README
        self.assertIs(holds("α в σ332 κ S (σ332 в)", m), False)

    def test_ground_degenerate(self):
        """Последняя волна: тавтология под двумя ν подписана тавтологией (полярность — по цепочке absorb);
        непоглощённое равенство констант — отказ того же рода, один для любых имён (формы для ⊤ и ⊥ нет).
        Смысл: тавтология истинна, противоречие ложно на любой модели; ключ оракула не зависит от записи."""
        taut = ["ν (ν (= в log.txt σ332 в) ν χ358 db1)", "ν (ν σ332 log.txt ν φ345 _ A log.txt)",
                "ν (ν = db1 db1 ν χ358 db1)", "ν (ν = main main ν χ358 db1)", "= log.txt log.txt", "= 3 3",
                "= в log.txt = в log.txt", "ν ν = t0 t0"]
        contra = ["= README log.txt", "ν (ν = README log.txt ν = main.py log.txt) φ387 в _ _", "χ358 db1 ν = db1 db1",
                  "ν = 3 3 χ358 db1"]
        for s, why, val in [(s, "тавтология", True) for s in taut] + [(s, "противоречие", False) for s in contra]:
            with self.assertRaisesRegex(LangError, why, msg=s):
                canon(s)
            for seed in range(5):
                self.assertIs(holds(s, random_model(seed, codes(s))), val, f"{s} seed {seed}")
        self.assertEqual(canon("$ @ = db1 db1"), "$ @")
        self.assertEqual(canon("χ358 db1 = db1 db1"), "χ358 db1")
        # в := db1 / я := log.txt в ключе оракула: вырождение под κ (и двух атомов сразу — какой выродится первым,
        # зависит от записи) — один ключ ⊤/⊥ у записи и канона (фаззинг последней волны)
        for s in ("σ185 в κ S (ν ν = в db1)", "! κ S ((σ332 README = я log.txt)) σ332 в σ332 я",
                  # ⊤ в рестрикторе α при x не в теле: сначала ν∃ (p_neg), там ⊤ поглощается — как в канонической форме
                  "σ332 README κ S ((α ц (ν (ν = я README ν = я main.py)) λ + ζ -1 21600 χ244 ц χ358 д)) σ332 д χ257 я tests/ χ358 э"):
            for seed in range(20):
                m = random_model(seed, codes(s))
                self.assertIs(holds(s, m), holds(canon(s), m), f"{s} seed {seed}")

    def test_query_value_outside_universe(self):
        """Фаззинг последней волны: ? = T x ≡ ? T и при значении T вне конечного универсума судьи (фокус-подмножество,
        длительность): = x T с определённым T — генератор кандидата x, а не перебор универсума."""
        m = Model(T0, {"σ185": {"db1", "db2"}}, [Event("e", "φ387", ("A", "x"), T0 - 100, T0 - 40)], {},
                  focus={"σ185": frozenset({"db1", "db2"})})
        for s in ("? = θ σ185 _", "? = χ462 в _ φ387 в _ _", "= в χ462 д φ387 д _ _"):
            self.assertIs(holds(s, m), True, s)
            self.assertIs(holds(canon(s), m), True, s)
        self.assertIs(holds("? = χ462 в _ φ404 в _", m), False)  # T не определён: по-прежнему не истинно

    def test_name_in_comparison(self):
        """Имя — объект сорта: не число, не момент, не событие. В < > ≤ ≥ ~ и в = с термом известного вида — отказ
        с позицией. Согласуется с holds (до правки): cmp над именем — num(имя) = None → U, = число/момент/событие
        против строки — F; такое сравнение не бывает T. Переменные, числа, моменты, события — как прежде."""
        rej = ["< χ299 api web σ361 api σ361 web", "= χ299 api web σ361 api σ361 web", "< api web σ361 api σ361 web",
               "= χ114 в web σ361 web φ387 в _ _", "~ χ299 api 0 web σ361 api σ361 web", "≥ README 3", "= t0 README"]
        for s in rej:
            with self.assertRaisesRegex(LangError, r"имя '\w.*позиция", msg=s):
                canon(s)
        for s in ["σ361 web φ387 в _ _ = в web", "σ361 api < χ299 api .5", "φ387 в _ _ < χ114 в t0",
                  "= χ130 parse README", "σ361 web = χ299 api χ299 web σ361 api"]:
            self.assertEqual(canon(canon(s)), canon(s), s)

    def test_random_canon_parses(self):
        """Для формул генератора (с именами заголовка) canon разбирается, идемпотентен, сохраняет смысл,
        wild канона склеивается в тот же канон."""
        n, enum = 0, 0
        for s in random_formulas(200, start=4 * 10 ** 5, gen=GenH):
            c = canon(s)
            parse(c)
            self.assertEqual(canon(c), c, s)
            self.assertEqual(canon(wild(c, n)), c, s)
            eq = r"= \S+ (README|main\.py|log\.txt)"
            enum += bool(re.search(eq, s)) and not re.search(eq, c)  # «или» по именам раскрыто
            n += 1
            for seed in range(6):
                m = random_model(seed, codes(s))
                self.assertIs(holds(s, m), holds(c, m), f"seed {seed}\n  {s}\n  {c}")
        self.assertGreater(enum, 5)


def agree(test, a, b, n=120, both=False):
    """holds(a) == holds(b) на n случайных моделях (с RandomOracle); both — обе истинности встретились."""
    cs = codes(a) | codes(b)
    seen = set()
    for seed in range(n):
        m = random_model(seed, cs)
        x = holds(a, m)
        test.assertIs(x, holds(b, m), f"seed {seed}\n  {a}\n  {b}")
        seen.add(x)
    if both:
        test.assertEqual(seen, {True, False}, f"{a}: {seen}")


class TestReview10c(unittest.TestCase):
    """Ревью 10b: места φ считаются в начале события; аргумент оракула — самостоятельная формула; число на месте
    интервала — длительность; формы интервала ~ a b сводятся к одной."""

    def test_lambda_t0_in_event_slot(self):
        s = "φ374 в _ >> ж (σ361 ж λ t0 χ358 ж) χ299 ж"  # λ t0 под местом φ: там момент — начало события
        self.assertIn("λ t0", canon(s))
        agree(self, s, canon(s), 300)

    def test_oracle_arg_is_standalone(self):
        """Ключ оракула — canon подформулы: сведения извне (в — событие, умолчание времени) внутрь не идут."""
        self.assertEqual(canon("φ374 в _ _ κ A (< в t0)"), "φ374 в _ _ κ A < в t0")
        self.assertEqual(canon("κ A (φ374 в _ _ < в + t0 60)"), "κ A (φ374 в _ _ < χ114 в + t0 60)")
        self.assertIn("λ t0", canon("κ A (λ t0 χ358 db1)"))
        for s in ("φ374 в _ _ κ A (< в t0)", "φ374 в _ _ μ A (< в + t0 3600)", "φ374 в _ _ κ A (> в д) φ387 д _ _",
                  "φ374 в _ _ κ A (= в в χ358 в)", "! κ A (φ374 в _ _ ≥ χ114 в t0)", "ν (κ A (φ374 в _ _ ≥ χ114 в t0))",
                  "κ A (φ374 в _ _ < в t0)", "ε в κ A (= в в χ358 db1)", "φ374 в _ _ (ε д κ A (= д в φ387 д _ _))",
                  "φ374 в _ _ κ A (χ358 в) (ε д κ A (χ358 д) φ387 д _ _)"):
            agree(self, s, canon(s), 200)

    def test_lambda_number_is_duration(self):
        """Любое число на месте интервала λ/τ — [t0−n; t0], как у τ; синтаксис числа смысла не меняет."""
        agree(self, "λ × 2 1800 χ358 db1", "λ 3600 χ358 db1", 60, both=True)
        for s, why in [("λ -5 χ358 db1", "пустой интервал"), ("φ244 в _ _ τ в -5", "пустой интервал"),
                       ("λ ~ + t0 5 t0 χ358 db1", "пустой интервал"),
                       ("λ + 3600 0 χ358 db1", "месте вида m"), ("< χ114 в ~ 3600 7200", "месте вида m")]:  # число — не момент
            with self.assertRaisesRegex(LangError, why, msg=s):
                canon(s)

    def test_interval_one_form(self):
        pairs = [("λ ~ ζ -1 ζ 0 χ358 db1", "λ ζ -1 χ358 db1"), ("λ ~ ζ -1 + ζ -1 86400 χ358 db1", "λ ζ -1 χ358 db1"),
                 ("φ244 в _ _ λ ~ χ101 в χ114 в χ358 db1", "φ244 в _ _ λ в χ358 db1"),
                 ("λ ~ ζ -1 t0 φ329 _ A README", "φ329 _ A README"),
                 ("φ244 в _ _ φ387 д _ _ τ д ~ χ101 в χ114 в", "φ244 в _ _ φ387 д _ _ τ д в"),
                 ("λ ζ -1 ν λ t0 χ358 db1", "ν χ358 db1"),
                 ("φ374 в _ _ < ^ ω ж (φ374 ж _ _) t0", "φ374 в _ _ < χ114 ^ ω ж (φ374 ж _ _) t0"),
                 ("φ374 в _ _ ≥ χ101 в χ101 ζ -1 ≤ χ114 в χ114 ζ -1", "φ374 в _ _ τ в ζ -1"),
                 ("φ374 в _ _ < χ114 в χ114 ζ -1", "φ374 в _ _ < χ114 в ζ 0"),
                 ("φ374 в _ _ < χ114 в ~ ζ -1 t0", "φ374 в _ _ < χ114 в ζ -1"),
                 ("λ + χ101 ζ 0 7200 χ358 db1", "λ + ζ 0 7200 χ358 db1")]
        for a, b in pairs:
            self.assertEqual(canon(a), canon(b), a)
            agree(self, a, b, 60)
        self.assertIn("λ", canon("λ ~ + ζ 0 7200 t0 φ329 _ A README"))  # пуст при t0 < 02:00: λ остаётся


class TestReview10cRound2(unittest.TestCase):
    def test_value_named_like_literal(self):
        """N1: значение судьи с меткой имени записи/заголовка — имя (как подставляет p_enum): = a a, дубли."""
        for s in ("= д README κ S (χ358 д χ358 README)", "ε д ν (ν = д README ν = д main.py) κ S (χ358 д χ358 README)",
                  "= д log.txt λ ζ -1 (κ S (= д log.txt χ257 л в))", "= д README κ S (= д README χ358 д)"):
            agree(self, s, canon(s), 120)

    def test_interval_start_everywhere(self):
        """N2: интервал на месте момента — его начало и в =, и в границах ~ t a b; canon сводит к одной форме."""
        ev = Event("e", "φ244", ("A", "c"), 9 * DAY, 9 * DAY + 60)  # началось ровно в 00:00 вчера
        m = Model(T0, {"σ358": {"A"}}, [ev], {})
        for s in ("φ244 в _ _ = χ101 в ζ -1", "φ244 в _ _ = χ101 в χ101 ζ -1", "φ244 в _ _ ~ χ101 в ζ -1 ζ 0",
                  "φ244 в _ _ ≥ χ101 в ζ -1 ≤ χ101 в ζ 0", "φ244 в _ _ = χ101 в ~ ζ -1 t0"):
            self.assertIs(holds(s, m), True, s)
        self.assertIs(holds("φ244 в _ _ ~ χ101 в ζ 0 ζ 1", m), False)
        pairs = [("φ244 в _ _ = χ101 в χ101 ζ -1", "φ244 в _ _ = χ101 в ζ -1"),
                 ("φ244 в _ _ ≥ χ101 в ζ -1 ≤ χ101 в ζ 0", "φ244 в _ _ ~ χ101 в ζ -1 ζ 0"),
                 ("φ244 в _ _ ~ χ101 в χ101 ζ -1 χ114 ζ -1", "φ244 в _ _ ~ χ101 в ζ -1 ζ 0"),
                 ("≥ χ202 @ ζ -1 ≤ χ202 @ + t0 5 φ244 в _ _", "φ244 _ _ _ ~ χ202 @ ζ -1 + t0 5"),
                 ("λ × 2 1800 χ358 db1", "λ 3600 χ358 db1")]
        for a, b in pairs:
            self.assertEqual(canon(a), b, a)
            agree(self, a, b, 60)
        self.assertEqual(canon("φ244 в _ _ φ387 д _ _ ≥ д в ≤ д + t0 5"), "φ244 в _ _ φ387 д _ _ ≤ в д ≤ χ114 д + t0 5")  # события — не точки: τ/N4a, не ~
        for s in ("σ404 в ≥ χ420 в 350 ≤ χ420 в 10", "σ404 в ν (≥ χ420 в 200 ≤ χ420 в 10)", "σ404 в ≥ χ420 в 10 ≤ χ420 в 350"):
            self.assertNotIn("~", canon(s), s)  # угол: ~ при a > b — дуга через 0, слияние недопустимо
            agree(self, s, canon(s), 80)


class TestReactionOnset(unittest.TestCase):
    def test_beta_is_reaction(self):
        """п.5: онсет β _ F в теле — событие, т. е. реакция: условие — через →."""
        for s in ("! ε ж φ387 ж _ _ α в φ374 в _ _ β _ (χ244 ж)",
                  "! ε ж φ387 ж _ _ ν (ε в φ374 в _ _ ν β _ (χ244 ж))"):
            with self.assertRaisesRegex(LangError, "через →", msg=s):
                canon(s)
        c = canon("! α в φ374 в _ _ ν β _ (χ244 в)")  # запрет онсета — допустим
        self.assertEqual(canon(c), c)


if __name__ == "__main__":
    unittest.main()

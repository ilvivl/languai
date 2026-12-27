import math
import unittest

from translator import canon
from translator.holds import Event, Model, holds, random_model
from translator.lang import TIME_DEFAULTS, LangError, lex, load_enc, load_header, parse, time_defaults

REF = load_enc()
INF = math.inf


def codes(s):
    """Коды и имена записи — вход random_model."""
    return {t for _, t in lex(s)}


def m01(end):
    return Model(t0=1000.0, sorts={"σ358": {"A"}, "σ332": {"log.txt"}},
                 events=[Event("e1", "φ332", ("A", "B:log"), 900.0, end)],
                 funcs={("χ390", ("log.txt",)): [(-INF, "B:log")]})


def m19(t0, durs, active=True, period=21600.0, other=(), running=True):
    """Расписание S1 (вид φ198, период period); запуски по нему длились durs, один идёт в t0; other — чужие бэкапы."""
    p, S = 21600.0, ("S1",)
    st = [t0 - 100 - (len(durs) + running - i) * p for i in range(len(durs) + running)]
    ev = [Event(f"b{i}", "φ198", ("A", "x"), s, s + d) for i, (s, d) in enumerate(zip(st, durs))]
    if running:
        ev.append(Event("run", "φ198", ("A", "x"), st[-1], None))
    ev += [Event(f"o{i}", "φ198", ("A", "y"), t0 - 5000, t0 - 5000 + d) for i, d in enumerate(other)]
    fn = {("χ534", S): [(-INF, True), (t0 - 50, active)], ("χ518", S): [(-INF, period)], ("χ521", S): [(-INF, "φ198")]}
    fn.update({("χ547", (e.id, "S1")): [(-INF, True)] for e in ev if not e.id.startswith("o")})
    return Model(t0, {"σ505": {"S1"}}, ev, fn)


class TestHolds(unittest.TestCase):
    def test_m01_true_false(self):
        self.assertIs(holds(REF["M01"], m01(950.0)), True)
        self.assertIs(holds(REF["M01"], m01(1005.0)), False)   # конец после t0
        self.assertIs(holds(REF["M01"], m01(None)), False)     # идёт в t0

    def test_m08_negation(self):
        m = Model(t0=1000.0, sorts={"σ358": {"C"}, "σ332": {"main.py"}}, events=[], funcs={})
        self.assertIs(holds(REF["M08"], m), True)
        m.events.append(Event("e0", "φ361", ("C", "main.py"), 1100.0, 1200.0))  # после t0 — не в счёт
        self.assertIs(holds(REF["M08"], m), True)
        m.events.append(Event("e1", "φ361", ("C", "main.py"), 10.0, 20.0))
        self.assertIs(holds(REF["M08"], m), False)

    def test_m11_forall(self):
        def model(runs):
            fn = {("χ257", (t, "tests/")): [(-INF, True)] for t in ("t1", "t2")}
            ev = []
            for i, (t, ok, end) in enumerate(runs):
                ev.append(Event(f"e{i}", "φ387", ("B", t), end - 10, end))
                fn[("χ244", (f"e{i}",))] = [(-INF, ok)]
            return Model(t0=1000.0, sorts={"σ130": {"t1", "t2"}, "σ345": {"tests/"}, "σ358": {"B"}},
                         events=ev, funcs=fn)

        good = [("t1", False, 100.0), ("t1", True, 200.0), ("t2", True, 300.0)]
        self.assertIs(holds(REF["M11"], model(good)), True)                         # последний прогон t1 успешен
        self.assertIs(holds(REF["M11"], model(good[:2])), False)                    # t2 без прогона
        self.assertIs(holds(REF["M11"], model(good + [("t1", False, 400.0)])), False)  # последний t1 упал
        self.assertIs(holds(REF["M11"], model(good + [("t2", False, 1500.0)])), True)  # после t0 не считается

    def test_m34_order(self):
        def model(costs, main_change=None):
            ev, fn = [], {}
            for i, (start, c) in enumerate(costs):
                ev.append(Event(f"c{i}", "φ260", ("R", "api"), start, start + 1))
                fn[("χ303", (f"c{i}",))] = [(-INF, c)]
            if main_change is not None:
                ev.append(Event("g", "φ257", ("R", "main"), main_change, main_change + 1))
            return Model(t0=1000.0, sorts={"σ358": {"R"}, "σ101": {"api"}, "σ299": {"main"}},
                         events=ev, funcs=fn, horizon=5000.0)

        before = [(100.0, 50)]                                    # до t0 — не в счёт поручения
        self.assertIs(holds(REF["M34"], model(before + [(1100.0, 4), (1200.0, 5)])), True)
        self.assertIs(holds(REF["M34"], model(before + [(1100.0, 5), (1200.0, 6)])), False)
        self.assertIs(holds(REF["M34"], model(before + [(1100.0, 9)], main_change=500.0)), True)
        self.assertIs(holds(REF["M34"], model(before + [(1100.0, 9)], main_change=2000.0)), False)
        self.assertIs(holds(REF["M34"], model([(1100.0, 4), (9000.0, 50)])), True)  # после horizon не видно

    def test_empty_sort(self):
        m = Model(t0=1000.0, sorts={"σ361": set(), "σ130": set()}, events=[], funcs={})
        self.assertIs(holds("α в σ361 χ404 _ в", m), True)
        self.assertIs(holds("= # ω в (σ130 в) 0", m), True)
        self.assertIs(holds("σ361 _", m), False)

    def test_undefined_is_false_even_under_negation(self):
        m = Model(t0=1000.0, sorts={"σ332": {"config.yaml"}}, events=[], funcs={})
        for s in ("= χ260 χ390 config.yaml 0", "ν = χ260 χ390 config.yaml 0",
                  "< χ260 χ390 config.yaml 5", "ν < χ260 χ390 config.yaml 5"):
            self.assertIs(holds(s, m), False, s)
        m.funcs[("χ390", ("config.yaml",))] = [(-INF, "B:c")]
        m.funcs[("χ260", ("B:c",))] = [(-INF, 0)]
        self.assertIs(holds(REF["M02"], m), True)
        self.assertIs(holds("ν < χ260 χ390 config.yaml 5", m), False)
        self.assertIs(holds("ν ≥ χ260 χ390 config.yaml 5", m), True)

    def test_undefined_restrictor_kleene(self):
        R0 = "(σ332 в = χ260 χ390 в 0)"            # у f3 нет содержимого: рестриктор U
        def model(changed):
            fn = {("χ390", ("f1",)): [(-INF, "B1")], ("χ390", ("f2",)): [(-INF, "B2")],
                  ("χ260", ("B1",)): [(-INF, 0)], ("χ260", ("B2",)): [(-INF, 0)]}
            ev = [Event(f"e{f}", "φ361", ("C", f), 10.0, 20.0) for f in changed]
            return Model(1000.0, {"σ358": {"C"}, "σ332": {"f1", "f2", "f3"}}, ev, fn)
        # неопределённое не делает утверждение истинным: Клини, вершина U → False
        self.assertIs(holds(f"α в {R0} φ361 _ C в", model(["f1", "f2"])), False)
        self.assertIs(holds(f"α в {R0} φ361 _ C в", model(["f1", "f2", "f3"])), True)  # f3 изменён: R→B = T
        self.assertIs(holds(f"α в {R0} φ361 _ C в", model(["f1"])), False)
        # счёт: множество {x | R} при R = U для какого-то x не определено, # — тоже (и под ν)
        for s in (f"= # ω в {R0} 2", f"= # ω в {R0} 3", f"ν = # ω в {R0} 2"):
            self.assertIs(holds(s, model([])), False, s)
        self.assertIs(holds("= # ω в (σ332 в = χ260 χ390 в 0) 1",
                            Model(1000.0, {"σ332": {"f1", "f2"}}, [], {
                                ("χ390", ("f1",)): [(-INF, "B1")], ("χ390", ("f2",)): [(-INF, "B2")],
                                ("χ260", ("B1",)): [(-INF, 0)], ("χ260", ("B2",)): [(-INF, 5)]})), True)

    def test_forall_exists_duality(self):
        a = "α в (σ332 в = χ260 χ390 в 0) φ361 _ C в"
        b = "ν (σ332 в = χ260 χ390 в 0 ν φ361 _ C в)"
        for seed in range(20):
            m = random_model(seed, codes(a))
            self.assertIs(holds(a, m), holds(b, m), seed)
        m = Model(1000.0, {"σ358": {"C"}, "σ332": {"f1", "f3"}}, [Event("e", "φ361", ("C", "f1"), 10.0, 20.0)],
                  {("χ390", ("f1",)): [(-INF, "B1")], ("χ260", ("B1",)): [(-INF, 0)]})  # f3: рестриктор U
        self.assertIs(holds(a, m), False)
        self.assertIs(holds(b, m), False)

    def test_theta_focus(self):
        m = Model(t0=1000.0, sorts={"σ202": {"api", "web"}}, events=[], funcs={
            ("χ329", ("api",)): [(-INF, .5), (900.0, .13)], ("χ329", ("web",)): [(-INF, .13)]})
        self.assertIs(holds(REF["M14"], m), False)          # нет обсуждаемой системы
        m.focus["σ202"] = "api"
        self.assertIs(holds(REF["M14"], m), True)           # значение в t0, а не начальное

    def test_oracle(self):
        m = Model(t0=1000.0, sorts={}, events=[], funcs={})
        self.assertIs(holds(REF["M21"], m), False)
        m.oracle[REF["M21"]] = True
        self.assertIs(holds(REF["M21"], m), True)
        # свободные переменные подформулы подставляются значениями: ξ e2 e1
        m = Model(t0=1000.0, sorts={"σ358": {"A"}}, funcs={}, events=[
            Event("e1", "φ156", ("A", "o"), 100.0, 200.0), Event("e2", "φ169", ("e1",), 150.0, 160.0),
            Event("e3", "φ404", ("e1",), 190.0, 200.0)])
        self.assertIs(holds(REF["M04"], m), False)
        m.oracle["ξ e2 e3"] = True
        self.assertIs(holds(REF["M04"], m), True)

    def test_time_sets_rules(self):
        t0 = 10 * 86400 + 3600.0
        y = 9 * 86400 + 100.0                                           # вчера (ζ -1)
        cp = lambda s, e: Model(t0, {"σ358": {"B"}, "σ345": {"/src", "/dst"}, "σ332": {"a", "b", "c"}},
                                [Event("e", "φ316", ("B", frozenset("abc"), "/src", "/dst"), s, e)], {})
        self.assertIs(holds(REF["M03"], cp(y, y + .5)), True)
        self.assertIs(holds(REF["M03"], cp(y, y + 2)), False)            # дольше 1 с
        self.assertIs(holds(REF["M03"], cp(t0 - 100, t0 - 99.5)), False)  # сегодня, а не вчера
        rv = lambda e: Model(t0, {}, [Event("r", "φ228", ("R", "#42"), t0 + 60, e)], {})
        self.assertIs(holds(REF["M27"], rv(t0 + 120)), True)
        self.assertIs(holds(REF["M27"], rv(10 * 86400 + 64800.0)), False)  # ровно 18:00 — не «до»

    def test_random_model_deterministic(self):
        c = codes(" ".join(REF.values()))
        self.assertEqual(random_model(7, c), random_model(7, c))
        self.assertNotEqual(random_model(7, c), random_model(8, c))
        m = random_model(7, c)
        self.assertTrue(all(len(v) <= 4 for v in m.sorts.values()))
        self.assertLessEqual(len(m.events), 6)

    def test_random_models_not_trivial(self):
        for mid in ("M08", "M15", "M07", "M16", "COUNT"):
            s = REF.get(mid, "= # ω в (σ361 в χ358 в) 1")
            got = {holds(s, random_model(seed, codes(s))) for seed in range(50)}
            self.assertEqual(got, {True, False}, mid)

    def test_all_40_evaluate(self):
        for mid, s in REF.items():
            for seed in range(10):
                m = random_model(seed, codes(s))
                m.oracle["-"] = True                       # заставить строить ключи оракула
                self.assertIsInstance(holds(s, m), bool, mid)

    # ------------------------------------------------ Task 3: время
    def test_t0_term(self):
        s = "! ≥ χ101 в t0 φ332 в A χ390 log.txt"  # < χ114 в t0 в утверждении — умолчание, canon его снимает
        c = canon(s)
        self.assertIn("t0", c.split())
        self.assertEqual(canon(c), c)
        fin = lambda t0, end: Model(t0, {"σ358": {"A"}, "σ332": {"log.txt"}},
                                    [Event("e", "φ332", ("A", "B:log"), t0 + 10, end)],
                                    {("χ390", ("log.txt",)): [(-INF, "B:log")]})
        r = "! φ332 в A χ390 log.txt < χ114 в + t0 60"         # t0 — момент отправки, а не константа
        self.assertIs(holds(r, fin(1000.0, 1030.0)), True)
        self.assertIs(holds(r, fin(1000.0, 1090.0)), False)
        self.assertIs(holds(r, fin(5000.0, 5030.0)), True)
        self.assertIs(holds(r, fin(1000.0, 1060.0)), False)    # «до» строго: <
        for bad in ("φ332 _ t0 χ390 log.txt",):                # t0 — момент, не объект
            self.assertRaises(LangError, parse, bad)
        self.assertRaises(LangError, load_header, "σ332 t0")   # имя t0 зарезервировано

    def test_running_event_excluded(self):
        t0 = 10 * 86400.0
        model = lambda dur2: m19(t0, [1000.0, 1000.0, dur2])    # последний запуск идёт в t0
        self.assertIs(holds(REF["M19"], model(1000.0)), True)
        self.assertIs(holds(REF["M19"], model(5000.0)), False)   # тело проверяется у завершённых

    # ------------------------------------------------ Task 5: действующее расписание (M19)
    T0 = 10 * 86400.0

    def test_m19_active_schedule_true(self):
        self.assertIs(holds(REF["M19"], m19(self.T0, [1000.0, 1200.0, 1400.0])), True)    # один запуск идёт в t0
        self.assertIs(holds(REF["M19"], m19(self.T0, [])), True)                          # прошлых запусков нет — тело пусто
        self.assertIs(holds(REF["M19"], m19(self.T0, [1000.0], other=[1800.0])), True)    # чужой бэкап не в счёт

    def test_m19_long_run_false(self):
        self.assertIs(holds(REF["M19"], m19(self.T0, [1000.0, 1800.0, 1200.0])), False)
        self.assertIs(holds(REF["M19"], m19(self.T0, [600.0])), False)                    # короче 15 мин

    def test_star_removed(self):
        for bad in ("* в σ361 5 χ358 в", "! * в φ198 в _ _ 21600 ~ χ462 в 900 1500"):
            with self.assertRaises(LangError, msg=bad):
                parse(bad)

    def test_kind_only_in_equality(self):
        for bad in ("~ φ198 1 2", "< φ198 1", "! φ332 в A φ198 в", "χ534 φ198"):
            with self.assertRaises(LangError, msg=bad):
                parse(bad)
        self.assertEqual(canon("= χ521 в φ198"), "= χ521 _ φ198")

    def test_random_model_gives_kind_slot(self):
        s = REF["M19"]
        c = codes(s)
        self.assertTrue(any(holds(s, random_model(i, c)) for i in range(200)))
        self.assertTrue(all(isinstance(k, str) for m in (random_model(i, c) for i in range(30))
                            for (h, _), v in m.funcs.items() if h == "χ521" for _, k in v))

    def test_m19_inactive_false(self):
        self.assertIs(holds(REF["M19"], m19(self.T0, [1000.0], active=False)), False)
        self.assertIs(holds(REF["M19"], m19(self.T0, [1000.0], period=3600.0)), False)    # другой период

    def test_fn_value_at_event_start(self):
        def m(change):
            mod = m01(950.0)
            mod.funcs[("χ390", ("log.txt",))].append((change, "B:new"))
            return mod
        self.assertIs(holds(REF["M01"], m(920.0)), True)    # изменён в середине разбора
        self.assertIs(holds(REF["M01"], m(960.0)), True)    # изменён после разбора, до t0
        self.assertIs(holds(REF["M01"], m(899.0)), False)   # изменён до начала: разбиралось другое

    def test_window_by_end(self):
        t0 = 10 * 86400 + 3600.0
        rv = lambda s, e: Model(t0, {}, [Event("r", "φ228", ("R", "#42"), s, e)], {}, horizon=t0 + 86400)
        self.assertIs(holds(REF["M27"], rv(t0 - 60, t0 + 120)), True)     # начато до t0, конец в окне
        self.assertIs(holds(REF["M27"], rv(t0 - 120, t0 - 60)), False)    # конец до t0
        self.assertIs(holds("! φ228 в R \"#42\"", rv(t0 + 60, t0 + 2 * 86400)), False)  # конец за horizon

    def test_m32_unfixed_at_t0(self):
        def model(b3_fixed_now):
            ev = [Event("d1", "φ273", ("S", "b1"), 100.0, 200.0), Event("d2", "φ273", ("S", "b2"), 300.0, 400.0),
                  Event("d3", "φ273", ("A", "b3"), 500.0, 600.0)]                # b3 чинили вне поручения
            fn = {("χ488", ("d1", "@")): [(-INF, True)], ("χ488", ("d2", "@")): [(-INF, True)],
                  ("χ491", ("b1",)): [(200.0, True)], ("χ491", ("b2",)): [(400.0, True)],
                  ("χ491", ("b3",)): [(600.0, True), (700.0, b3_fixed_now)]}         # и снова сломали в 700
            fn.update({("χ228", (b, "@")): [(-INF, True)] for b in ("b1", "b2", "b3")})
            return Model(1000.0, {"σ358": {"S", "A"}, "σ172": {"b1", "b2", "b3"}}, ev, fn)
        self.assertIs(holds(REF["M32"], model(False)), True)   # в t0 не устранён, хотя исправлялся
        self.assertIs(holds(REF["M32"], model(True)), False)

    def test_time_defaults_table_complete(self):
        want = {**dict.fromkeys(["assert", "?", "%", "&", "θ-restrictor"], "past"),
                **dict.fromkeys(["!", "$", "?alt", "μ-arg", "η-arg"], "future"),
                **dict.fromkeys(["β", "α-body", "ω-body", "++-body", "π", "κ", "δ", "ν"], "inherit")}
        self.assertEqual({k: TIME_DEFAULTS[k] for k in want}, want)
        self.assertTrue({"→-trigger", "→-body", "fn-value"} <= TIME_DEFAULTS.keys())
        self.assertTrue(set(TIME_DEFAULTS.values()) <= {"past", "future", "inherit", "none"})
        seen = set()
        for mid, s in REF.items():
            for kind, pos, ctx in time_defaults(parse(s)):
                self.assertIn(pos, TIME_DEFAULTS, mid)
                self.assertIn(ctx, ("past", "future", "none"), mid)
                seen.add(pos)
        self.assertTrue({"assert", "!", "ν", "θ-restrictor"} <= seen)

    # ------------------------------------------------ Task 4: правило «всякий раз» →
    @staticmethod
    def m25(crossings, launches, t0=1000.0):
        """Загрузка CPU сервиса в фокусе: .5, в каждый момент crossings поднимается до .95, через 50 с падает."""
        cpu = [(-INF, .5)]
        for c in crossings:
            cpu += [(c, .95), (c + 50, .5)]
        ev = [Event(f"x{i}", "β", (), c, c) for i, c in enumerate(crossings)]  # моменты для β
        ev += [Event(f"l{i}", "φ185", ("R", "svc"), s, s + 10) for i, s in enumerate(launches)]
        return Model(t0, {"σ358": {"R"}, "σ361": {"svc"}}, ev, {("χ299", ("svc",)): cpu},
                     focus={"σ361": "svc"}, horizon=5000.0)

    def test_m25_two_crossings_two_reactions(self):
        self.assertIs(holds(REF["M25"], self.m25([1100.0, 1300.0], [1110.0, 1310.0])), True)

    def test_m25_two_crossings_one_reaction(self):
        self.assertIs(holds(REF["M25"], self.m25([1100.0, 1300.0], [1110.0])), False)  # второе окно пусто

    def test_m25_two_reactions_one_crossing(self):
        self.assertIs(holds(REF["M25"], self.m25([1100.0, 1300.0], [1110.0, 1150.0, 1310.0])), False)
        self.assertIs(holds(REF["M25"], self.m25([1100.0], [1110.0, 1150.0])), False)  # последнее окно — до horizon

    def test_m25_crossing_not_level(self):
        m = self.m25([1100.0], [1110.0])
        m.funcs[("χ299", ("svc",))] = [(-INF, .5), (1100.0, .95)]   # пересёк и остался выше: одна реакция
        self.assertIs(holds(REF["M25"], m), True)
        m.funcs[("χ299", ("svc",))] = [(-INF, .95)]                  # выше всё время: пересечения нет
        self.assertIs(holds(REF["M25"], m), True)
        m.events.append(Event("l9", "φ185", ("R", "svc"), 1200.0, 1210.0))
        self.assertIs(holds(REF["M25"], m), True)                    # нет срабатывания — нет обязанности

    def test_past_trigger_does_not_activate_m25(self):
        self.assertIs(holds(REF["M25"], self.m25([900.0], [])), True)

    @staticmethod
    def m35(assign=None, done=None, notify=None):
        ev = []
        if assign is not None:
            ev.append(Event("a", "φ358", ("R", "T9", "F"), assign, assign + 1))
        if done is not None:
            ev.append(Event("d", "φ101", ("F", "T9"), done, done + 1))
        if notify is not None:
            ev.append(Event("n", "φ390", ("R", "S", "d"), notify, notify + 1))
        return Model(1000.0, {"σ358": {"R", "S", "F"}, "σ374": {"T9"}}, ev, {}, horizon=5000.0)

    def test_past_assignment_does_not_fulfil_m35(self):
        self.assertIs(holds(REF["M35"], self.m35(900.0, 1200.0, 1300.0)), False)

    def test_m35_notify_after_completion(self):
        self.assertIs(holds(REF["M35"], self.m35(1100.0, 1200.0, 1300.0)), True)
        self.assertIs(holds(REF["M35"], self.m35(1100.0, 1200.0)), False)          # без уведомления
        self.assertIs(holds(REF["M35"], self.m35(1100.0, 1200.0, 1150.0)), False)  # уведомил до завершения
        self.assertIs(holds(REF["M35"], self.m35(1100.0)), True)                   # F ещё не завершил: ждать

    # ------------------------------------------------ Task 6: θ — m.focus[σ], сорт над множеством
    HDR = "σ156 Q1 Q2 Q3\nσ215 web1 web2 web3\nσ332 a.txt b.txt c.txt"

    def test_m12_m20_m23_multi_name_header(self):
        hdr = load_header(self.HDR)
        self.assertEqual([n for n, c in hdr.items() if c == "σ332"], ["a.txt", "b.txt", "c.txt"])
        for mid in ("M12", "M20", "M23"):
            parse(REF[mid], hdr)
        # M12: обсуждаемое множество из 5 серверов, ровно 2 не отвечают
        srv = [f"s{i}" for i in range(8)]
        m = Model(1000.0, {"σ215": set(srv)}, [], {("χ358", (x,)): [(-INF, True)] for x in ("s0", "s1", "s6")},
                  focus={"σ215": frozenset(srv[:5])})
        self.assertIs(holds(REF["M12"], m, hdr), True)
        m.focus["σ215"] = frozenset(srv[3:])                     # другое множество: не отвечает один s6
        self.assertIs(holds(REF["M12"], m, hdr), False)
        m.focus["σ215"] = frozenset(srv[:4])                     # мощность не 5: θ не определена
        self.assertIs(holds(REF["M12"], m, hdr), False)
        m.focus["σ215"] = frozenset(srv[:4] + ["Иван"])           # не все элементы — серверы
        self.assertIs(holds(REF["M12"], m, hdr), False)
        # M20: оракул γ видит значение θ — обсуждаемый запрос
        m = Model(1000.0, {"σ156": {"Q1", "Q2"}}, [], {}, focus={"σ156": "Q1"},
                  oracle={canon("γ (φ130 в _ Q1 = # χ185 в 0)", hdr): True})
        self.assertIs(holds(REF["M20"], m, hdr), True)
        m.focus["σ156"] = "Q2"
        self.assertIs(holds(REF["M20"], m, hdr), False)
        m.oracle[canon("γ (φ130 в _ Q2 φ404 _ в)", hdr)] = True  # для Q2: может упасть
        m.oracle[canon("γ (φ130 в _ Q2 = # χ185 в 0)", hdr)] = True
        self.assertIs(holds(REF["M20"], m, hdr), False)
        # M23: удалён обсуждаемый файл, а не другой
        m = Model(1000.0, {"σ358": {"S", "C"}, "σ332": {"a.txt", "b.txt"}},
                  [Event("e", "φ345", ("C", "a.txt"), 100.0, 200.0)], {}, focus={"σ332": "a.txt"})
        self.assertIs(holds(REF["M23"], m, hdr), True)
        m.focus["σ332"] = "b.txt"
        self.assertIs(holds(REF["M23"], m, hdr), False)

    def test_theta_without_sort_unique_object(self):
        """θ без атома сорта в рестрикторе — единственный объект с R (фокус не нужен)."""
        m = Model(1000.0, {"σ215": {"s1", "s2"}}, [], {("χ358", ("s1",)): [(-INF, True)]}, focus={"σ215": "s2"})
        s = "σ215 θ в χ358 в"                     # «тот, что не отвечает, — сервер»
        self.assertIs(holds(s, m), True)
        m.funcs[("χ358", ("s2",))] = [(-INF, True)]  # не отвечают двое: θ не определена
        self.assertIs(holds(s, m), False)


if __name__ == "__main__":
    unittest.main()

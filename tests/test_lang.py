import unittest

from translator.lang import LangError, canon, load_header, parse, selfcheck


class TestLang(unittest.TestCase):
    def test_selfcheck(self):
        self.assertGreaterEqual(selfcheck(), 639)

    def test_error_not_blamed_on_t0(self):
        """Фаззинг последней волны: любая ошибка разбора в записи с t0 подписывалась «имя 't0' не объявлено».
        Эта подпись — только когда ошибка сама о t0 (руководство 5.4: χ358 t0)."""
        with self.assertRaisesRegex(LangError, "^переменная ц связана повторно"):
            canon("(ε ц ≥ χ114 ц t0) (ε ц ≥ χ114 ц t0)")
        with self.assertRaisesRegex(LangError, "^имя 't0' не объявлено"):
            canon("χ358 t0")

    def test_alpha_under_order_rejected(self):
        for s in ("! α в φ101 в F T9 φ390 _ R S в", "! α в β в > χ299 θ σ361 .9 φ185 _ R θ σ361",
                  "! ν (ε в φ101 в F T9 ν φ390 _ R S в)"):  # последняя нормализуется в α
            with self.assertRaisesRegex(LangError, "через →", msg=s):
                canon(s)

    def test_order_policy_by_meaning(self):
        """Ревью 9b (Ruling): допустимость — функция смысла. Под ! «через →» — только ∀ по событию-триггеру x из D,
        если тело в позитивной полярности утверждает другое событие (реакцию) — в любой записи (α или ν∃).
        Свойства самого x и запреты событий допустимы в любой записи."""
        rej = [("! α в φ101 в F T9 φ390 _ R S в", "! ν (ε в φ101 в F T9 ν φ390 _ R S в)"),  # M35-реакция через α
               ("! α в (φ374 в _ _ ν (χ257 в tests/)) φ387 _ _ _", "! ν (ε в φ374 в _ _ ν (χ257 в tests/) ν φ387 _ _ _)")]
        for pair in rej:
            for s in pair:
                with self.assertRaisesRegex(LangError, "через →", msg=s):
                    canon(s)
        ok = [("! α в φ374 в _ _ < χ101 в t0", "! ν (φ374 в _ _ ≥ χ101 в t0)",  # свойство x: дуал = отрицание
               "! α в φ374 в _ _ ν ≥ χ101 в t0", "! ν (ε в φ374 в _ _ ≥ χ101 в t0)"),
              ("! α в (φ374 в _ _ ν (χ257 в tests/)) < в t0", "! ν (ε в φ374 в _ _ ν (χ257 в tests/) ν < в t0)"),
              ("! α в (φ374 в _ _) χ244 ж", "! ν (φ374 _ _ _ ν χ244 ж)"),
              ("! α в (φ374 в _ _) ν φ387 _ _ _", "! ν (φ374 _ _ _ φ387 _ _ _)"),  # запрет события
              ("! ν (ε в σ130 в α ж (φ387 ж _ _) < в ж)", "! α в σ130 в ε ж φ387 ж _ _ ν < в ж")]  # ∀в ∃ж
        for group in ok:
            cs = {canon(s) for s in group}
            self.assertEqual(len(cs), 1, group)
            c = cs.pop()
            self.assertEqual(canon(c), c)
        for s in ("! ν φ257 _ R main", "! ν (φ374 в _ _ χ244 в)"):  # «не допусти события» — не условие
            self.assertEqual(canon(canon(s)), canon(s))

    def test_alpha_under_order_allowed(self):
        for s in ("! α в (σ332 в φ329 _ A в) φ329 _ R в",           # x — файл, а не событие
                  "! ν (ε в σ332 в φ329 _ A в ν φ329 _ R в)",        # то же; нормализуется в α
                  "! φ358 _ R T9 F → в φ101 в F T9 α ж (φ390 ж R S в) < χ114 ж + χ114 в 3600"):  # α в окне →
            c = canon(s)
            self.assertEqual(canon(c), c, s)
        self.assertIn("! α в φ329 _ A в φ329 _ R в", canon("! ν (ε в σ332 в φ329 _ A в ν φ329 _ R в)"))

    def test_rule_trigger_must_be_event(self):
        for s in ("! → в σ332 в φ329 _ R в", "! → в φ329 _ A в φ329 _ R в"):  # в — файл
            with self.assertRaisesRegex(LangError, "x должно быть событием", msg=s):
                canon(s)

    def test_rule_rename_invariant(self):
        self.assertEqual(canon("! → ж φ101 ж F T9 φ390 _ R S ж"), canon("! → в φ101 в F T9 φ390 _ R S в"))

    # ------------------------------------------------ Task 6: регистр имён, сорт над множеством
    def test_header_double_sort(self):
        with self.assertRaisesRegex(LangError, "'A' объявлено дважды"):
            load_header("σ358 A\nσ387 A")
        self.assertEqual(load_header("σ358 A\nσ358 A")["A"], "σ358")  # тот же сорт — не ошибка

    def test_undeclared_name(self):
        with self.assertRaisesRegex(LangError, "имя 'build' не объявлено"):
            parse("φ329 _ A build")
        parse("φ329 _ A build σ332 build")                            # атом сорта в сообщении объявляет
        parse("φ329 _ A build", load_header("σ358 A\nσ332 build"))   # и заголовок тоже

    def test_sort_count_rejected(self):
        with self.assertRaisesRegex(LangError, "σ215 — сорт"):
            parse("= # σ215 ш 5")

    def test_term_kind_vs_slot(self):
        """§3: сорт (вид) составного терма сверяется с местом: число на месте события или деятеля, байты на месте
        файла, число против момента в сравнении — отказ с позицией; идемпотентность: × на месте сорта не
        сворачивается в число, а отвергается сразу."""
        names = load_header("σ358 A\nσ361 api web\nσ332 log.txt")
        for s in ("φ345 _ A χ390 log.txt", "φ345 χ462 _ A log.txt", "φ345 _ χ299 web log.txt", "< χ299 web t0",
                  "= χ299 × 2 21600 api", "≤ # ω в (χ358 в) t0", "τ в χ390 log.txt", "< + χ462 в 10 t0"):
            with self.assertRaisesRegex(LangError, r"вида .*\(позиция \d+\)", msg=s):
                canon(s, names)
        for s in ("= χ299 api × 2 .3", "< χ462 в 60 φ387 в _ _", "λ χ462 в χ358 api φ387 в _ _",
                  "< ^ ω в (φ387 в _ _) ζ 0", "χ244 χ231 θ σ130", "= χ260 χ390 log.txt 3"):
            canon(s, names)

    def test_sort_over_set(self):
        """σN v над переменной-множеством: «все элементы v — сорта σN»; атом не выбрасывается нормализатором."""
        s = "= # ω в (χ358 в ∈ в θ д (σ215 д = # д 5)) 2"
        self.assertIn("σ215 д", canon(s))


if __name__ == "__main__":
    unittest.main()

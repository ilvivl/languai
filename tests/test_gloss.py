import difflib
import itertools
import pathlib
import subprocess
import sys
import unittest

from translator import canon
from translator.dictionary import AGENT, CODES, DANGEROUS
from translator.gloss import gloss
from translator.lang import PAIRS, LangError, load_enc

from tests.test_normalizer import random_formulas

ENC = load_enc()
ROOT = pathlib.Path(__file__).resolve().parent.parent
M03 = ENC["M03"]  # … τ в ζ -1 … < χ462 в 1
M25 = ENC["M25"]  # … > χ299 θ д σ361 д .9 …

# пара знаков -> две записи, отличающиеся только этой парой, и слова, которыми выделено место различия
SIGNS = {
    ("<", "≤"): (M03, M03.replace("<", "≤"), ("строго", "включительно")),
    (">", "≥"): (M25, M25.replace(">", "≥"), ("строго", "включительно")),
    ("ζ -1", "ζ 1"): (M03, M03.replace("ζ -1", "ζ 1"), ("вчера", "завтра")),
    ("= … 0", "= … 1"): ("= # ω в φ101 в _ _ 0", "= # ω в φ101 в _ _ 1", ("ни одного", "ровно один")),
}


def sample(code):
    """Запись с одним атомом кода: места — _, формула — φ329 _ A README; функция — в = … 0."""
    slots, res = CODES[code][0], CODES[code][1]
    app = " ".join([code] + ["(φ329 _ A README)" if sl == "f" else "_" for sl in slots])
    if res == "k":
        return f"= φ329 {app}"
    return app if res is None else f"= {app} {PARTNER[res]}"


PARTNER = {"n": "0", "t": "t0", "*": "_", "s": "ω в (σ130 в)", "b": "χ390 _", "v": "χ387", "e": "χ231 _"}  # по виду значения


def changed(a, b):
    """Слова, которыми различаются две глоссы (место различия)."""
    wa, wb = a.split(), b.split()
    da, db = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, wa, wb, autojunk=False).get_opcodes():
        if op != "equal":
            da += wa[i1:i2]
            db += wb[j1:j2]
    return " ".join(da), " ".join(db)


def kinds(sl):
    """Что допустимо на месте: множество сортов или вид места; None — «*», допустимо всё."""
    if sl == "*":
        return None
    return set((AGENT if sl == "a" else sl).split("|"))


def same_signature(a, b):
    """Каждое место одного кода принимает аргументы, допустимые на соответствующем месте другого (сорта мест
    пересекаются, * пересекается со всем); результат — тот же."""
    (sa, ra), (sb, rb) = CODES[a][:2], CODES[b][:2]
    return ra == rb and len(sa) == len(sb) and all(
        kinds(x) is None or kinds(y) is None or kinds(x) & kinds(y) for x, y in zip(sa, sb))


def one_word_apart(a, b):
    """Глоссы карточек из ≥2 слов, различающиеся ровно одним словом на одном месте."""
    wa, wb = a.split(), b.split()
    return len(wa) == len(wb) >= 2 and sum(x != y for x, y in zip(wa, wb)) == 1


class TestGloss(unittest.TestCase):
    def test_gloss_deterministic_distinct(self):
        for lang in ("ru", "en"):
            gs = [gloss(s, lang) for s in ENC.values()]
            self.assertEqual(len(gs), 40)
            self.assertTrue(all(g.strip() for g in gs), lang)
            self.assertEqual(len(set(gs)), 40, lang)
            self.assertEqual(gs, [gloss(s, lang) for s in ENC.values()], lang)
        for a, b in PAIRS:  # глосса — функция canon-формы: две записи одного смысла дают одну глоссу
            self.assertEqual(gloss(a), gloss(b), a)

    def test_dangerous_pairs_marked(self):
        for pair in DANGEROUS:
            if pair in SIGNS:
                a, b, (ma, mb) = SIGNS[pair]
            else:
                a, b = map(sample, pair)
                ma = mb = ""
            ga, gb = gloss(a), gloss(b)
            self.assertNotEqual(ga, gb, pair)
            ca, cb = changed(ga, gb)
            self.assertIn(ma, ca, (pair, ga))
            self.assertIn(mb, cb, (pair, gb))
        for pair in SIGNS:
            self.assertIn(pair, DANGEROUS)

    def test_dangerous_code_pairs_complete(self):
        found = {(a, b) for a, b in itertools.combinations(sorted(CODES), 2)
                 if same_signature(a, b) and one_word_apart(CODES[a][4], CODES[b][4])}
        listed = {tuple(sorted(p)) for p in DANGEROUS}
        self.assertTrue(found, "ни одной пары — проверка ничего не ловит")
        self.assertLessEqual({("φ130", "φ156"), ("φ156", "φ228"), ("φ156", "φ387")}, found)  # ревью Task 8
        self.assertEqual(found - listed, set())

    def test_gloss_total(self):
        """Глосса определена на любой допустимой записи: вне LangError исключений нет (ревью: ^ над θ)."""
        self.assertIn("t0", gloss("< ^ θ д (σ215 д = # д 5) t0"))
        self.assertIn("резервное копирование", gloss("= χ521 θ σ505 φ198"))  # вид события — текстом карточки
        n = 0
        for s in random_formulas(300, start=8000):
            try:
                c = canon(s)
            except LangError:
                continue
            for lang in ("ru", "en"):
                self.assertTrue(gloss(c, lang), c)
            n += 1
        self.assertGreater(n, 200)

    def test_m35_variant_not_silent(self):
        self.assertIn("добиться, чтобы F завершил", gloss("! φ101 в F T9 φ358 _ R T9 F φ390 д R S в < в д"))
        self.assertIn("когда F завершит", gloss(ENC["M35"]))

    def test_time_and_quantifiers_explicit(self):
        g = gloss(ENC["M08"])  # ν φ361 _ C main.py — утверждение о прошлом
        self.assertIn("неверно, что", g)
        self.assertIn("до t0", g)
        g = gloss("! φ101 в F T9 φ358 _ R T9 F φ390 д R S в < в д")
        self.assertIn("[t0; горизонт]", g)
        self.assertIn("где в, д — некоторые", g)
        self.assertIn("для каждого", gloss(ENC["M11"]))
        self.assertIn("for every", gloss(ENC["M11"], "en"))

    def run_cli(self, *args, input=""):
        return subprocess.run([sys.executable, "-m", "translator", *args], input=input, capture_output=True,
                              encoding="utf-8", cwd=ROOT)

    def test_cli_roundtrip(self):
        r = self.run_cli(input=ENC["M01"] + "\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith(canon(ENC["M01"]) + "\n  ↳ "), r.stdout)
        r = self.run_cli("--en", input=ENC["M01"] + "\nφ417 _ A README\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("\nERR ", r.stdout)

    def test_cli_header_and_edges(self):
        """--header FILE: имена сорта из файла (users — σ143 в H, σ303 по умолчанию); с краёв строки снимается
        только перевод строки: NBSP — отказ ERR, код 1."""
        hdr = ROOT / "bench" / "blind2" / "header-H.txt"
        r = self.run_cli("--header", str(hdr), input="φ114 _ A users\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(r.stdout.startswith("φ114 _ A users\n  ↳ "), r.stdout)
        r = self.run_cli(input="φ114 _ A users\n")
        self.assertEqual((r.returncode, r.stdout[:4]), (1, "ERR "), r.stdout)
        r = self.run_cli(input="\u00a0" + ENC["M01"] + "\n")
        self.assertEqual((r.returncode, r.stdout[:4]), (1, "ERR "), r.stdout)
        self.assertNotIn("Traceback", r.stderr)

    def test_cli_invalid_utf8(self):
        """Невалидный UTF-8 на stdin — ERR строки и код 1, не traceback."""
        r = subprocess.run([sys.executable, "-m", "translator"], input=b"\xd1\x84 \xff\xfe\n" + ENC["M01"].encode() + b"\n",
                           capture_output=True, cwd=ROOT)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertTrue(r.stdout.startswith(b"ERR "), r.stdout)
        self.assertIn(canon(ENC["M01"]).encode(), r.stdout)  # следующая строка разобрана
        self.assertNotIn(b"Traceback", r.stderr)

    def test_gloss_or(self):
        self.assertIn(" или ", gloss("ν (ν χ358 db1 ν χ358 main)"))
        self.assertIn(" or ", gloss("ν (ν χ358 db1 ν χ358 main)", "en"))

    def test_cli_selfcheck(self):
        r = self.run_cli("--selfcheck")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout, r"^OK: \d+ asserts\n$")
        self.assertNotIn("Warning", r.stderr)


if __name__ == "__main__":
    unittest.main()

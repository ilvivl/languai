"""Task 9: алфавит сверен с UTS #39 (confusables.txt). Закрывает verdict §4 п.11.

Толкование «могут стоять в одной позиции» — по лексеру lang.classify. Позицию задаёт вид токена из одного знака:
op (αβγ…), svc (! ? $ … × → ; |), rel (= < > ≤ ≥ ~ ∈), blank (_), var (вджлцшщыэюя), num (цифры); буква-префикс кода σφχκ — свой вид.
  1. Знаки одного вида ядра взаимозаменяемы в разборе: у двух разных знаков одного вида скелеты обязаны различаться.
  2. Знаки разных видов лексер разводит, но подмена знака двойником другого вида не должна разбираться молча:
     test_swap_with_twin_rejected подменяет в эталонах каждый одиночный токен каждым двойником — ожидается LangError.
  3. Знаки внутри имён (латиница, кириллица, цифры; вид name или недопустимый одиночный знак) в одной позиции с любым
     другим знаком имени: двойники имён отсекает заголовок (load_header) по скелету всего имени.
"""
import collections
import re
import unittest

from translator import confusables
from translator.confusables import skeleton
from translator.lang import WL, LangError, canon, classify, load_enc, load_header, parse

PREFIXES = "σφχκ"


def kind(c):
    if c in PREFIXES:
        return "prefix"
    try:
        k = classify(c)[0]
    except LangError:
        return "name"  # знак встречается только внутри имён
    return "name" if k == "name" else k


def twins():
    g = collections.defaultdict(list)
    for c in sorted(WL - {" "}):
        g[skeleton(c)].append(c)
    return {a: [b for b in v if b != a] for v in g.values() for a in v if len(v) > 1}


class TestAlphabet(unittest.TestCase):
    def test_table_is_uts39(self):
        t = confusables.load()
        self.assertGreater(len(t), 5000)
        self.assertEqual((t["а"], t["σ"], t["×"]), ("a", "o", "x"))  # кир. а, σ, × — по таблице UTS
        self.assertEqual(skeleton("é"), skeleton("é"))  # NFD
        self.assertEqual(skeleton("ε"), "e")  # EXTRA переопределяет UTS (ε→ꞓ)
        self.assertEqual(skeleton("x260"), skeleton("χ260"))  # χ→x — дополнение к UTS (EXTRA)

    def test_no_confusable_pair_in_alphabet(self):
        for a, bs in twins().items():
            for b in bs:
                ka, kb = kind(a), kind(b)
                if ka == kb and ka != "name":
                    self.fail(f"{a!r} и {b!r}: один вид {ka}, скелеты равны")
                if ka == kb == "name":  # исключение: двойники в именах гасит заголовок по скелету имени
                    if "'" in a + b or "`" in a + b:
                        continue  # кавычки в имени возможны только в "…": токенизатор заголовка их не пропускает
                    with self.assertRaises(LangError, msg=(a, b)) as cm:
                        load_header(f"σ332 {a} {b}")
                    self.assertTrue(re.search("двойник", str(cm.exception)), (a, b, str(cm.exception)))

    def test_swap_with_twin_rejected(self):
        tw, n = twins(), 0
        for mid, s in load_enc().items():
            words = s.split(" ")
            for i, w in enumerate(words):
                for b in tw.get(w, ()):
                    m = " ".join(words[:i] + [b] + words[i + 1:])
                    n += 1
                    with self.assertRaises(LangError, msg=f"{mid}: {w!r} -> {b!r}"):
                        canon(m)
        self.assertGreater(n, 50)

    def test_explicit_swaps_rejected(self):
        # пары, которых нет в эталонах: в верно разбираемом образце подменяем знак двойником
        t1 = "ε в σ332 в φ329 _ A в"
        for tmpl, a, b in ((t1, "ε", "e"), (t1, "ε", "е"), (t1, "σ", "o"), (t1, "σ", "о"),
                           ("= χ260 χ390 config.yaml 0", "χ", "x"), ("= χ260 χ390 config.yaml 0", "χ", "х"),
                           ("φ329 _ A README", "φ", "ф"), ("= # ω ш (σ332 ш) 1", "ш", "w"),
                           ("= # ω в (σ332 в) 6", "6", "б")):
            canon(tmpl)  # образец верен
            self.assertIn(b, twins()[a], (a, b))
            with self.assertRaises(LangError, msg=(a, b)):
                canon(tmpl.replace(a, b))

    def test_message_declared_twins_rejected(self):
        for t in ("σ390 \u0410а σ390 Aa φ329 _ A README", "σ390 Aa σ390 \u0410а φ329 _ A README"):  # кир. А и лат. A
            with self.assertRaises(LangError) as cm:
                canon(t)
            self.assertIn("двойник", str(cm.exception))
            self.assertRegex(str(cm.exception), r"позиция \d+")

    def test_lookalike_input_rejected(self):
        ok = "= χ260 χ390 config.yaml 0"
        parse(ok)
        nbsp = ok.replace("yaml 0", "yaml\u00a00")
        shy = ok.replace("config", "con\u00adfig")
        for s, bad in ((ok.replace("χ260", "x260"), "x260"), (nbsp, "\u00a0"), (shy, "\u00ad")):
            with self.assertRaises(LangError, msg=ascii(s)) as cm:
                canon(s)
            self.assertIn(f"позиция {s.index(bad)})", str(cm.exception), ascii(s))


if __name__ == "__main__":
    unittest.main()

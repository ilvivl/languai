"""spec/theta.md: текст = код. Каждая строка блока ```theta — автотест canon."""
import pathlib, re, subprocess, sys, unittest

from bench.tokens import ntok
from translator.dictionary import parse_header
from translator.lang import OPS, RELS, SVC, LangError, canon, load_enc, load_header

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = ROOT / "spec" / "theta.md"
CORPUS = ROOT / "bench" / "corpus.md"
HOLDOUT = ROOT / "bench" / "corpus-holdout.md"
BLIND2 = ROOT / "bench" / "blind2"
GEN = ROOT / "tools" / "gen_spec_tables.py"
LEAK_OK = set()  # литералы корпуса, совпавшие с именами заголовка-примера (сейчас ни одного)


def blocks(text, lang):
    return re.findall(rf"^```{lang}\n(.*?)^```$", text, re.S | re.M)


def examples(text):
    return [ln for b in blocks(text, "theta") for ln in b.splitlines() if ln.strip()]


class TestSpec(unittest.TestCase):
    text = SPEC.read_text()

    def test_spec_examples(self):
        names = load_header(blocks(self.text, "theta-header")[0])
        ex = examples(self.text)
        self.assertGreaterEqual(len(ex), 60)
        for ln in ex:
            with self.subTest(ln):
                if ln.startswith("✗ "):
                    with self.assertRaises(LangError):
                        canon(ln[2:], names)
                elif " ≢ " in ln:
                    a, b = ln.split(" ≢ ")
                    self.assertNotEqual(canon(a, names), canon(b, names))
                else:  # a ≡ b ≡ … ≡ канон; одна запись — канон сама
                    *rest, last = ln.split(" ≡ ")
                    self.assertEqual(canon(last, names), last)
                    for a in rest:
                        self.assertEqual(canon(a, names), last, a)

    def test_spec_tables_fresh(self):
        for k in ("time", "dict"):
            self.assertIn(f"<!-- gen:{k} -->", self.text)
        r = subprocess.run([sys.executable, str(GEN), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_spec_size(self):
        n = ntok(self.text)
        print(f"\nspec/theta.md: {n} tok, {len(examples(self.text))} примеров")
        self.assertLessEqual(n, 8500)

    def test_spec_no_corpus_leak(self):
        leaks = sorted({f"{mid}: {s[i:i + 12]}" for mid, s in load_enc().items()
                        for i in range(len(s) - 11) if s[i:i + 12] in self.text})
        self.assertEqual(leaks, [])
        # литерал корпусов и имя заголовков слепого прогона — целым токеном нигде в спеке
        lits = {m for f in (CORPUS, HOLDOUT) for ln in f.read_text().splitlines() if ln.startswith("- Смысл:")
                for m in re.findall(r"`([^`]+)`", ln)}
        for h in BLIND2.glob("header-*.txt"):
            lits |= {n for n in parse_header(h.read_text()) if n not in ("S", "R")}
        lits -= LEAK_OK
        self.assertGreater(len(lits), 40)
        edge = r"A-Za-z0-9._/#\-А-яЁё"
        self.assertEqual(sorted(x for x in lits if re.search(rf"(?<![{edge}]){re.escape(x)}(?![{edge}])", self.text)), [])

    def test_spec_mentions_every_construct(self):
        toks = set()
        for ln in examples(self.text):
            toks |= set(ln.removeprefix("✗ ").replace("(", " ").replace(")", " ").split())
        self.assertEqual(sorted((OPS | SVC | set(RELS)) - toks), [])
        for fam in "σφχκ":
            self.assertTrue(any(re.fullmatch(rf"{fam}\d{{3}}", t) for t in toks), fam)


if __name__ == "__main__":
    unittest.main()

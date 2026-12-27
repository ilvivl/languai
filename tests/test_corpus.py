import unittest

from bench.tokens import baselines, ntok
from translator import canon
from translator.lang import load_enc


class TestCorpus(unittest.TestCase):
    enc = load_enc()

    def test_all_40_canonical(self):
        self.assertEqual(len(self.enc), 40)
        for mid, s in self.enc.items():
            self.assertEqual(canon(s), s, mid)

    def test_idempotent(self):
        for mid, s in self.enc.items():
            self.assertEqual(canon(canon(s)), canon(s), mid)

    def test_tokens_vs_baselines(self):
        base = baselines()
        enp = sum(ntok(b["ENp"]) for b in base.values())
        js = sum(ntok(b["JSON"]) for b in base.values())
        me = sum(ntok(s) for s in self.enc.values())
        print(f"\n{me} tok, {me/enp:.2f}×ENp, {me/js:.2f}×JSON (ENp={enp}, JSON={js})")
        self.assertEqual((enp, js), (995, 1232))
        self.assertLess(me, enp)
        self.assertLess(me, js)


if __name__ == "__main__":
    unittest.main()

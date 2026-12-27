"""Blind rerun (plan 2): validity, agreement after canon, tokens vs ENp/JSON.
Usage: .venv/bin/python bench/blind2/score.py   # reads bench/blind2/enc-*.txt, writes canon-*.txt
"""
import pathlib, re, sys
from itertools import combinations

D = pathlib.Path(__file__).resolve().parent
ROOT = D.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
from tokens import ntok  # noqa: E402
from translator import canon  # noqa: E402
from translator.lang import load_header  # noqa: E402

LINE = re.compile(r"^\s*([MH]\d\d)\s*\|\s*(.+?)\s*$")
HDR = {k: load_header((D / f"header-{k}.txt").read_text()) for k in "MH"}


def rows(p):
    return {m[1]: m[2] for l in p.read_text().splitlines() if (m := LINE.match(l))}


def base():
    out = {}
    for f in ("corpus.md", "corpus-holdout.md"):
        cur = None
        for l in (ROOT / "bench" / f).read_text().splitlines():
            if m := re.match(r"^### ([MH]\d\d)", l):
                cur = out.setdefault(m[1], {})
            elif cur is not None and (m := re.match(r"^- (ENp|JSON): (.+)$", l)):
                cur[m[1]] = m[2].strip("`")
    return out


def main():
    ids = sorted(base(), key=lambda i: (i[0] != "M", i))
    B = base()
    ref = {k: canon(v, HDR["M"]) for k, v in rows(ROOT / "translator/data/enc.txt").items()}
    runs = {p.stem.split("-")[1]: rows(p) for p in sorted(D.glob("enc-*.txt"))}
    can = {}
    for k, r in runs.items():
        out, c = [], {}
        for i in ids:
            if i not in r:
                out.append(f"{i} | MISSING"); continue
            try:
                c[i] = canon(r[i], HDR[i[0]]); out.append(f"{i} | {c[i]}")
            except Exception as e:  # any crash counts as invalid, not a scorer failure
                out.append(f"{i} | ERR {type(e).__name__}: {e}")
        (D / f"canon-{k}.txt").write_text("\n".join(out) + "\n")
        can[k] = c
        refok = sum(c.get(i) == ref[i] for i in ref)
        if not c:
            print(f"{k}: valid 0/{len(ids)}"); continue
        enp = sum(ntok(B[i]["ENp"]) for i in c); js = sum(ntok(B[i]["JSON"]) for i in c)
        tok = sum(ntok(c[i]) for i in c); raw = sum(ntok(r[i]) for i in c)
        print(f"{k}: valid {len(c)}/{len(ids)}; ==ref(M) {refok}/40; canon {tok} tok = {tok/enp:.2f}×ENp, "
              f"{tok/js:.2f}×JSON; as written {raw} tok = {raw/enp:.2f}×ENp, {raw/js:.2f}×JSON")
    for a, b in combinations(can, 2):
        same = sum(1 for i in ids if i in can[a] and can[a].get(i) == can[b].get(i))
        print(f"{a}=={b}: {same}/{len(ids)} ({same/len(ids):.0%})")
    allk = list(can)
    text = [i for i in ids if all(i in can[k] for k in allk) and len({can[k][i] for k in allk}) == 1]
    print(f"all equal (ТЕКСТ): {len(text)}/{len(ids)}; differ: {' '.join(i for i in ids if i not in text)}")


if __name__ == "__main__":
    main()

"""Token counts (tiktoken o200k_base as a proxy) for encodings vs EN and JSON baselines.

Usage:
  .venv/bin/python bench/tokens.py                 # baselines only
  .venv/bin/python bench/tokens.py <encodings>...  # compare files

An encodings file holds lines `Mnn | <encoding>` (one line per meaning; other lines ignored).
"""
import pathlib, re, sys
import tiktoken

ENC = tiktoken.get_encoding("o200k_base")
CORPUS = pathlib.Path(__file__).with_name("corpus.md")
LINE = re.compile(r"^\s*(M\d\d)\s*\|\s*(.+?)\s*$")


def ntok(s: str) -> int:
    return len(ENC.encode(s))


def baselines() -> dict[str, dict[str, str]]:
    out, cur = {}, None
    for line in CORPUS.read_text().splitlines():
        if m := re.match(r"^### (M\d\d)", line):
            cur = out.setdefault(m[1], {})
        elif cur is not None and (m := re.match(r"^- (ENp|EN|JSON): (.+)$", line)):
            cur[m[1]] = m[2].strip("`")
    return out


def encodings(path: str) -> dict[str, str]:
    return {m[1]: m[2] for l in pathlib.Path(path).read_text().splitlines() if (m := LINE.match(l))}


def main(paths: list[str]) -> None:
    base = baselines()
    cols = {p: encodings(p) for p in paths}
    names = ["ENp", "EN", "JSON"] + [pathlib.Path(p).stem for p in paths]
    print("id   " + "".join(f"{n[:14]:>15}" for n in names))
    totals = [0] * len(names)
    for mid in sorted(base):
        row = [ntok(base[mid][k]) for k in ("ENp", "EN", "JSON")]
        row += [ntok(c[mid]) if mid in c else None for c in cols.values()]
        for i, v in enumerate(row):
            totals[i] += v or 0
        print(f"{mid}  " + "".join(f"{'—' if v is None else v:>15}" for v in row))
    print("SUM  " + "".join(f"{t:>15}" for t in totals))
    for p, c in cols.items():
        missing = sorted(set(base) - set(c))
        if missing:
            print(f"{pathlib.Path(p).stem}: missing {len(missing)}: {' '.join(missing)}")
        common = [m for m in base if m in c]
        if common:
            enp, en, js = (sum(ntok(base[m][k]) for m in common) for k in ("ENp", "EN", "JSON"))
            me = sum(ntok(c[m]) for m in common)
            print(f"{pathlib.Path(p).stem}: {me} tok on {len(common)} meanings = "
                  f"{me/enp:.2f}×ENp, {me/en:.2f}×EN, {me/js:.2f}×JSON")


if __name__ == "__main__":
    b = baselines()
    assert len(b) == 40 and all({"ENp", "EN", "JSON"} <= v.keys() for v in b.values()), "corpus parse broken"
    assert LINE.match("M07 | ⊢ x y")[2] == "⊢ x y"
    main(sys.argv[1:])

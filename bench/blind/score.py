"""Score blind encoders: validity, A==B after canon, agreement with the reference enc.
Usage: .venv/bin/python bench/blind/score.py            # all prototypes that have results
"""
import importlib.util, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bench"))
from tokens import ntok  # noqa: E402

LINE = re.compile(r"^\s*(M\d\d)\s*\|\s*(.+?)\s*$")


def lines(path):
    return {m[1]: m[2] for l in path.read_text().splitlines() if (m := LINE.match(l))} if path.exists() else {}


def load(name):
    spec = importlib.util.spec_from_file_location(f"lang_{name}", ROOT / "proto" / name / "lang.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.canon


def try_canon(canon, s):
    try:
        return canon(s), None
    except Exception as e:  # any rejection by the prototype counts as invalid
        return None, f"{type(e).__name__}: {e}"


def score(name):
    canon = load(name)
    ref = lines(ROOT / "proto" / name / "enc.txt")
    runs = {k: lines(ROOT / "notes" / "blind" / f"{name}-enc{k}.txt") for k in "AB"}
    runs = {k: v for k, v in runs.items() if v}
    if not runs:
        return None
    out = [f"## {name}"]
    can = {}
    for k, r in runs.items():
        can[k] = {m: try_canon(canon, r[m]) for m in r}
        valid = sum(c is not None for c, _ in can[k].values())
        match = sum(can[k][m][0] == ref[m] for m in can[k] if m in ref)
        out.append(f"enc{k}: {len(r)}/40 lines, valid {valid}/{len(r)}, = reference {match}/40, "
                   f"raw tokens {sum(ntok(s) for s in r.values())} (ref {sum(ntok(s) for s in ref.values())})")
    if len(can) == 2:
        both = [m for m in can["A"] if m in can["B"] and can["A"][m][0] and can["B"][m][0]]
        same = [m for m in both if can["A"][m][0] == can["B"][m][0]]
        out.append(f"A==B after canon: {len(same)}/40 (both valid: {len(both)}); differ: "
                   + " ".join(m for m in both if m not in same))
    for k in can:
        bad = [f"  {k} {m}: {err[:110]}" for m, (c, err) in sorted(can[k].items()) if err]
        out += bad
    return "\n".join(out)


if __name__ == "__main__":
    assert LINE.match("M01 | φ332 _ A")[2] == "φ332 _ A"
    for n in sys.argv[1:] or ["theta", "zhurnal", "faset", "signatura"]:
        if (r := score(n)):
            print(r, "\n")

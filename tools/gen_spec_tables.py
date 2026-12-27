"""Таблицы спеки spec/theta.md: умолчания времени (из lang.TIME_DEFAULTS) и словарь (из dictionary.py).

  .venv/bin/python tools/gen_spec_tables.py          # переписать блоки между маркерами
  .venv/bin/python tools/gen_spec_tables.py --check  # код 1 и список устаревших блоков, если спека отстала
Маркеры: <!-- gen:time -->…<!-- /gen --> и <!-- gen:dict -->…<!-- /gen -->.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from translator.dictionary import AGENT, ART, CODES, PHYS, SORTS  # noqa: E402
from translator.lang import TIME_DEFAULTS  # noqa: E402

SPEC = ROOT / "spec" / "theta.md"
BLOCK = re.compile(r"(<!-- gen:(\w+) -->\n)(.*?)(<!-- /gen -->)", re.S)
TIME_NOTE = {"past": "конец < t0", "future": "конец в [t0; горизонт]", "none": "без умолчания",
             "inherit": "как у объемлющей позиции"}
SLOT = {AGENT: "a", ART: "ART", PHYS: "PHYS"}
DOM = {"int": "ℕ", "nonneg": "≥0", "unit": "[0,1]", "angle": "угол"}


def time_table():
    out = []
    for d in TIME_NOTE:
        out.append(f"- `{d}` ({TIME_NOTE[d]}): " + " ".join(k for k, v in TIME_DEFAULTS.items() if v == d))
    return "\n".join(out) + "\n"


def dict_table():
    out = [f"ART = {ART.replace('|', ' ')}; PHYS = {PHYS.replace('|', ' ')}", "",
           " · ".join(f"{c} {SORTS[c]}" for c in SORTS), "", "```"]
    for c, (slots, res, dom, card, *_) in CODES.items():
        if c[0] == "σ":
            continue
        sig = " ".join(SLOT.get(s, s) for s in slots[c[0] == "φ":])  # у φ место e (событие) не пишется
        if res is not None:
            sig = (sig + " " if sig else "") + f"→ {res}" + (f" {DOM[dom]}" if dom else "")
        out.append(f"{c} {sig}: {card}")
    return "\n".join(out) + "\n```\n"


def tables():
    return {"time": time_table(), "dict": dict_table()}


def stale(text):
    t = tables()
    return [k for _, k, body, _ in BLOCK.findall(text) if t.get(k) != body]


def main(argv):
    text = SPEC.read_text()
    if "--check" in argv:
        bad = stale(text)
        for k in bad:
            print(f"устарел блок gen:{k}")
        return 1 if bad else 0
    t = tables()
    SPEC.write_text(BLOCK.sub(lambda m: m[1] + t.get(m[2], m[3]) + m[4], text))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

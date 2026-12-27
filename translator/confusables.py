"""Скелет строки по UTS #39 (confusables.txt, data/confusables.txt). Только stdlib.

Шаг удаления Default_Ignorable опущен: вход уже отфильтрован белым списком WL."""
import pathlib
import unicodedata

PATH = pathlib.Path(__file__).parent / "data" / "confusables.txt"
# Дополнение к UTS: χ→x в UTS нет вовсе; ε→e, η→n, μ→u, ω→w переопределяют записи UTS (ε→ꞓ, η→n̩ …) — читатель путает их с латиницей.
EXTRA = {"χ": "x", "ε": "e", "η": "n", "μ": "u", "ω": "w"}
_TABLE = None


def load():
    """источник -> прототип (оба — строки)."""
    t = {}
    for line in PATH.read_text(encoding="utf-8-sig").splitlines():
        line = line.split("#")[0].strip()
        if line:
            src, tgt, _ = (f.strip() for f in line.split(";"))
            t[chr(int(src, 16))] = "".join(chr(int(h, 16)) for h in tgt.split())
    return t


def skeleton(s):
    """NFD -> замена по таблице UTS (+EXTRA) -> NFD."""
    global _TABLE
    if _TABLE is None:
        _TABLE = {**load(), **EXTRA}
    s = unicodedata.normalize("NFD", s)
    return unicodedata.normalize("NFD", "".join(_TABLE.get(c, c) for c in s))

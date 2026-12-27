"""CLI: python -m translator [--en] [--header FILE] < файл — на каждую строку canon и «  ↳ глосса»; ошибка — «ERR …», код 1.
С краёв строки снимается только перевод строки (NBSP, табуляция — отказ, как в canon).
python -m translator --selfcheck — самопроверка прототипа (lang.selfcheck)."""
import argparse
import pathlib
import sys

from . import LangError, canon, lang
from .gloss import gloss


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m translator", description="canon и обратная глосса ТЭТА построчно")
    ap.add_argument("--en", action="store_true", help="глосса на английском (по умолчанию — русская)")
    ap.add_argument("--selfcheck", action="store_true", help="самопроверка прототипа: OK: n asserts")
    ap.add_argument("--header", metavar="FILE", help="заголовок сессии (строки σNNN имя …) вместо встроенного")
    a = ap.parse_args(argv)
    sys.stdin.reconfigure(encoding="utf-8", errors="surrogateescape")  # невалидный байт — ERR строки, не traceback
    sys.stdout.reconfigure(encoding="utf-8")
    if a.selfcheck:
        print(f"OK: {lang.selfcheck()} asserts")
        return 0
    try:
        names = lang.load_header(pathlib.Path(a.header).read_text(encoding="utf-8")) if a.header else None
    except (OSError, ValueError) as e:  # LangError и UnicodeDecodeError — ValueError
        print(f"ERR {e}")
        return 1
    rc = 0
    for line in sys.stdin:
        s = line.rstrip("\r\n")
        if not s.strip(" "):
            continue
        try:
            s.encode("utf-8")  # суррогат из surrogateescape — невалидный UTF-8
            c = canon(s, names)
            g = gloss(c, "en" if a.en else "ru", names)
        except UnicodeEncodeError as e:
            print(f"ERR невалидный UTF-8 (позиция {e.start})")
            rc = 1
            continue
        except Exception as e:  # noqa: BLE001 — любая ошибка строки — ERR и код 1, не traceback
            print(f"ERR {e}")
            rc = 1
            continue
        print(c)
        print(f"  ↳ {g}")
    return rc


sys.exit(main())

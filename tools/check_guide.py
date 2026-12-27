"""Проверка примеров docs/theta-guide.md через CLI: python verify.py DOC.
Блок ```theta: строка `x` — канон; `a ≡ b` — a и b дают канон b; `a ≢ b` — каноны различны;
`✗ x` — ERR; `⇒ ERR текст` — начало сообщения об ошибке предыдущей ✗; `↳ текст` — глосса предыдущей строки."""
import subprocess, sys

doc = open(sys.argv[1], encoding="utf-8").read().splitlines()
cases, inblock = [], False
for n, line in enumerate(doc, 1):
    if line.startswith("```"):
        inblock = line.strip() == "```theta"
        continue
    if inblock and line.strip():
        cases.append((n, line.strip()))

inputs = []
for n, l in cases:
    if l.startswith("↳") or l.startswith("⇒"):
        continue
    if l.startswith("✗ "):
        inputs.append(l[2:])
    elif " ≡ " in l:
        inputs += l.split(" ≡ ")
    elif " ≢ " in l:
        inputs += l.split(" ≢ ")
    else:
        inputs.append(l)

res = {}
for s in dict.fromkeys(inputs):
    p = subprocess.run([".venv/bin/python", "-m", "translator"], input=s + "\n", capture_output=True, text=True)
    out = p.stdout.splitlines()
    res[s] = ("ERR", out[0][4:]) if out[0].startswith("ERR") else (out[0], out[1][4:])

ok = bad = err_ok = 0
prev = None
for n, l in cases:
    fail = None
    if l.startswith("↳"):
        got = res[prev][1] if prev else None
        if got != l[2:]:
            fail = f"глосса: {got}"
    elif l.startswith("⇒ ERR"):
        got = res[prev][1]
        if not got.startswith(l[6:]):
            fail = f"ошибка: {got}"
    elif l.startswith("✗ "):
        prev = l[2:]
        if res[prev][0] != "ERR":
            fail = f"не ERR: {res[prev][0]}"
        else:
            err_ok += 1
    elif " ≡ " in l:
        parts = l.split(" ≡ ")
        prev = parts[-1]
        for p_ in parts:
            if res[p_][0] != parts[-1]:
                fail = f"{p_!r} -> {res[p_][0]}"
    elif " ≢ " in l:
        a, b = l.split(" ≢ ")
        prev = b
        if res[a][0] == res[b][0] or "ERR" in (res[a][0], res[b][0]):
            fail = f"{res[a][0]} / {res[b][0]}"
    else:
        prev = l
        if res[l][0] != l:
            fail = f"-> {res[l][0]} {res[l][1] if res[l][0]=='ERR' else ''}"
    if fail:
        bad += 1
        print(f"FAIL {n}: {l}\n     {fail}")
    elif not l.startswith(("↳", "⇒")):
        ok += 1
print(f"examples OK: {ok} (из них ERR как задумано: {err_ok}), FAIL: {bad}")

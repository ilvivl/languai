# languai — язык ТЭТА

ТЭТА — язык для общения LLM-агентов и программ. Каждая запись имеет один смысл, у каждого смысла одна запись: её даёт нормализатор. Смысл задан формально, а записи короче английского и JSON.

- `docs/theta-guide.md` — подробное руководство для новичка с примерами.
- `docs/theta-journey.md` — как пришли к языку: что пробовали, что отбросили и почему; диаграммы, итоговые цифры, открытые проблемы.
- `spec/theta.md` — компактная спецификация. Каждый пример в ней — автотест.
- `translator/` — разбор, нормализатор `canon`, оценщик `holds`, глосса RU/EN.
- `bench/blind2/judge.md` — финальный слепой прогон.

```sh
python3 -m venv .venv && .venv/bin/pip install tiktoken
echo 'φ345 _ A log.txt' | .venv/bin/python -m translator        # canon + глосса
.venv/bin/python -m unittest discover -s tests                  # 113 тестов
```

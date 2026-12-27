# ТЭТА-1: ядро языка, полная спека и переводчик (без NL) — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Довести прототип ТЭТА (`proto/theta/`) до пакета `translator/`, у которого есть:
- разбор, нормализатор, оценщик истинности `holds`, глосса RU/EN;
- одна спецификация `spec/theta.md`, каждый пример которой — автотест;
- закрытые пункты 1–11 из `notes/verdict.md` §4 и 10 приёмов из `notes/donors-gen4.md`.

**Architecture:**
- `translator/lang.py` — прототип, перенесённый без перестройки: лексер, парсер, нормализатор, печать.
- Новые обязанности — отдельные модули: `holds.py` (конечная модель мира), `gloss.py` (обратная глосса), `confusables.py` (алфавит).
- Спека — markdown с блоками ```` ```theta ````. Тест разбирает эти блоки и проверяет каждую строку через `canon`.

**Tech Stack:** Python 3.14 (`.venv`), только stdlib + `tiktoken` (уже установлен). Тесты на `unittest`.

**Spec:**
- `notes/canon.md` — цель, 6 свойств, решения пользователя, «Решения шага 7»;
- `notes/verdict.md` §4 — 12 проверяемых пунктов; здесь закрываются пункты 1–11, пункт 12 — в плане 2;
- `notes/donors-gen4.md` — 10 приёмов;
- `notes/pilot/judge.md` — дыры, найденные пилотом;
- `notes/artifacts/proto-theta.md` — текущий текст спеки.

**Вне этого плана (план 2, после этого):**
- NL → ТЭТА через Claude API `claude-opus-5-5` с проверкой разбором и обратной глоссой;
- повторный слепой прогон: ≥3 кодировщика, ≥2 декодера, 40 + ≥20 новых смыслов, пороги из verdict §4 п.12.

## Доноры шага 7 — где они в плане (`notes/verdict.md` §3, выбор пользователя «ТЭТА + доноры»)
| Донор | Что берём | Где |
|---|---|---|
| Сигнатура | правило `@(D) К` с окном до следующего срабатывания и счётом «ровно n» (`proto-signatura.md:154-156`) | Task 4, знак `→` |
| Сигнатура | регистр «индивиды и группы», `^*` (`:9,91-92`) | Task 6 |
| Сигнатура | значение функции на начало события (`:131`) | Task 3, `fn-value` |
| Сигнатура | Γ/π над клаузами с моделью H_A (`:146-148`) | пока нет, см. решение ниже: проверяется в плане 2 |
| Журнал | оценщик истинности на конечной модели (`proto/zhurnal/lang.py:898`) | Task 2 — образец для `holds` |
| Журнал | имена переменных минимумом по перестановкам (`proto-zhurnal.md:302`) | уже в ТЭТА (`proto/theta/lang.py:1242`); проверка — Task 7 |
| Фасет | машинная проверка окон `rule_windows_ok` (`proto/faset/lang.py:1541`) | Task 4 — образец тестов M25 |
| Фасет | ориентир компактности 0.60×ENp | Task 1 и Task 10 печатают отношение |
| Мерарбор (направление 4) | момент, окно по концу, неопределённое = ложь, расписание-политика | Task 3, Task 5 (`notes/donors-gen4.md`) |

## Решения оркестратора (пользователь может поправить)
- **Причинность.** Остаётся `ξ` с событием-исходом, а не Γ/π из «Сигнатуры» (verdict п.6). Основание: в пилоте M04 у ТЭТА 3/3 ВЕРНО и 3/3 одинаково (`notes/pilot/judge.md`). Проверка M04 и M21 у ≥2 кодировщиков переносится в слепой прогон плана 2; при провале — ввести Γ.
- **Режим-интервал кратности (`donors` п.2) отдельным синтаксисом не вводится.** «Ровно одно», «ни одного» и «не больше N» уже пишутся счётом `= # ω …`, `≤ ++ …`. Второй способ записи дал бы новые КАНОН-пары.
- **Оракул обязательств-автомат (`donors` п.7) не нужен.** `holds` проверяет `!` напрямую по истории модели до горизонта.
- **Правило «всякий раз» записывается знаком `→`**, потому что `@` уже занят («это поручение»). `→` стоит 1 токен.

## Global Constraints

- **Запуск тестов:** `.venv/bin/python -m unittest discover -s tests -v` из корня проекта. Внешних зависимостей, кроме `tiktoken`, нет.
- **Коммитов нет без явного разрешения пользователя** (его правило). Вместо шага «Commit» каждая задача кончается шагом «Checkpoint»: список изменённых файлов и вывод тестов.
- **Каждый новый код** — буква семейства (σ φ χ κ) и 3 цифры `d1 d2 c` с `check_ok(num)` из `translator/dictionary.py`. Код уникален во всём словаре. Мнемоник из естественных языков нет (`canon.md:32`).
- **Нечёткое — только числами и интервалами.** Неизвестное выражается точно (`canon.md:31`).
- **Каноничность обеспечивает программа:** `canon(s) = render(normalize(parse(s)))`. Её свойства обязательны:
  - `canon(canon(s)) == canon(s)`;
  - имена переменных на результат не влияют.
- **Правила переписывания** нормализатора сохраняют смысл. Это проверяется через `holds` на случайных конечных моделях (`donors-gen4.md` п.8). Правило без такой проверки не добавлять.
- **Полнота важнее компактности** (`canon.md:33`).
  - Жёсткое требование: на 40 смыслах корпуса меньше токенов, чем ENp (995) и JSON (1232).
  - Цели 0.70×ENp и 0.55×JSON только печатаются, тест на них не падает.
- **Оракулы.** Модальности (π κ μ η γ ψ δ) и причинность ξ считаются по таблице-оракулу модели. Спека говорит об этом явно: смысл задан точно, истинность зависит от мира (`canon.md`, журнал 2026-12-27).
- **Checkpoint = не коммит.** Не выполнять `git commit`, `git add`, `git stash`. Оркестратор сам снимает разницу по задаче.
- **`proto/` не менять.** Это история, ссылки в `notes/` указывают на неё.

## Review Focus

1. **Похожие символы и невидимые знаки во входе:** латинская `x` вместо `χ`, NBSP, мягкий перенос. Ожидается `LangError` с позицией, а не молчаливый разбор. Тест — в Task 9.
2. **Событие, идущее в t0** (`end is None`). Атомы о его конце ложны, а не падают. Правило «завершённые до t0» его не учитывает. Тест — в Task 3.
3. **Пустой сорт в модели.** `α` даёт истину, существование — ложь, `#` даёт 0, без исключений. Тест — в Task 2.
4. **Имя, объявленное в заголовке двумя сортами, или необъявленное имя** — `LangError` с именем в тексте. Тест — в Task 6.
5. **Длинное сообщение: 9 разных переменных, 30 атомов.** Минимизация по перестановкам имён не должна взрываться: `canon` укладывается в 2 с. Тест — в Task 7.

---

### Task 1: Пакет `translator/` и корпусные тесты

**Files:**
- Create: `translator/__init__.py`, `translator/lang.py` (копия `proto/theta/lang.py`), `translator/dictionary.py` (копия), `translator/data/header.txt` (копия `proto/theta/header.txt`), `translator/data/enc.txt` (копия `proto/theta/enc.txt`).
- Create: `tests/__init__.py`, `tests/test_lang.py`, `tests/test_corpus.py`.

**Interfaces:**
- Produces:
  - `translator.lang.parse(s: str, names: dict | None = None) -> Msg`;
  - `normalize(msg) -> Msg`, `render(msg) -> str`;
  - `canon(s: str, names: dict | None = None) -> str`;
  - `wild(s: str, seed: int) -> str`;
  - `load_enc(path) -> dict[str, str]`;
  - `class LangError(ValueError)`;
  - `translator.lang.selfcheck() -> int` — число пройденных assert'ов.
  - `translator/__init__.py` реэкспортирует `parse, normalize, render, canon, LangError`.

- [ ] **Step 1: Скопировать файлы.** Пути к `header.txt` и `enc.txt` в `lang.py` перевести на `translator/data/`. Блок `if __name__ == "__main__":` превратить в функцию `selfcheck() -> int`, которая возвращает счётчик assert'ов. В `__main__` остаётся печать `OK: n asserts`.
- [ ] **Step 2: Написать тесты.**
  - `tests/test_lang.py::test_selfcheck` — `assert selfcheck() >= 639`.
  - `tests/test_corpus.py`:
    - `test_all_40_canonical`: для каждой строки `data/enc.txt` выполняется `canon(s) == s`, всего 40 строк;
    - `test_idempotent`: `canon(canon(s)) == canon(s)`;
    - `test_tokens_vs_baselines`: сумма `bench.tokens.ntok` по 40 строкам меньше 995 и меньше 1232; печатать отношения к ENp и JSON.
- [ ] **Step 3: Прогон.** `.venv/bin/python -m unittest discover -s tests -v`. Ожидается: все PASS; печать около `688 tok, 0.69×ENp, 0.56×JSON`.
- [ ] **Step 4: Checkpoint.**

### Task 2: Оценщик `holds` на конечной модели

**Files:**
- Create: `translator/holds.py`, `tests/test_holds.py`.

**Interfaces:**
- Consumes: `parse`, AST-классы из `translator.lang` (`App, Var, Lst, Name, Num, ILit, At, Clause, Msg`).
- Produces:
  ```python
  @dataclass(frozen=True)
  class Event: id: str; kind: str; args: tuple; start: float; end: float | None   # kind = φ-код
  @dataclass
  class Model:
      t0: float
      sorts: dict[str, set[str]]                        # σ-код -> id объектов (события тоже объекты)
      events: list[Event]
      funcs: dict[tuple[str, tuple], list[tuple[float, object]]]  # (χ-код, args) -> [(с момента, значение)] по возрастанию
      focus: dict[str, str] = field(default_factory=dict)         # σ-код -> id «обсуждаемого» (для θ)
      oracle: dict[str, bool] = field(default_factory=dict)       # canon-строка подформулы под π κ μ η γ ψ δ ξ -> истинность
      horizon: float = math.inf                                   # конец наблюдаемой истории (для поручений)
  def holds(s: str, m: Model, names: dict | None = None) -> bool
  def random_model(seed: int, codes: set[str]) -> Model           # маленькая модель: ≤4 объекта на сорт, ≤6 событий
  ```
- Семантика акта: утверждение — истинность содержимого. `!` — поручение выполнено на `[t0; horizon]`. `?`, `$`, `%`, `&` — истинность содержимого по таблице актов спеки.
- Неопределённое значение функции делает атом ложным, в том числе для `ν` над сравнением (`donors-gen4.md` п.6).

- [ ] **Step 1: Падающие тесты** в `tests/test_holds.py`:
  - `test_m01_true_false`: модель с событием `φ332` агента A над `log.txt`, конец < t0 → `holds(ref['M01'], m) is True`. Та же модель с `end = t0 + 5` → `False`.
  - `test_m08_negation`: нет `φ257` агента C над `main.py` → `True`; добавить такое событие до t0 → `False`.
  - `test_m11_forall`: все тесты в `tests/` имеют успешный последний прогон → `True`; один тест без прогона → `False`.
  - `test_m34_order`: история после t0 с суммой стоимостей 9 → `True`; с суммой 11 → `False`; изменение `main` после t0 → `False`.
  - `test_empty_sort` (Review Focus 3): `α` над пустым сортом → `True`; `= # ω б (σ130 б) 0` → `True`; исключений нет.
- [ ] **Step 2: Прогон, ожидается FAIL** (`ModuleNotFoundError: translator.holds`).
- [ ] **Step 3: Реализовать `holds` и `random_model`.** Рекурсивный обход AST; кванторы идут по `m.sorts` и `m.events`. Временные умолчания брать из `lang.time_defaults` (до Task 3 — как в прототипе). Модальности и `ξ` берутся из `m.oracle[canon(подформулы)]`; ключа нет — `False`.
- [ ] **Step 4: Прогон, ожидается PASS.**
- [ ] **Step 5: Checkpoint.**

### Task 3: Время — терм `t0`, полная таблица умолчаний, окно, строгие границы

Закрывает verdict §4 п.2 и п.7; `donors-gen4.md` п.1, 5, 6; дыру пилота №1 (`judge.md` §5 ТЭТА).

**Files:**
- Modify: `translator/lang.py` (лексер и парсер: встроенный терм `t0`; `TIME_DEFAULTS`; `time_defaults`).
- Modify: `translator/holds.py`, `tests/test_holds.py`.

**Interfaces:**
- Produces: `translator.lang.TIME_DEFAULTS: dict[str, str]` — позиция → `"past" | "future" | "inherit" | "none"`. Позиции:
  - `"assert", "?", "%", "&", "θ-restrictor"` → `past`;
  - `"!", "$", "?alt", "μ-arg", "η-arg"` → `future`;
  - `"→-trigger"` → `future` под `!`, иначе `past` (вводится в Task 4);
  - `"→-body"` → окно `[end(x); start(next x))`;
  - `"*-body"` → `past` (только завершённые до t0);
  - `"β"` → `inherit`;
  - `"α-body", "ω-body", "++-body", "π κ δ ν"` → `inherit`;
  - `"fn-value"` → значение в t0; внутри события — в момент его **начала** (verdict п.7).
- Правило окна: событие «внутри окна», если его **конец** лежит в окне. Окно поручения пересекается с `[t0; ∞)`.
- «До момента» — строго: `<`. `≤` остаётся отдельным знаком, глосса показывает разницу (Task 8).

- [ ] **Step 1: Падающие тесты.**
  - `test_t0_term`: `canon("< χ114 б t0 …")` разбирается; терм `t0` ссылается на момент отправки.
  - `test_running_event_excluded` (Review Focus 2): для M19 бэкап со `start < t0`, `end = None` не делает запись ложной.
  - `test_fn_value_at_event_start`: значение χ меняется в середине события; атом в теле события видит значение на начало.
  - `test_time_defaults_table_complete`: каждая позиция, которую возвращает `time_defaults` на 40 записях корпуса, есть в `TIME_DEFAULTS`.
- [ ] **Step 2: Прогон, ожидается FAIL.**
- [ ] **Step 3: Реализовать.** `t0` — встроенный терм, как `S` и `R`. Добавить его в `lang.WL` не нужно: латиница уже в белом списке. Таблица `TIME_DEFAULTS` — единственный источник; парсер и `holds` читают её.
- [ ] **Step 4: Перезаписать эталоны M01 и M32** в `translator/data/enc.txt`, если их смысл по полю «Смысл» требует `t0` или значения в начале события. Тест `test_all_40_canonical` остаётся зелёным.
- [ ] **Step 5: Прогон, ожидается PASS.**
- [ ] **Step 6: Checkpoint.**

### Task 4: Правило «всякий раз» `→ x D K` и одна идиома условного поручения

Закрывает verdict §4 п.3 и п.5; `donors-gen4.md` п.2, п.3; дыру пилота №2 (M25).

**Files:**
- Modify: `translator/lang.py` (служебный знак `→`, арность: переменная, рестриктор, тело; нормализатор; печать).
- Modify: `translator/dictionary.py` (удалить `χ475`, он дублирует правило).
- Modify: `translator/data/enc.txt` (M25, M35), `translator/holds.py`, `tests/test_holds.py`, `tests/test_lang.py`.

**Interfaces:**
- Синтаксис: `→ x D K`. Смысл: для каждого x с D (по `TIME_DEFAULTS["→-trigger"]`) истинно K в окне `[end(x); start(x′))`, где x′ — следующий x с D; если следующего нет — до горизонта.
- «Ровно одна реакция» пишется в K обычным счётом: `= # ω y (…) 1`.
- Одна идиома условного поручения: `! → x D K`.
- `! α x D K`, где D содержит атом события, → `LangError("условное поручение пишется через →")`.
- Новый эталон M25: `! → б β б > χ299 θ д σ361 д .9 = # ω ж (φ185 ж R д) 1`. Исполнитель проверяет его против поля «Смысл» M25.
- Новый эталон M35: `! φ358 _ R T9 F → б φ101 б F T9 φ390 _ R S б`.

- [ ] **Step 1: Падающие тесты в `tests/test_holds.py`.**
  - `test_m25_two_crossings_two_reactions`: после t0 два пересечения порога и по одному запуску после каждого → `True`.
  - `test_m25_two_crossings_one_reaction`: два пересечения, один запуск → `False`.
  - `test_m25_two_reactions_one_crossing`: одно пересечение, два запуска до следующего → `False`.
  - `test_past_assignment_does_not_fulfil_m35` (перенесён из Task 3): назначение T9 агенту F до t0 → поручение M35 не выполнено (`holds` = `False`).
  - `test_past_trigger_does_not_activate_m25` (перенесён из Task 3): пересечение порога до t0, реакций нет → `holds` = `True`.
  - `test_m35_notify_after_completion`: передача T9, затем завершение агентом F, затем уведомление S о нём → `True`; без уведомления → `False`.
- [ ] **Step 2: Падающие тесты в `tests/test_lang.py`.**
  - `test_alpha_under_order_rejected`: `canon("! α б φ101 б F T9 φ390 _ R S б")` бросает `LangError` с текстом `"через →"`.
  - `test_rule_rename_invariant`: `canon("! → ж … ж") == canon("! → б … б")`.
- [ ] **Step 3: Прогон, ожидается FAIL.**
- [ ] **Step 4: Реализовать.** Знак `→` добавить в `SVC` и `BINDERS`. Ранг печати — сразу после `*`. `wild()` должен уметь генерировать `→`-правила.
- [ ] **Step 5: Прогон, ожидается PASS.** `selfcheck() >= 639` остаётся зелёным; старые assert'ы про `χ475` перевести на `→`.
- [ ] **Step 6: Checkpoint.**

### Task 5: Действующее расписание (M19)

Закрывает verdict §4 п.4, решение 3 шага 7 (`canon.md`) и `donors-gen4.md` п.4.

**Files:**
- Modify: `translator/dictionary.py`, `translator/data/enc.txt` (M19), `tests/test_holds.py`.

**Interfaces:**
- Новые коды. Исполнитель выбирает свободные номера с `check_ok` и записывает карточки:
  - сорт σ «расписание»;
  - χ `период(x:σрасп) → n` (с);
  - χ `вид(x:σрасп) → φ-код` — вид запускаемого события;
  - χ-предикат `действует(x:σрасп)` — значение в t0;
  - χ-предикат `по(e, x:σрасп)` — событие e запущено по x.
- Эталон M19 строится из них по форме: «∃ x: действует x ∧ период x = 21600 ∧ вид x = φ198 ∧ `α` e (по e x, завершено до t0) χ462 e ∈ [900; 1500]».

- [ ] **Step 1: Падающие тесты.**
  - `test_m19_active_schedule_true`: расписание действует в t0, три прошлых запуска по 1000, 1200 и 1400 с, один запуск идёт в t0 → `True`.
  - `test_m19_long_run_false`: один прошлый запуск длился 1800 с → `False`.
  - `test_m19_inactive_false`: расписание не действует в t0 → `False`.
- [ ] **Step 2: Прогон, ожидается FAIL.**
- [ ] **Step 3: Реализовать:** карточки, эталон M19, поддержка в `holds` через `m.funcs`.
- [ ] **Step 4: Прогон, ожидается PASS.**
- [ ] **Step 5: Checkpoint.**

### Task 6: Регистр имён и фокус; сорт над множеством

Закрывает verdict §4 п.8 и дыру пилота №3 (M12: «σN над множеством» в прозе противоречит грамматике).

**Files:**
- Modify: `translator/lang.py` (`load_header`, `parse`), `tests/test_lang.py`, `tests/test_holds.py`.

**Interfaces:**
- Заголовок: строки `σNNN имя имя …`. Одно имя под двумя сортами → `LangError("имя X объявлено дважды")`. Имя в сообщении без объявления → `LangError("имя X не объявлено")`.
- Атом `σN v`, где `v` — переменная-множество (связана `θ`/`ω` над множеством), означает «все элементы v — сорта σN». Это правило грамматики, и спека его показывает примером. `= # σN v k` → `LangError`.
- `θ v R` — «обсуждаемый»: в `holds` это `m.focus[σ]`, если R задаёт сорт, иначе единственный объект с R.

- [ ] **Step 1: Падающие тесты.**
  - `test_header_double_sort` (Review Focus 4): заголовок `σ358 A\nσ387 A` → `LangError` с `"A"`.
  - `test_undeclared_name`: имя `build` не объявлено → `LangError` с `"build"`.
  - `test_m12_m20_m23_multi_name_header`: заголовок с тремя именами одного сорта; эталоны M12, M20, M23 разбираются, `holds` на модели с фокусом даёт `True`, на модели с другим фокусом — `False`.
  - `test_sort_count_rejected`: `= # σ215 ш 5` → `LangError`.
- [ ] **Step 2: Прогон, ожидается FAIL.**
- [ ] **Step 3: Реализовать.**
- [ ] **Step 4: Прогон, ожидается PASS.**
- [ ] **Step 5: Checkpoint.**

### Task 7: Покрытие и корректность нормализатора; конфлюэнтность

Закрывает verdict §4 п.9, п.10 и `donors-gen4.md` п.8.

**Files:**
- Create: `tests/data/kanon_pairs.txt`, `tests/test_normalizer.py`.
- Modify: `translator/lang.py` — только если тест находит несклеенную пару или правило, меняющее смысл.

**Interfaces:**
- Формат `kanon_pairs.txt`: строки `запись_1 ≡ запись_2` и `# комментарий: источник`.
- Пар ≥ 40. В том числе по одной ТЭТА-паре на каждый из 18 смыслов класса КАНОН из `notes/blind/{theta,faset,signatura,zhurnal}-judge.md`: исполнитель перекладывает расхождение «одного смысла в двух формах» на ТЭТА.

- [ ] **Step 1: Написать `kanon_pairs.txt`** (≥40 пар, у каждой источник).
- [ ] **Step 2: Тесты.**
  - `test_pairs_merge`: для каждой пары `canon(a) == canon(b)`.
  - `test_pairs_equivalent`: для каждой пары и 50 моделей `random_model(seed, codes)` выполняется `holds(a, m) == holds(b, m)`. Это ловит пары, которые на деле не равносильны.
  - `test_rename_invariance`: для 40 эталонов и 20 случайных переименований переменных `canon` не меняется.
  - `test_confluence_10k`: для 40 эталонов и `seed in range(250)` выполняется `canon(wild(s, seed)) == canon(s)`, итого 10 000 вариантов.
  - `test_normalizer_preserves_meaning`: для 40 эталонов, 25 `wild`-вариантов и 20 моделей `holds(variant, m) == holds(canon(variant), m)`.
  - `test_long_message_fast` (Review Focus 5): сообщение с 9 переменными и 30 атомами, `canon` < 2.0 с (`time.perf_counter`).
- [ ] **Step 3: Прогон.** Каждый FAIL разбирать по `superpowers:systematic-debugging`:
  - несклеенная пара → добавить правило в `normalize` вместе с проверкой равносильности;
  - правило, меняющее смысл → удалить.
- [ ] **Step 4: Прогон, ожидается PASS.**
- [ ] **Step 5: Checkpoint.** Записать в отчёт: сколько правил добавлено и сколько удалено.

### Task 8: Обратная глосса RU/EN, опасные пары (Z9), CLI

Закрывает решение 4 шага 7 (`canon.md`) и `donors-gen4.md` п.10.

**Files:**
- Create: `translator/gloss.py`, `translator/__main__.py`, `tests/test_gloss.py`.
- Modify: `translator/dictionary.py` — карточкам добавить `gloss_ru`, `gloss_en`; добавить `DANGEROUS: list[tuple[str, str]]`.

**Interfaces:**
- `gloss(s: str, lang: str = "ru", names: dict | None = None) -> str` — детерминированный текст по canon-форме, кванторы и время развёрнуты явно.
- `DANGEROUS` содержит как минимум:
  - пары знаков `("<", "≤")`, `(">", "≥")`;
  - `("ζ -1", "ζ 1")`;
  - `("= … 0", "= … 1")` для счётчиков;
  - каждую пару кодов одной сигнатуры, у которых `gloss_ru` различаются одним словом. Их находит тест.
- CLI: `.venv/bin/python -m translator [--en] < файл` — на каждую строку печатает `canon`, затем `  ↳ глосса`; при ошибке печатает `ERR …`, код возврата 1.

- [ ] **Step 1: Падающие тесты.**
  - `test_gloss_deterministic_distinct`: 40 эталонов — 40 непустых различных глосс, повторный вызов даёт ту же строку.
  - `test_dangerous_pairs_marked`: для каждой пары из `DANGEROUS` глоссы двух записей, отличающихся только этой парой, различаются, и место различия выделено словами «строго» / «включительно», «вчера» / «завтра», «ни одного» / «ровно один».
  - `test_m35_variant_not_silent`: глосса записи `! φ101 б F T9 φ358 _ R T9 F φ390 д R S б < б д` содержит «добиться, чтобы F завершил». Глосса эталона M35 содержит «когда F завершит».
  - `test_cli_roundtrip`: `subprocess.run([sys.executable, "-m", "translator"], input="M01-эталон\n")` → код 0, вывод начинается с canon.
- [ ] **Step 2: Прогон, ожидается FAIL.**
- [ ] **Step 3: Реализовать.**
- [ ] **Step 4: Прогон, ожидается PASS.**
- [ ] **Step 5: Checkpoint.**

### Task 9: Алфавит сверен с UTS #39

Закрывает verdict §4 п.11.

**Files:**
- Create: `translator/data/confusables.txt` — скачать `https://www.unicode.org/Public/security/latest/confusables.txt`. Если сеть закрыта, остановиться и попросить пользователя положить файл.
- Create: `translator/confusables.py`, `tests/test_alphabet.py`.
- Modify: `translator/lang.py` — `CONF` и `skeleton` брать из `confusables.py`.

**Interfaces:**
- `load() -> dict[str, str]` — источник → прототип;
- `skeleton(s: str) -> str` — по UTS #39.

- [ ] **Step 1: Падающие тесты.**
  - `test_no_confusable_pair_in_alphabet`: для любых двух разных символов белого списка `lang.WL`, которые могут стоять в одной позиции (оператор / переменная / имя), `skeleton(a) != skeleton(b)`. Исключения перечислены в тесте явно, с причиной.
  - `test_lookalike_input_rejected` (Review Focus 1): `"= x260 χ390 config.yaml 0"` (латинская x), строка с ` `, строка с `­` → `LangError` с позицией.
- [ ] **Step 2: Прогон.** Если найдена пара двойников — убрать один символ из белого списка или переназначить его. Записать это в спеку (Task 10).
- [ ] **Step 3: Прогон, ожидается PASS.**
- [ ] **Step 4: Checkpoint.**

### Task 10: Одна спецификация, текст = код

Закрывает verdict §4 п.1.

**Files:**
- Create: `spec/theta.md`, на основе `notes/artifacts/proto-theta.md` с изменениями Task 3–9.
- Create: `tools/gen_spec_tables.py`, `tests/test_spec.py`.

**Interfaces:**
- Примеры спеки — только в блоках ```` ```theta ````, строка за строкой:
  - `запись` — разбирается и `canon(запись) == запись`;
  - `a ≡ b` — `canon(a) == canon(b)`;
  - `a ≢ b` — `canon(a) != canon(b)`;
  - `✗ запись` — `LangError`.
- Таблица умолчаний времени и словарь стоят между маркерами `<!-- gen:time -->…<!-- /gen -->` и `<!-- gen:dict -->…<!-- /gen -->`. Их пишет `tools/gen_spec_tables.py` из `TIME_DEFAULTS` и `dictionary.py`.
- Раздел «Оракулы»: дословно решение пользователя (смысл точен, истинность зависит от мира).
- Имена в примерах объявляются в спеке отдельным блоком ```` ```theta-header ```` (формат `header.txt`); `test_spec_examples` разбирает примеры с этим заголовком.
- Литералов и записей 40 смыслов корпуса в спеке нет (как в `notes/brief-proto.md`). Примеры — на выдуманных смыслах.

- [ ] **Step 1: Падающие тесты.**
  - `test_spec_examples`: все строки блоков ```` ```theta ```` проходят свою проверку; число примеров ≥ 60.
  - `test_spec_tables_fresh`: вывод `gen_spec_tables.py --check` совпадает с текстом между маркерами.
  - `test_spec_size`: `ntok(spec/theta.md) <= 8500`.
  - `test_spec_no_corpus_leak`: никакая подстрока длиной ≥ 12 символов из 40 эталонов и никакой литерал из поля «Смысл» корпуса (имена в `…`) не встречается в спеке. Исключение — имена из заголовка-примера, перечисленные в тесте явно.
  - `test_spec_mentions_every_construct`: каждый оператор, служебный знак и семейство кодов из `lang.py` встречается хотя бы в одном примере.
- [ ] **Step 2: Прогон, ожидается FAIL.**
- [ ] **Step 3: Написать `spec/theta.md`.** Каждое утверждение «X ≡ Y» в прозе оформить примером.
- [ ] **Step 4: Прогон всех тестов, ожидается PASS.** Отдельно напечатать токены эталонов против ENp и JSON (Task 1).
- [ ] **Step 5: Checkpoint.** Записать в `notes/progress.md`:
  - закрытые пункты verdict §4 (1–11) со ссылками на тесты;
  - токены корпуса;
  - размер спеки.

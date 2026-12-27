# SDD ledger — plan: docs/superpowers/plans/2026-12-27-theta-core.md

## Setup
- Репозиторий без коммитов; коммиты запрещены правилом пользователя. Ruling: база задачи = индекс git (`git add -A` оркестратором после приёмки задачи); пакет ревью = `git add -N . && git diff -U10` (скрипт `$W/pkg.sh N`). — коммитить нельзя — если индекс сбит, разница задачи смешается с соседней.
- Ключа Anthropic API нет (пользователь, 2026-12-27). Ruling: план 2 — NL→ТЭТА и слепой прогон делают субагенты по spec/theta.md, проверка CLI. — API-модуль не пишется.
- Итог по просьбе пользователя: 2 файла для новичка — спецификация с примерами; путь (идеи, отказы, почему, диаграмма).

## Pre-flight
| Пара/задача | Производит → потребляет | Находка |
|---|---|---|
| T1→все | translator.lang API, enc.txt, тесты корпуса | ок |
| T2→T3,T4,T5,T6,T7 | holds/Model/random_model | ок |
| T3 сама | тесты M35/M25 опираются на эталоны, меняемые в T4 | **конфликт** → Ruling: оба теста перенесены в T4 (правка плана) — тесты против старого χ475 были бы выброшены |
| T3→T5 | test_running_event_excluded на ref['M19']; T5 меняет M19 | ок: T5 обязан держать тест зелёным |
| T4→T7 | wild генерирует → | ок |
| T6→T8,T9,T10 | необъявленное имя = LangError; примеры спеки с выдуманными именами | Ruling: блок ```theta-header в спеке (правка плана) |
| T1,T3,T4,T5 | enc.txt общий | последовательно, ок |
| T9 | сеть для confusables.txt | если закрыта — стоп по плану |
| все | «Commit» | Ruling: Checkpoint без git-команд (правка Global Constraints) |

## Tasks
Task 1: complete (review clean; 4/4 tests, 688 tok 0.69×ENp 0.56×JSON). ⚠️ plan edits in diff = оркестратор (pre-flight rulings).
Task 1: minor (deferred): RuntimeWarning при `python -m translator.lang`; assert под -O; load_enc на уровне класса в test_corpus.
Ruling: план 2 — 20 отложенных смыслов bench/corpus-holdout.md пишет opus-агент вслепую (видит corpus.md и dictionary.py, не видит записей); файл исключён из пакетов ревью.
Task 2: implementer DONE_WITH_CONCERNS (16 tests OK). Concerns к Task 7: (1) ν над сравнением событий ≠ отрицание — правило α…ν может менять смысл; (4) random_model даёт тривиально-ложные эталоны (оракул, M12 и др.) → Ruling: в Task 7 добавить случайный оракул и целевые модели, иначе проверка равносильности слепа.
Task 2 review: spec ✅, Important: α при неопределённом рестрикторе (Клини U → False). Ruling: рестриктор кванторов/счёта (α, ω, θ, ∃, #) — U исключает x из области (как F); тело — Клини. — «все файлы размера 0 …» не должно ложнеть из-за файла без содержимого; donors п.6 «неопределённое = ложь» на уровне атома рестриктора — если неверно, Task 7 покажет неравносильность правил.
Task 2: minor (deferred): uni из set — недетерминированный порядок; псевдоключ COUNT в тесте; holds.py 493 строки. Бриф: M08 код φ361, не φ257.
Task 2: Ruling (заменяет предыдущий): Клини везде, вершина U → False; исключение в α откатить — ∃ в ТЭТА — симметричная конъюнкция, исключение ломает двойственность α/ν∃ и правило нормализатора — цена: «все X…» ложно при неопределённом X у одного объекта; в спеку.
Task 2: fix round 2/5 (3 addressed, 0 open); Task 2: complete (review clean after 2 rounds; 18 tests)
Ruling: финальный файл «путь» (docs/theta-journey.md) пишет opus параллельно с Task 3; исключён из пакетов ревью; раздел Итог дописывается в конце.
Task 3: implementer DONE_WITH_CONCERNS (24 tests). Rulings: →-trigger=inherit принят (Task 4 подтверждает); окно по концу под ! (начатое до t0, законченное после — выполняет) принято — donors п.5; χ491 «баг устранён (состояние)» добавлен для M32 — словарь вне Files брифа, но нужен смыслу.
Task 3: complete (review clean; 24 tests; 686 tok).
Task 3: Ruling: →-trigger=inherit (past в утверждении, future под ! $ μ η) — бриф говорил только про !; $ тоже будущее — если неверно, M25-подобные обещания сдвинутся.
Task 3: Ruling: поручение выполняется событием, чей конец в окне [t0;…] (даже начатым до t0) — donors п.5 — противоречит proto-theta.md:141,144 → Task 10 (спека) и Task 8 (глосса) пишут новое правило.
Task 3: minor (deferred): fn-value/→-body в TIME_DEFAULTS описательные (пометить, Task 10); fits: явная ветка future + assert (→ Task 4); tpos α-body для рестриктора (Task 10); лишний цикл в test_holds.py:189.
Task 4: implementer DONE_WITH_CONCERNS (33 tests, 677 tok 0.68×ENp 0.55×JSON). Для Task 10: β — срабатывание = любое событие, начавшееся в момент пересечения; * в теле → по окну; запрет α с событием в D только под !.
User 2026-12-27: в конце создать репозиторий github.com/ilvivl/languai и выложить. Ruling: приватный по умолчанию (видимость не указана); коммит в конце — по этой просьбе.
Task 4 review: Important — запрет α слишком широк (отвергает α по файлам с φ в D и α внутри тела →). → fix round 1.
Task 4: fix round 1/5 (2 addressed, 0 open). Task 4: complete (review clean; 35 tests; 677 tok 0.68×ENp 0.55×JSON).
Task 4: minor (deferred → Task 10 спека): перекрывающиеся φ-триггеры дают пустое окно; * в теле → считает по окну; граница окна по концу запуска; bench/blind/enc-theta.txt — архив со старым χ475 (не трогать).
Task 5 review: Important ×2 (* мёртвый код без тестов; random_model не даёт слот k). Ruling: удалить * целиком (парсер, рендер, wild, TIME_DEFAULTS *-body/*-restrictor, holds.rule, тесты, словарь/selfcheck) — один способ записать расписание; пилот: M19 0/6 из-за * — цена: регулярность наблюдаемых запусков пишется через α/счёт. Minor 1 (Kind только в слоте k и =) — сделать заодно.
Task 5: fix round 1/5 (3 addressed, 0 open). Task 5: complete (review clean; 41 tests; 696 tok 0.70×ENp 0.56×JSON). `*` удалён из языка.
Task 5: minor (deferred): Parser.kind не проверяет φ-код в CODES; = φ198 φ198 канонизируется в пустую строку.
Task 6: implementer DONE_WITH_CONCERNS (47 tests). К Task 7: random_model не даёт фокус-множество (M12 всегда ложна). К Task 10: пример сорта над множеством, семантика θ, один фокус на сорт.
Task 6: complete (review clean; 47 tests).
Task 6: minor (deferred): focus-значение должно быть хешируемым (frozenset); theta не учитывает env для вложенных R; parse_header даёт ValueError вне load_header.
Pre-Task 9: confusables.txt (UTS #39 v18.0.0, 2026-08-06) скачан в scratchpad/dl/confusables.txt — передать исполнителю Task 9.
Task 7: implementer DONE_WITH_CONCERNS (57 tests 19s; 51 пара; +5 правил, 1 сужено; ν = отрицание Клини везде, DUAL сужен до чисел/моментов; colored_order сверх 5000 перестановок — не каноничен на неавтоморфных неразличимых именах (ponytail-потолок); M10 эталон изменён).
Task 7 review: Critical ×2 (p_eqvar сдвигает область ∃ под ν; p_merge akey склеивает разные термы), Important ×2 (colored_order не каноничен на C3+C4 — 7 атомов; пары под оракулом не проверяются holds). → fix round 1 + генератор случайных формул (wild не порождает таких форм).
Task 7: fix round 1 implementer DONE (59 tests 29s; генератор случайных формул нашёл 6 старых дефектов, исправлены). Concerns к Task 10: «пустой интервал» на локально невыполнимом сравнении; закреплённый ∃ печатается явным ε.
Task 7: fix round 1/5 (3 addressed, 1 open + 1 new Critical: free_ids игнорирует binder → p_dedupe меняет смысл; colored_order отсечение по sig неканонично на 4-регулярных графах 10 вершин).
Task 7: fix round 2/5 (2 addressed). Новый Critical (вне диффа, но в скоупе задачи — нормализатор сохраняет смысл): p_dedupe удаляет дубликат без pin → ∃ уходит под ν. Ruling: в цикл (раунд 3), т.к. Task 7 — ровно про это.
Task 7: fix round 3/5 — implementer reports done: global binder pin at parse in normalize (local pin removed), `? = T x` guard, fresh Renderer in order/colored_order, dup generator, holds.key narrow except, κ separated. 60 OK, 692 tok. Package review-7fix3-191613.diff; scoped re-review (opus) dispatched.
Concern (spec Task 10): pinned ∃ whose LCA moved deeper prints as explicit `ε` (e.g. `ε б ν φ387 б _ _`) — describe in spec.
Task 7: complete (working-tree checkpoint staged after re-review 3, review clean)
Ruling: P7-1 (out-of-diff, pre-existing) non-confluence `α x R F` vs `ν ε x (R ν F)` — one meaning, two canons on random formulas (not on 40 refs) — park to final-review fix wave, must be fixed before blind rerun — canonicality is core property; cost if wrong: spec examples print a non-canonical α form.
Minor P7-2: wild() IndexError in Wild.nm when name pool exhausted (lang.py:1670), AttributeError Lst.head (lang.py:1708) — final wave.
Minor P7-3: order() renders per permutation (≤5000) — acceptable.
Task 8: implementer dispatched (opus). Ruling: Task 1 RuntimeWarning minor → CLI `--selfcheck` (lang `__main__` untouched) — avoids re-import; cost if wrong: warning persists on `-m translator.lang`.
Task 8: implementer DONE_WITH_CONCERNS (67 OK; selfcheck 643). Concerns→Task 10 spec: ∃ suffix «(где … — некоторые)»; fn-value time not glossed; future verb only in →-trigger. Package review-8-193545.diff; reviewer (opus) dispatched.
Task 8: review — 1 Important (gloss.py:254 crash on `^ θ …`), minors. Ruling: «одна сигнатура» for DANGEROUS = place sorts intersect (`*` matches all), not exact equality — Z9 risk is substitution that stays valid; cost if wrong: DANGEROUS longer than needed. Fix round 1 sent (+ gloss fuzz over Gen).
Task 8: minor (deferred): EN tense inside `!` is past; nested quotes «статус «готово»»; agreement «длина … равно 0».
Task 8: fix round 1/5 implementer DONE (68 OK); package review-8fix1-194127.diff; re-review (sonnet) dispatched.
Task 8: fix round 1/5 (3 addressed, 0 open). Task 8: complete (staged checkpoint, review clean)
Task 9: implementer dispatched (sonnet); confusables copied from scratchpad/dl (UTS#39 2026-08-06).
Ruling: P7-1 (α vs ν∃ non-confluence) + P7-2 (wild crashes) fixed as mini-task 9b after Task 9, before Task 10 — spec examples (≡ lines) and blind rerun depend on stable canon; cost: one extra implementer+review.
Task 9: implementer DONE_WITH_CONCERNS (72 OK, 692 tok). Variable б→в (б≈6 by UTS skeleton); VARS=вджлцшщыэюя. EXTRA confusables χ/x ε/e η/n μ/u ω/w. Names resembling numbers/core signs forbidden. Positions in LangError. → Task 10 spec + journey doc must use в and explain. Reviewer (sonnet) dispatched on review-9-195428.diff.
Task 9: review — 1 Important (in-message declared name twins pass: check_literals skel collapse) + minors 2-5 sent in fix round 1. Minor (deferred → Task 10): stale б in plan/docs/notes/bench.
Task 9: fix round 1/5 (4 addressed, 0 open). Task 9: complete (staged checkpoint, review clean). Minor: twin message names whichever iter_nodes meets first.
Task 9b: brief written (P7-1/P7-2); implementer dispatched (opus).
Task 9b: implementer DONE_WITH_CONCERNS (75 OK, refs unchanged 692 tok). α canonical where ν∃ has unique α equivalent; empty α → `ν (R ν B)`; wild fixed (9869×5 0 crash). Concerns → Task 10: non-empty domain assumption; empty α print; under `!` `ν (D ∧ α y …)` with trigger x now rejected. Reviewer (opus) on review-9b-201357.diff.
Task 9b: review Approved; Ruling: minors 1 (empty universe) & 2 (→-policy form-dependent) are load-bearing for Task 10 spec → fix round 1 now; minor 4 (Wild.spare conservative) note only.
Task 9b: fix round 1 implementer DONE (76 OK): →-policy checked once on normalized form by polarity; empty universe → [UNI0]; nu_ex helper. Re-review (opus) on review-9bfix1-202453.diff.
Task 9b: fix round 1/5 (2 addressed, 1 open — →-policy form-dependent via DUAL; residual P7-1: `α в R < a b` vs `ν (R ≥ a b)` two canons).
Ruling: «через →» policy = under `!`, positive universal over trigger x (α or ν∃¬ form) is rejected only if body has a positive existence of ANOTHER event (reaction); constraints on x's own properties / prohibitions allowed — event atoms never dualize, so policy is a function of meaning; cost if wrong: some α-condition-on-x orders accepted that pilot wanted routed to →.
Task 9b: fix round 2 implementer DONE (76 OK; 4 forms → one canon verified). Re-review (opus) on review-9bfix2-203628.diff.
Task 9b: fix round 2/5 (2 addressed, 0 open). Task 9b: complete (staged checkpoint, review clean).
Task 9b: minor (deferred → final wave): `reaction` counts only φ atoms; β onset (event per is_trigger) in body not treated as reaction. Ruling: β should count as reaction — fix in final wave.
Task 9b: out-of-scope: holds differs for same canon under κ with MIRROR of comparison (oracle key not closed under mirror) — known harness limitation (κ checked by idempotence only); final review to judge.
Task 10: implementer dispatched (opus) with task-10-items.md.
Plan 2 prep: bench/blind2/{meanings.md (60, no service lines), header-M.txt, header-H.txt (holdout names; users=σ143 here vs σ303 in M — separate sessions)}.
Task 10: implementer DONE_WITH_CONCERNS (81 OK; spec 8488 tok, 86 examples). Concerns: corpus-literal check only on records (prose metavars F,A,C,X); items vs code mismatches (= φ198 φ198 canonical; «двойник кода» only latin+3 digits; in-message redeclare = «объявлено с другим сортом»); normalizer gap `< в T` vs `< χ114 в T` → final wave. Reviewer (opus) on review-10-205911.diff.
Plan 2 prep: bench/blind2/score.py (validity, ==ref, pairwise/all-equal, tok vs ENp/JSON over M+H) — smoke-tested on refs: 40/40, 0.70×ENp.
Task 10: review — Needs fixes: Important ×4 (event-vs-moment comparison two canons; «или»/enumeration two canons; «индекс» for value-at-moment undefined — inexpressible; «всякий раз» in past α vs →), minors 5–11 (holdout names G/T4/T5 in spec, metavars F A C X, ν () unparseable canon, budget).
Ruling: add operator `λ T F` (value/state at moment T; ∀ moments of interval I) — completeness > compactness (user); λ free, no UTS twin; H06/H18/H19 otherwise inexpressible; cost if wrong: +1 operator to learn, spec budget.
Ruling: code fixes as Task 10b (fresh opus implementer, brief task-10b-brief.md): λ, event/moment canon, disjunction expansion, parseable canon, β as reaction. Then Task 10 fix round 1 (resume spec implementer) for spec text.
User 2026-12-27: после текущей итерации (10b + правка спеки), если ревью найдёт ещё проблемы — запустить агента на fable для поиска и устранения проблем.
Task 10b: implementer DONE_WITH_CONCERNS (93 OK, spec 8499 tok, refs unchanged). Event-vs-moment canon = explicit χ114/χ101 (accepted). Ruling: interval term `~ a b` (closed) in interval positions — H19/H16-type «с 03:00 до t0» otherwise inexpressible; cost: position-dependent arity of ~. Round 1 sent.
Task 10b: round 1 done (98 OK); reviewer (opus) on review-10b-213558.diff. Task 10: fix round 1/5 sent to spec implementer (Important 1–4 + minors) in parallel (spec-only writes).
Task 10b: review — Needs fixes: Important ×4 (λ t0 removed in φ-atom place changes holds; ev_cmp under oracles changes oracle key; numeric T in λ syntax-dependent + p_terms changes meaning; `~ a b` synonyms of ζ/event — multiple canons), minors (p_enum ground equalities; ∃ over «или» not distributed; contradiction/tautology reason by list owner; empty interval U vs LangError; "заголов" substring filter; nested λ now_free; ^S ev_cmp; gloss case).
Ruling (per user instruction): iteration found more problems → after spec agent finishes, launch fable agent to hunt+fix (10b findings + spec sync); independent opus re-review after.
Task 10: fix round 1 done (98 OK; spec 8490 tok, 63 ex; leak test whole-file incl. holdout + blind2 headers). Task 10c (fable hunt+fix) dispatched; baseline staged.
Task 10c (fable): DONE_WITH_CONCERNS (102 OK; spec 8464 tok, 63 ex; refs unchanged). A1–4 fixed; 3 hunt cycles + 3800-formula control 0 defects; holds sped up. Remaining minors listed in task-10c-report.md. Independent re-review (opus) on review-10c-222835.diff.
Task 10c: re-review — A1–4 + minors ADDRESSED; new Important N1 (oracle key val≠Name regression) and N2 (spec «interval at moment = start» vs holds whole-interval for = and ~ t a b). Ruling: spec rule applies uniformly (code to spec); also canonize `≥ x a ≤ x b` ≡ `~ x a b`. Fable round 2 sent. Non-blocking minors: p_enum ground equalities, ∃ over «или», refusal reason text, `λ + χ172 x 0`.
Task 10c: fable round 2 DONE (104 OK; spec 8490; refs unchanged): N1 key named values as Name; N2 holds to spec (start), →. Re-review (opus) on review-10c2-224002.diff.
Task 10c (correction of previous line): N2 rule `≥ x a ≤ x b` → `~ x a b` for points.
Task 10c: re-review round 2 — N1/N2/minor ADDRESSED; new Important: `~` merge ignores angle domain (χ420) → fable round 3 sent (+ spec: `=` on events = identity).
Task 10c: round 3 done (104 OK; spec 8500; angle guard verified 0/100 diff); re-review (sonnet) on review-10c3-224549.diff.
Task 10c: fix round 3 (1 addressed, 0 open). Task 10b/10c: complete. Task 10: complete (spec 8500/8500 tok, 63 ex, 104 OK).
All plan tasks complete → final whole-branch review (opus).
Plan 2 prep: bench/blind2/brief.md (encoders A/B/C, decoders D1/D2, judge; thresholds). decode-input.txt = 40 ref M + 20 H canons from encoder B (built after encoders).
Final review: Important I1 (p_dedupe keeps ∃-duplicate conjunct; H13 two canons), I2 (sort of compound terms unchecked → nonsense valid, non-idempotent, gloss crash), I3 (CLI no --header), I4 (M19 stale in blind2/meanings.md); minors M1–M7.
Controller fixed own prep files: I4 (M meanings resynced from corpus.md — only M19 differed), M1 (score.py zero-guard, any exception = ERR, canon+raw tokens).
Final fix wave: ONE fix agent on fable (user prefers fable for hunt+fix) with I1, I2, I3, M2, M3, M4, M7.
Final deliverable 1: docs/theta-guide.md writer dispatched (opus) in parallel with fix wave (no shared files).
Deliverable 1 done: docs/theta-guide.md (~15k words, 170 examples verified by CLI; verify script scratchpad/verify.py). Guide author found spec≠code: >/≥ ends phrase (spec:109) → sent to fix wave; minors (domain bounds rule text, empty future window, brackets wording).
Final fix wave (fable): DONE_WITH_CONCERNS (108 OK; spec 8490, 64 ex; refs unchanged; guide 170/170). I1–I3, M2–M4, M7, K1–K4 fixed. Concerns: K3 narrowed to future default + strict <; tautology-by-header refusal for `= в log.txt σ332 в`; *-valued functions unchecked sort. Scoped re-review (opus) on review-finalfix-232226.diff.

## Директива пользователя (после финальной волны fable)
User: разрешена не больше 1 итерации поиска+исправления ошибок, дальше финал; открытые проблемы просто зафиксировать.
Ruling: итерация = находки текущего scoped re-review (opus) + одна волна fable (поиск+исправление), проверяю тестами сам, без повторного ревью; слепой прогон остаётся как измерение (не как цикл исправлений): его находки только фиксируются в docs/theta-journey.md «Открытые проблемы» — пользователь запретил новые циклы — если прогон найдёт серьёзное, исправит уже пользователь.
Final fix wave re-review (opus): все находки ADDRESSED, новых Critical/Important нет, готово к слепому прогону. Minor: stdin UnicodeDecodeError → traceback; H13 тест противоречив (holds тривиален); вне области: подпись отказа тавтологии «противоречие», `< χ299 api web` (число vs имя) принимается, тавтологии с разными именами — разные каноны.
Ruling: последняя (разрешённая пользователем) итерация — fable: эти Minor + вне-области + ограниченный поиск; spec/theta.md не трогать (параллельно идут кодировщики слепого прогона, они читают спеку) — если исправление требует правки спеки, только записать как открытую проблему — цена: часть дыр остаётся открытой.
Last wave (fable): DONE_WITH_CONCERNS; проверено мной: Ran 113 tests OK; check_guide 170/170 FAIL 0; spec/docs/bench/proto не тронуты. Открытые (из отчёта): `α x (⊤) B(x)` отвергается как тавтология; текст эвристики «t0 не объявлено» в руководстве; ground-противоречие внутри тела →/оракула отвергает сообщение.
Blind2 encoders A(sonnet) B(opus) C(sonnet): valid 59/59/58 из 60; ==ref(M) 34/37/36; A==B 82% (порог 90% — не пройден), B==C 88%, A==C 80%; ТЕКСТ 47/60; токены canon 0.73–0.74×ENp, 0.55–0.56×JSON на 60.
Ruling: H11 (ограничение со счётом под α по вызову) отвергнут политикой «через →» у всех трёх — ложное срабатывание (верхняя граница # не реакция) — не исправляю (директива пользователя), фиксирую в открытых; в decode-input H11 взят как написан B — цена: декодер читает не-canon запись.
Blind2 judge (opus): encoders ВЕРНО 141/180 (M 114/120, H 27/60); НЕВАЛИДНО 4; ТЕКСТ/КАНОН/СМЫСЛ 47/2/11; decoders 119/120, ДВОЯКО 0; M04/M21 3/3. Thresholds: decoder, ДВОЯКО, spec, M04/M21 — pass; A==B 82%, tokens 0.73×ENp / 0.55–0.56×JSON — fail. Open problems → judge.md + docs/theta-journey.md §7 (per user directive, no fixes).
Journey doc: §3.12, §4.6, §7, §8, diagram updated; 3 mermaid blocks render (mermaid-cli 11.4.2).

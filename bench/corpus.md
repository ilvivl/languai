# Тестовый корпус смыслов

Единица корпуса — **смысл**, а не фраза. Поле «Смысл» — эталон: точное содержание, которое должно быть передано без потерь и без добавлений. Глоссы RU/EN — только для людей (EN многозначен и теряет смысл). **ENp** — точный английский пересказ эталона: главная базовая линия компактности. EN и JSON — дополнительные базовые линии (`bench/tokens.py`).

Соглашения для всех смыслов:
- S — отправитель сообщения, R — получатель, t0 — момент отправки сообщения.
- Если не сказано иное, сообщение — утверждение S, адресованное R.
- Имена и литералы (`A`, `log.txt`, `PostgreSQL`) передаются как есть.
- Время без часового пояса — UTC.

---

## A. События и описание мира

### M01 — событие с участниками
- RU: Агент A разобрал парсером файл log.txt.
- EN: Agent A parsed the file log.txt.
- ENp: Before now, agent A finished parsing (text to structure by a formal grammar) the contents of file log.txt.
- Смысл: Произошло событие e, завершённое до t0. Вид e: синтаксический разбор (преобразование текста в структуру по формальной грамматике). Исполнитель e: агент `A`. Вход e: содержимое файла `log.txt`.
- JSON: `{"act":"assert","event":{"type":"parse","agent":"A","input":{"file":"log.txt"},"time":"past","done":true}}`

### M02 — свойство объекта
- RU: Файл config.yaml пустой.
- EN: The file config.yaml is empty.
- ENp: Now, the contents of file config.yaml are 0 bytes long.
- Смысл: В момент t0 размер содержимого файла `config.yaml` равен 0 байт.
- JSON: `{"act":"assert","state":{"entity":{"file":"config.yaml"},"prop":"size_bytes","value":0,"time":"now"}}`

### M03 — событие с обстоятельствами
- RU: Вчера агент B быстро скопировал 3 файла из /src в /dst.
- EN: Yesterday agent B quickly copied 3 files from /src to /dst.
- ENp: During the calendar day before today, agent B copied exactly 3 files from directory /src to directory /dst (originals kept), taking under 1 second.
- Смысл: Произошло событие e: копирование (создание идентичных по содержимому файлов в новом месте; оригиналы остаются). Исполнитель: агент `B`. Объекты: ровно 3 файла. Источник: каталог `/src`. Назначение: каталог `/dst`. Время e: в пределах календарных суток, предшествующих суткам t0. Длительность e меньше 1 секунды.
- JSON: `{"act":"assert","event":{"type":"copy","agent":"B","object":{"files":3},"from":"/src","to":"/dst","date":"yesterday","duration_lt_s":1}}`

### M04 — причина
- RU: Сборка упала, потому что не хватило памяти.
- EN: The build failed because memory ran out.
- ENp: Before now, the build process exited with an error, caused by it running out of free RAM (without that, it would not have failed).
- Смысл: Произошло событие e1 до t0: процесс сборки завершился с ошибкой. Произошло событие e2 до t0: свободная оперативная память процесса сборки исчерпалась. e2 — причина e1 (без e2 не было бы e1).
- JSON: `{"act":"assert","event":{"type":"build","status":"failed","cause":{"type":"out_of_memory"}},"time":"past"}`

### M05 — часть и целое, принадлежность
- RU: Функция parse() находится в модуле utils и принадлежит команде X.
- EN: The function parse() is in module utils and is owned by team X.
- ENp: Function parse is part of module utils, and team X is responsible for function parse.
- Смысл: Функция с именем `parse` является частью модуля `utils`. Ответственный за функцию `parse` — команда `X`.
- JSON: `{"act":"assert","facts":[{"part":{"function":"parse"},"whole":{"module":"utils"}},{"entity":{"function":"parse"},"owner":{"team":"X"}}]}`

### M06 — изменение состояния
- RU: Статус задачи T7 сменился с «в работе» на «готово».
- EN: Task T7 status changed from "in progress" to "done".
- ENp: Before now, task T7's status changed from "in progress" to "done".
- Смысл: Произошло событие e до t0: значение статуса задачи `T7` перестало быть «в работе» и стало «готово».
- JSON: `{"act":"assert","event":{"type":"status_change","task":"T7","from":"in_progress","to":"done"},"time":"past"}`

### M07 — отношение между событиями во времени
- RU: Тесты запустились после того, как закончилась компиляция.
- EN: The tests started after compilation finished.
- ENp: Before now, a compilation and a test run happened, and the test run started after the compilation ended.
- Смысл: Были события e1 (компиляция) и e2 (запуск тестов), оба до t0. Начало e2 позже конца e1.
- JSON: `{"act":"assert","events":[{"id":"e1","type":"compile"},{"id":"e2","type":"run_tests"}],"order":{"e2.start":">","e1.end":true}}`

### M08 — отрицание события
- RU: Агент C не менял файл main.py.
- EN: Agent C did not modify main.py.
- ENp: There is no event before now in which agent C changed the contents of file main.py.
- Смысл: Не существует события e до t0, в котором агент `C` изменил содержимое файла `main.py`.
- JSON: `{"act":"assert","neg":true,"event":{"type":"modify","agent":"C","object":{"file":"main.py"}},"time":"past"}`

### M09 — местонахождение и физический мир
- RU: Сервер db1 стоит в дата-центре во Франкфурте.
- EN: Server db1 is located in a data center in Frankfurt.
- ENp: Now, physical machine db1 is inside a data-center building in Frankfurt am Main, Germany.
- Смысл: В t0 физическая машина `db1` находится внутри здания, являющегося дата-центром; это здание находится в городе Франкфурт-на-Майне (Германия).
- JSON: `{"act":"assert","state":{"entity":{"server":"db1"},"location":{"type":"datacenter","city":"Frankfurt am Main"},"time":"now"}}`

### M10 — описание сущности с несколькими свойствами
- RU: Красный автомобиль, который стоит у входа, принадлежит Ивану.
- EN: The red car parked at the entrance belongs to Ivan.
- ENp: The only car in context whose body color has sRGB hue within 345°–15° and saturation ≥ 0.5, and which is now stationary within 10 m of the building's entrance, is legally owned by the person Иван.
- Смысл: Существует ровно один (в контексте S и R) автомобиль x, такой что: цвет кузова x в sRGB имеет оттенок (hue HSV) в интервале [345°; 360°) ∪ [0°; 15°] и насыщенность ≥ 0.5; в t0 x неподвижен и расстояние от x до входа в здание, о котором идёт речь, ≤ 10 м. Владелец x (юридический собственник) — человек `Иван`.
- JSON: `{"act":"assert","entity":{"type":"car","color":{"hue_deg":[345,15],"sat_min":0.5},"dist_to_entrance_m_max":10,"moving":false,"definite":true},"owner":{"person":"Иван"}}`

## B. Количество, кванторы, сравнение

### M11 — универсальный квантор
- RU: Все тесты в каталоге tests/ прошли.
- EN: All tests in tests/ passed.
- ENp: Every test in directory tests/ passed on its last run before now.
- Смысл: Для каждого теста x из каталога `tests/`: последний запуск x до t0 завершился успехом.
- JSON: `{"act":"assert","forall":{"test":{"dir":"tests/"}},"pred":{"last_run":"passed"}}`

### M12 — существование и количество
- RU: Ровно два из пяти серверов недоступны.
- EN: Exactly two of the five servers are unavailable.
- ENp: Of the 5 servers in context, exactly 2 do not respond to requests now; the other 3 do.
- Смысл: Есть множество серверов мощностью 5 (известное в контексте). В t0 ровно 2 его элемента не отвечают на запросы; остальные 3 отвечают.
- JSON: `{"act":"assert","set":{"type":"server","size":5},"count":{"exactly":2,"pred":"unavailable"},"time":"now"}`

### M13 — сравнение
- RU: Запрос Q1 выполняется в 3 раза дольше, чем Q2.
- EN: Query Q1 takes three times as long as Q2.
- ENp: Over all measurements before now, query Q1's median execution time is 3 times query Q2's median execution time.
- Смысл: Медиана времени выполнения запроса `Q1` по всем замерам до t0 равна 3 × медиана времени выполнения запроса `Q2` по всем замерам до t0.
- JSON: `{"act":"assert","compare":{"a":{"query":"Q1","metric":"exec_time"},"b":{"query":"Q2","metric":"exec_time"},"ratio":3}}`

### M14 — числовая величина с единицами и диапазоном
- RU: Задержка составляет от 120 до 150 миллисекунд.
- EN: Latency is between 120 and 150 milliseconds.
- ENp: Now, the measured response latency of the system in context is within 120–150 ms inclusive.
- Смысл: В t0 измеренная задержка ответа (о системе, обсуждаемой в контексте) лежит в замкнутом интервале [120 мс; 150 мс].
- JSON: `{"act":"assert","measure":{"metric":"latency","unit":"ms","min":120,"max":150},"time":"now"}`

### M15 — вложенные кванторы
- RU: У каждого сервиса есть хотя бы один владелец.
- EN: Every service has at least one owner.
- ENp: For every service s, at least one person or team is responsible for s.
- Смысл: Для каждого сервиса s существует хотя бы одна сущность o (человек или команда), такая что o — ответственный за s.
- JSON: `{"act":"assert","forall":{"var":"s","type":"service"},"exists":{"var":"o","min":1,"rel":{"owner_of":"s"}}}`

### M16 — превосходная степень
- RU: Самый большой файл в репозитории — data.bin.
- EN: The largest file in the repository is data.bin.
- ENp: Now, file data.bin is strictly the largest by byte size among all files in the repository in context.
- Смысл: Среди всех файлов репозитория (обсуждаемого в контексте) в t0 файл `data.bin` имеет строго наибольший размер в байтах.
- JSON: `{"act":"assert","argmax":{"set":{"type":"file","in":"repo"},"metric":"size_bytes"},"value":{"file":"data.bin"}}`

### M17 — пропорция
- RU: Около 40% запросов приходят с мобильных устройств.
- EN: About 40% of requests come from mobile devices.
- ENp: In the 24 hours before now, 38–42% of requests to the system in context were sent from mobile devices.
- Смысл: Доля запросов (к обсуждаемой системе, за последние 24 часа до t0), отправленных с мобильных устройств, лежит в интервале [38%; 42%].
- JSON: `{"act":"assert","ratio":{"num":{"type":"request","source":"mobile"},"den":{"type":"request"},"min":0.38,"max":0.42,"window":"24h"}}`

## C. Время, модальность, мнения, частичное знание

### M18 — будущее и план
- RU: Завтра в 10:00 агент D запустит миграцию базы.
- EN: Tomorrow at 10:00 agent D will start the database migration.
- ENp: Planned, not yet fact: agent D will start the schema migration of the database in context at 10:00 UTC tomorrow.
- Смысл: Запланировано событие e: начало миграции схемы базы данных (обсуждаемой в контексте). Исполнитель: агент `D`. Начало e: 10:00 UTC календарных суток, следующих за сутками t0. Статус: намерение/план, не совершившийся факт.
- JSON: `{"act":"assert","plan":{"type":"start_migration","agent":"D","target":"db","at":"tomorrow 10:00Z"}}`

### M19 — длительность и повторяемость
- RU: Бэкап делается каждые 6 часов и занимает около 20 минут.
- EN: A backup runs every 6 hours and takes about 20 minutes.
- ENp: Now a schedule is in effect that starts a backup every 6 hours, and every backup it started before now lasted 15–25 minutes.
- Смысл: В t0 в системе действует расписание: запускать событие вида «резервное копирование» каждые 6 часов. Длительность каждого события, запущенного по этому расписанию и завершённого до t0, лежит в интервале [15 мин; 25 мин].
- JSON: `{"act":"assert","schedule":{"type":"backup","every":"6h","duration_min":15,"duration_max":25}}`

### M20 — возможность и необходимость
- RU: Этот запрос может вернуть пустой результат, но не может упасть.
- EN: This query may return an empty result but cannot fail.
- ENp: Query q in context has a valid execution returning zero rows and has no valid execution ending in an error.
- Смысл: Для запроса q (обсуждаемого): существует допустимое исполнение q, результат которого — пустое множество строк. Не существует допустимого исполнения q, которое завершается ошибкой.
- JSON: `{"act":"assert","subject":{"query":"q"},"possible":{"result":"empty"},"impossible":{"status":"error"}}`

### M21 — убеждение с уверенностью
- RU: Я на 80% уверен, что причина — утечка памяти.
- EN: I am 80% sure the cause is a memory leak.
- ENp: I assign probability 0.8 to: the cause of the failure in context is a memory leak (memory allocated and never freed, usage growing without bound).
- Смысл: S приписывает вероятность 0.8 утверждению: «причина обсуждаемого сбоя — утечка памяти (память выделяется и не освобождается, рост потребления без ограничения)».
- JSON: `{"act":"assert","belief":{"holder":"S","p":0.8,"prop":{"cause":"memory_leak"}}}`

### M22 — мнение третьего лица
- RU: Агент E считает, что тесты флакают, а я — нет.
- EN: Agent E believes the tests are flaky; I don't.
- ENp: Agent E assigns probability above 0.5, and I assign probability at most 0.5, to: the tests in context give different results across runs with unchanged code.
- Смысл: Агент `E` приписывает P вероятность > 0.5. S приписывает P вероятность ≤ 0.5. P = «результат обсуждаемых тестов меняется между запусками при неизменном коде».
- JSON: `{"act":"assert","beliefs":[{"holder":"E","p_gt":0.5,"prop":{"tests":"flaky"}},{"holder":"S","p_le":0.5,"prop":{"tests":"flaky"}}]}`

### M23 — частичное знание
- RU: Файл кто-то удалил, но я не знаю кто.
- EN: Someone deleted the file, but I don't know who.
- ENp: Before now, someone deleted the file in context; I do not know who.
- Смысл: Существует событие e до t0: удаление файла (обсуждаемого) с исполнителем x. S не знает, кто такой x (S не может назвать x).
- JSON: `{"act":"assert","event":{"type":"delete","agent":"?","object":{"file":"ref"}},"unknown":["agent"]}`

### M24 — источник знания
- RU: Судя по логам, сервис перезапускался дважды.
- EN: According to the logs, the service restarted twice.
- ENp: Before now, the service in context restarted exactly 2 times within the period its logs cover; I inferred this from its log records, not by direct observation.
- Смысл: До t0 обсуждаемый сервис перезапускался ровно 2 раза (за период, охваченный логами). Основание S: S вывел это из записей журналов сервиса, а не наблюдал напрямую.
- JSON: `{"act":"assert","event":{"type":"restart","subject":"service","count":2},"evidence":"logs"}`

### M25 — условие
- RU: Если нагрузка превысит 90%, добавь ещё один экземпляр.
- EN: If load exceeds 90%, add one more instance.
- ENp: Request: whenever the CPU load of the service in context goes above 90%, start exactly 1 more instance of that service.
- Смысл: Поручение S → R: всякий раз, когда загрузка CPU обсуждаемого сервиса становится больше 90%, R должен запустить ещё ровно 1 экземпляр этого сервиса.
- JSON: `{"act":"request","rule":{"if":{"metric":"cpu_load","gt":0.9},"then":{"action":"scale_up","delta":1}}}`

### M26 — контрфактическое
- RU: Если бы кэш был включён, запрос занял бы меньше секунды.
- EN: If caching had been enabled, the query would have taken less than a second.
- ENp: Caching was off during the query run in context; in a situation differing only in caching being on, that run would have taken under 1 second.
- Смысл: Кэш при обсуждаемом выполнении запроса был выключен. S утверждает: в ситуации, отличающейся только тем, что кэш включён, время выполнения этого запроса было бы меньше 1 секунды.
- JSON: `{"act":"assert","counterfactual":{"if":{"cache":"on"},"then":{"exec_time_lt_s":1}},"actual":{"cache":"off"}}`

## D. Координация задач

### M27 — поручение
- RU: Сделай ревью PR #42 до 18:00.
- EN: Review PR #42 by 18:00.
- ENp: Request: complete a code review (read the changes, assess correctness, leave comments or approval) of pull request #42 before 18:00 UTC today.
- Смысл: Поручение S → R: R должен выполнить код-ревью (прочитать изменения, оценить корректность, оставить замечания или одобрение) pull request `#42`, завершив до 18:00 UTC суток t0.
- JSON: `{"act":"request","task":{"type":"code_review","target":{"pr":42},"deadline":"18:00Z"}}`

### M28 — вопрос да/нет
- RU: Миграция уже применена?
- EN: Has the migration been applied?
- ENp: Question: before now, was the database migration in context applied? Answer yes or no.
- Смысл: Вопрос S → R: истинно ли, что до t0 обсуждаемая миграция базы данных была применена? Ожидается ответ «да» или «нет».
- JSON: `{"act":"ask","yesno":{"event":{"type":"apply_migration"},"time":"past"}}`

### M29 — вопрос о значении
- RU: Сколько свободного места на диске?
- EN: How much free disk space is there?
- ENp: Question: how many bytes of free disk space does the machine in context have now?
- Смысл: Вопрос S → R: каков в t0 объём свободного места на диске (обсуждаемой машины), в байтах? Ожидается число.
- JSON: `{"act":"ask","value":{"metric":"disk_free","unit":"bytes","time":"now"}}`

### M30 — согласие с условием
- RU: Хорошо, сделаю, но не раньше завтра.
- EN: OK, I'll do it, but not before tomorrow.
- ENp: I accept your last request and commit to doing it, starting no earlier than the start of tomorrow.
- Смысл: S принимает последнее поручение R. S обязуется выполнить его; выполнение начнётся не раньше начала суток, следующих за сутками t0.
- JSON: `{"act":"accept","ref":"last_request","constraint":{"start_not_before":"tomorrow"}}`

### M31 — отказ с причиной
- RU: Не могу: у меня нет доступа к репозиторию.
- EN: I can't: I don't have access to the repository.
- ENp: I decline your last request: I lack the access rights to the repository in context that it requires.
- Смысл: S отклоняет последнее поручение R. Причина: S не имеет прав доступа к репозиторию (обсуждаемому), необходимых для выполнения.
- JSON: `{"act":"reject","ref":"last_request","reason":{"missing":"repo_access"}}`

### M32 — отчёт о результате
- RU: Готово: исправил 2 бага, 1 остался.
- EN: Done: fixed 2 bugs, 1 remains.
- ENp: Your last request is done: before now, as part of it, I fixed exactly 2 code bugs, and exactly 1 known bug related to it remains unfixed.
- Смысл: S сообщает о завершении последнего поручения. До t0 S в рамках этого поручения исправил ровно 2 ошибки в коде. В t0 ровно 1 известная ошибка (из числа относящихся к поручению) не исправлена.
- JSON: `{"act":"report","ref":"last_request","status":"done","fixed":2,"remaining":1}`

### M33 — ошибка исполнения
- RU: Команда завершилась с кодом 137 через 5 минут.
- EN: The command exited with code 137 after 5 minutes.
- ENp: Before now, the command in context exited with code 137 after running 5 minutes (±30 s).
- Смысл: Выполнение обсуждаемой команды завершилось до t0 с кодом выхода 137. Длительность выполнения — 5 минут (±30 секунд).
- JSON: `{"act":"report","process":{"exit_code":137,"duration_s":300}}`

### M34 — ограничение
- RU: Не трогай ветку main и не трать больше 10 долларов на API.
- EN: Don't touch the main branch and don't spend more than $10 on the API.
- ENp: Until revoked: do not change branch main, and do not spend more than 10 USD in total on API calls.
- Смысл: Запрет S → R (до отмены): R не должен вносить изменения в ветку `main`. R не должен расходовать на вызовы API суммарно более 10 долларов США.
- JSON: `{"act":"request","constraints":[{"forbid":{"action":"modify","target":{"branch":"main"}}},{"limit":{"resource":"api_spend","unit":"USD","max":10}}]}`

### M35 — делегирование
- RU: Передай задачу T9 агенту F и сообщи мне, когда он закончит.
- EN: Hand task T9 over to agent F and tell me when it's finished.
- ENp: Request: (1) hand over execution of task T9 to agent F; (2) after F finishes T9, notify me of it.
- Смысл: Поручение S → R из двух частей: (1) R должен передать исполнение задачи `T9` агенту `F`; (2) после того как `F` завершит `T9`, R должен уведомить S о завершении.
- JSON: `{"act":"request","tasks":[{"type":"delegate","task":"T9","to":"F"},{"type":"notify","to":"S","when":{"event":"done","task":"T9","agent":"F"}}]}`

### M36 — предложение вариантов
- RU: Могу либо откатить коммит, либо выпустить хотфикс. Что выбрать?
- EN: I can either revert the commit or ship a hotfix. Which should I choose?
- ENp: I can do either a1, undo the commit in context with a new reverse commit, or a2, release an urgent fix to production. Question: which exactly one should I do?
- Смысл: S сообщает: S способен выполнить действие a1 (отмена обсуждаемого коммита новым обратным коммитом) и действие a2 (выпуск срочного исправления в продакшн). Вопрос S → R: какое ровно одно из a1, a2 S должен выполнить?
- JSON: `{"act":"ask","choose_one":[{"action":"revert_commit"},{"action":"release_hotfix"}]}`

## E. Ловушки многозначности (эталон фиксирует ОДИН смысл)

### M37 — «прочитал» = открыл и просмотрел
- RU: Агент A прочитал README.
- EN: Agent A read the README.
- ENp: Before now, agent A loaded the full contents of file README into its context (no claim about parsing, understanding or executing them).
- Смысл: До t0 агент `A` получил содержимое файла `README` в свой контекст целиком. Разбор, понимание и исполнение содержимого не утверждаются.
- JSON: `{"act":"assert","event":{"type":"load_into_context","agent":"A","object":{"file":"README"},"extent":"full"},"time":"past"}`

### M38 — «прочитал» = понял и усвоил
- RU: Агент A прочитал документацию по API и знает, как его вызывать.
- EN: Agent A has read the API docs and knows how to call it.
- ENp: Now, agent A knows how to form a correct call to the API in context, having learned it from that API's documentation.
- Смысл: В t0 агент `A` знает, как сформировать корректный вызов API (обсуждаемого). Это знание получено из документации этого API.
- JSON: `{"act":"assert","state":{"agent":"A","knows":{"how":"call","target":"api"},"source":{"doc":"api_docs"}},"time":"now"}`

### M39 — «сделал» = создал
- RU: Агент B сделал новый индекс на таблице users.
- EN: Agent B made a new index on the users table.
- ENp: Before now, agent B created a new database index on table users; no such index existed before.
- Смысл: До t0 агент `B` создал в базе данных новый индекс, построенный по таблице `users`; до этого события такого индекса не существовало.
- JSON: `{"act":"assert","event":{"type":"create","agent":"B","object":{"index":{"table":"users"}},"new":true},"time":"past"}`

### M40 — «взял» = принял на себя ответственность
- RU: Агент C взял задачу T3.
- EN: Agent C took task T3.
- ENp: Before now, agent C took on responsibility for doing task T3, so C is now T3's assignee (no claim that work started).
- Смысл: До t0 агент `C` принял на себя ответственность за выполнение задачи `T3`; с этого момента исполнитель `T3` — `C`. Начало работы над `T3` не утверждается.
- JSON: `{"act":"assert","event":{"type":"assign","task":"T3","assignee":"C","by":"self"},"time":"past"}`

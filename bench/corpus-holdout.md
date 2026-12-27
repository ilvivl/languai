# Отложенный корпус смыслов (holdout)

Зачем: финальный слепой прогон ТЭТА. Эти 20 смыслов не использовались при разработке языка; их кодируют свежие агенты по спеке, другие агенты декодируют обратно, судья сверяет с полем «Смысл». Понятия взяты из существующего словаря (`translator/dictionary.py`); новизна в структуре: вложенные кванторы, отрицание под временем и под причиной, счёт событий, интервалы, условные поручения, мнения о прошлом, «ровно n», «ни один», сроки «не позже», частичное знание «кто-то из…».

Формат и соглашения те же, что в `bench/corpus.md`:
- S — отправитель сообщения, R — получатель, t0 — момент отправки сообщения.
- Если не сказано иное, сообщение — утверждение S, адресованное R.
- Имена и литералы (`A`, `keys.txt`, `#8`) передаются как есть.
- Время без часового пояса — UTC.
- Поле «Смысл» — эталон: точное содержание без потерь и без добавлений. RU/EN — глоссы для людей (EN может быть многозначен), ENp — точный английский пересказ, JSON — дополнительная базовая линия.
- Строка «Ближайший M» — только для авторов корпуса; кодировщику её не показывают.

---

## A. Описание мира

### H01 — отрицание существования, привязанное к последнему событию
- RU: Ни один тест из набора smoke не прогоняли после последнего изменения ветки main.
- EN: None of the smoke tests have been run since the last change to main.
- ENp: Let c be the latest change to branch main before now; no run of test suite smoke or of any test in it started after c ended and before now.
- Смысл: Пусть e0 — последнее до t0 событие, в котором какой-либо агент внёс изменение в ветку `main` (e0 существует). Не существует события e — прогона набора тестов `smoke` или любого входящего в него теста (любым исполнителем), — начало которого позже конца e0 и раньше t0.
- JSON: `{"act":"assert","neg":true,"event":{"type":"run_tests","target":{"suite":"smoke","or_member":true},"start_after":{"last":{"type":"modify","target":{"branch":"main"}},"edge":"end"},"before":"now"}}`
- Ближайший M: M08 (там отрицание одного события за всё прошлое; здесь отрицание над членами множества в окне, открытом относительным якорем «последнее событие»).

### H02 — счёт событий в окне, нижняя граница
- RU: За последний час сервис auth перезапускался как минимум трижды.
- EN: Service auth has restarted at least three times in the last hour.
- ENp: The number of restarts of service auth that started within the hour before now is at least 3.
- Смысл: Число событий «перезапуск сервиса `auth`», начало которых лежит в интервале [t0 − 1 ч; t0), не меньше 3.
- JSON: `{"act":"assert","count":{"event":{"type":"restart","service":"auth"},"window":{"from":"now-1h","to":"now"},"min":3}}`
- Ближайший M: M24 (там «ровно 2» за период логов с указанием источника; здесь нижняя граница, явное скользящее окно, источник не указан).

### H03 — «ровно по одному» для каждого элемента
- RU: Вчера агент B сделал по одному бэкапу баз orders и users.
- EN: Yesterday agent B backed up the orders and users databases once each.
- ENp: During the calendar day before today, agent B ran exactly one backup of database orders and exactly one backup of database users.
- Смысл: Для каждой базы данных x из {`orders`, `users`}: число событий «резервное копирование x, исполнитель — агент `B`», произошедших в пределах календарных суток, предшествующих суткам t0, равно ровно 1.
- JSON: `{"act":"assert","forall":{"db":["orders","users"]},"count":{"event":{"type":"backup","agent":"B"},"date":"yesterday","exactly":1}}`
- Ближайший M: M12 (там «ровно n» по одному множеству в t0; здесь дистрибутивный счёт прошлых событий отдельно для каждого названного объекта).

### H04 — частичное знание «кто-то из…»
- RU: Файл keys.txt удалил кто-то из агентов A и B, но кто именно — не знаю.
- EN: Either agent A or agent B deleted keys.txt, but I don't know which.
- ENp: Before now, file keys.txt was deleted by an agent who is A or B; I do not know which of the two.
- Смысл: Существует событие e до t0: удаление файла `keys.txt`; исполнитель e — агент x. x — это `A` или `B`. S не знает, кто из них x (S не может назвать x).
- JSON: `{"act":"assert","event":{"type":"delete","object":{"file":"keys.txt"},"agent":{"one_of":["A","B"]},"time":"past"},"unknown":["agent"]}`
- Ближайший M: M23 (там исполнитель неизвестен вовсе; здесь круг кандидатов сужен до двух названных агентов и файл назван).

### H05 — мнение третьего лица о прошлом событии
- RU: Агент E на 70% уверен, что миграцию m5 вчера применил агент D.
- EN: Agent E is 70% sure that agent D applied migration m5 yesterday.
- ENp: Agent E assigns probability 0.7 to: during the calendar day before today, agent D applied migration m5.
- Смысл: Агент `E` приписывает вероятность 0.7 утверждению P. P = «существует событие e: агент `D` применил миграцию `m5` к базе данных; e произошло в пределах календарных суток, предшествующих суткам t0».
- JSON: `{"act":"assert","belief":{"holder":"E","p":0.7,"prop":{"event":{"type":"apply_migration","agent":"D","migration":"m5","date":"yesterday"}}}}`
- Ближайший M: M22 (там пороги вероятности о свойстве тестов у двух держателей; здесь точная вероятность одного третьего лица о прошлом событии с исполнителем и датой).

### H06 — свойство на всём прошлом интервале
- RU: Весь вчерашний день задержка системы api-gw держалась ниже 200 мс.
- EN: Latency of api-gw stayed under 200 ms all day yesterday.
- ENp: At every moment of the calendar day before today, the measured response latency of system api-gw was below 200 ms.
- Смысл: Для каждого момента t из календарных суток, предшествующих суткам t0: измеренная в t задержка ответа системы `api-gw` строго меньше 200 мс.
- JSON: `{"act":"assert","forall_time":{"date":"yesterday"},"measure":{"system":"api-gw","metric":"latency","unit":"ms","lt":200}}`
- Ближайший M: M14 (там значение в точке t0 в замкнутом интервале; здесь квантор по всем моментам прошлого интервала и строгая верхняя граница).

### H07 — величина промежутка между событиями
- RU: Миграцию m3 применили через 5–10 минут после того, как агент D закончил ревью PR #17.
- EN: Migration m3 was applied 5 to 10 minutes after agent D finished reviewing PR #17.
- ENp: Before now, agent D did a code review of pull request #17 and someone applied migration m3; the application started 5–10 minutes (inclusive) after the review ended.
- Смысл: До t0 были события e1 и e2. e1: код-ревью pull request `#17`, исполнитель — агент `D`. e2: применение миграции `m3` к базе данных (исполнитель не указан). (Начало e2) − (конец e1) лежит в замкнутом интервале [5 мин; 10 мин].
- JSON: `{"act":"assert","events":[{"id":"e1","type":"code_review","agent":"D","pr":17},{"id":"e2","type":"apply_migration","migration":"m3"}],"gap":{"from":"e1.end","to":"e2.start","min_s":300,"max_s":600},"time":"past"}`
- Ближайший M: M07 (там только порядок; здесь количественный промежуток с двумя границами и разные участники).

### H08 — сравнение с суммой
- RU: Запрос Q3 выполняется не быстрее, чем Q1 и Q2 вместе взятые.
- EN: Q3 runs no faster than Q1 and Q2 combined.
- ENp: Over all measurements before now, query Q3's median execution time is at least the sum of the median execution times of Q1 and Q2.
- Смысл: Медиана времени выполнения запроса `Q3` по всем замерам до t0 ≥ (медиана времени выполнения `Q1` по всем замерам до t0) + (медиана времени выполнения `Q2` по всем замерам до t0).
- JSON: `{"act":"assert","compare":{"a":{"query":"Q3","metric":"median_exec_time"},"op":">=","b":{"sum":[{"query":"Q1","metric":"median_exec_time"},{"query":"Q2","metric":"median_exec_time"}]}}}`
- Ближайший M: M13 (там отношение двух величин; здесь нестрогое неравенство с суммой двух других).

### H09 — «всякий раз» в описании прошлого (∀ событие ∃ событие)
- RU: Каждый раз, когда агент A собирал репозиторий core, после этого прогонялся набор тестов unit.
- EN: Every time agent A built the core repo, the unit test suite was run afterwards.
- ENp: For every build of repository core by agent A before now, a run of test suite unit started after that build ended and before now.
- Смысл: Для каждого события e1 до t0 — сборки репозитория `core`, исполнитель — агент `A` — существует событие e2: прогон набора тестов `unit` (любым исполнителем), начало которого позже конца e1 и раньше t0.
- JSON: `{"act":"assert","forall":{"var":"e1","event":{"type":"build","agent":"A","target":{"repo":"core"}},"time":"past"},"exists":{"event":{"type":"run_tests","target":{"suite":"unit"}},"start_after":"e1.end","before":"now"}}`
- Ближайший M: M25 (там «всякий раз» как правило-поручение на будущее; здесь утверждение о прошлом с вложенными кванторами над событиями).

## B. Координация задач

### H10 — условное поручение: отсутствие события к сроку
- RU: Если к 15:00 PR #8 никто не отревьюит, сделай ревью сам — не позже 17:00.
- EN: If nobody has reviewed PR #8 by 15:00, review it yourself by 17:00.
- ENp: Request: if no one has completed a code review of pull request #8 by 15:00 UTC today, then you do a code review of it, finishing no later than 17:00 UTC today.
- Смысл: Условное поручение S → R. Условие: не существует события — код-ревью pull request `#8` любым исполнителем, — завершённого не позже 15:00 UTC суток t0. Если условие истинно, R должен выполнить код-ревью pull request `#8`, завершив его не позже 17:00 UTC суток t0 (момент 17:00 допустим). Если условие ложно, поручения нет.
- JSON: `{"act":"request","rule":{"if":{"neg":true,"event":{"type":"code_review","pr":8,"end_le":"15:00Z"}},"then":{"task":{"type":"code_review","pr":8,"agent":"R","deadline_le":"17:00Z"}}}}`
- Ближайший M: M27 (там безусловное поручение со сроком «до»; здесь однократное условие на отсутствие чужого события и нестрогий срок «не позже»).

### H11 — лимит частоты в скользящем окне
- RU: Пока не отменю, вызывай API pay не чаще 100 раз в час.
- EN: Until I say otherwise, call the pay API no more than 100 times per hour.
- ENp: Until revoked: in any 1-hour interval, make at most 100 calls to API pay.
- Смысл: Ограничение S → R, действующее с t0 до отмены его S: для любого интервала длиной 1 час число вызовов API `pay`, выполненных R и начатых в этом интервале, ≤ 100.
- JSON: `{"act":"request","constraints":[{"limit":{"event":{"type":"api_call","api":"pay","agent":"R"},"max":100,"window":"1h","sliding":true}}],"until":"revoked"}`
- Ближайший M: M34 (там суммарный лимит расходов и запрет; здесь лимит числа событий в любом часовом окне).

### H12 — поручение над множеством, заданным свойством, с выборочным уведомлением
- RU: Перезапусти все сервисы, которые сейчас не отвечают, и напиши мне про каждый, который так и не ожил.
- EN: Restart all services that are currently down, and tell me about any that don't come back.
- ENp: Request: (1) restart every service that is not responding to requests now; (2) for each of them that still does not respond after its restart, notify me that it does not respond.
- Смысл: Поручение S → R из двух частей. Пусть X — множество сервисов, которые в t0 не отвечают на запросы. (1) Для каждого x ∈ X R должен выполнить перезапуск x. (2) Для каждого x ∈ X, который после завершения своего перезапуска по (1) не отвечает на запросы, R должен сообщить S, что x не отвечает.
- JSON: `{"act":"request","tasks":[{"forall":{"service":{"state":"not_responding","time":"now"}},"do":{"type":"restart"}},{"type":"notify","to":"S","foreach":{"service":"restarted","state":"not_responding","after":"restart"}}]}`
- Ближайший M: M35 (там две части про одну задачу; здесь квантор по множеству, определённому свойством в t0, и уведомление только о подмножестве).

### H13 — отчёт о частичном выполнении и совершённой передаче
- RU: Из задач T1–T5 я закончил все, кроме T4, а T4 отдал агенту G.
- EN: Of tasks T1–T5 I finished all except T4, and I handed T4 off to agent G.
- ENp: Before now, I completed tasks T1, T2, T3 and T5; I have not completed T4; before now, I made agent G the assignee of T4.
- Смысл: Отчёт S. До t0 S завершил выполнение каждой из задач `T1`, `T2`, `T3`, `T5`. До t0 S не завершил выполнение задачи `T4`. До t0 S сделал агента `G` исполнителем задачи `T4`.
- JSON: `{"act":"report","done":{"agent":"S","tasks":["T1","T2","T3","T5"]},"not_done":{"agent":"S","task":"T4"},"event":{"type":"assign","task":"T4","assignee":"G","by":"S"},"time":"past"}`
- Ближайший M: M32 (там счёт исправленного и оставшегося в рамках поручения; здесь перечень с исключением и уже совершённая передача, а не поручение передать, как в M35).

### H14 — вопрос да/нет с исключением исполнителя и окном
- RU: Кто-нибудь, кроме агента B, менял main.py после 09:00?
- EN: Has anyone other than agent B modified main.py since 09:00?
- ENp: Question: between 09:00 UTC today and now, did anyone other than agent B change the contents of file main.py? Answer yes or no.
- Смысл: Вопрос S → R: истинно ли, что существует событие e, начавшееся в интервале (09:00 UTC суток t0; t0), в котором исполнитель x, отличный от агента `B` (агент, человек или команда), изменил содержимое файла `main.py`? Ожидается ответ «да» или «нет».
- JSON: `{"act":"ask","yesno":{"event":{"type":"modify","object":{"file":"main.py"},"agent":{"not":"B"},"start_after":"09:00Z"},"time":"past"}}`
- Ближайший M: M28 (там вопрос о названном событии; здесь существование под вопросом, исключение одного исполнителя и временное окно).

### H15 — условное обязательство
- RU: Возьму задачу T6, если у меня будет доступ к репозиторию core.
- EN: I'll take task T6 if I get access to the core repo.
- ENp: I commit: if I come to have the access rights to repository core needed to work with it, I will take on responsibility for task T6 and become its assignee; otherwise I commit to nothing.
- Смысл: Условное обязательство S. Условие: S имеет права доступа к репозиторию `core`, необходимые для работы с ним. Если условие выполнится, S примет на себя ответственность за выполнение задачи `T6` (станет её исполнителем). Если условие не выполнено, S ничего не обязуется.
- JSON: `{"act":"commit","if":{"state":{"agent":"S","has_access":{"repo":"core"}}},"then":{"event":{"type":"assign","task":"T6","assignee":"S","by":"self"}}}`
- Ближайший M: M30 (там согласие на поручение R с ограничением по времени; здесь собственное обязательство, обусловленное состоянием прав; сравни M31, где нехватка доступа — причина отказа).

## C. Ловушки многозначности (эталон фиксирует ОДИН смысл)

### H16 — «все … не»: отрицание под квантором
- RU: Все тесты набора regress не прошли.
- EN: All the regress tests didn't pass.
- ENp: For every test in test suite regress, its last run before now did not succeed (none passed; not merely "not all passed").
- Смысл: Для каждого теста x из набора тестов `regress`: последний до t0 прогон x не завершился успехом. Прочтение «не все тесты прошли» отвергнуто.
- JSON: `{"act":"assert","forall":{"test":{"suite":"regress"}},"pred":{"last_run":{"neg":"passed"}}}`
- Ближайший M: M11 (та же форма ∀, но отрицание стоит под квантором; EN-глосса допускает прочтение «не все»).

### H17 — «не … из-за»: отрицается причина, а не событие
- RU: Сервис billing не перезапустился из-за нехватки памяти.
- EN: Service billing didn't restart because of running out of memory.
- ENp: Before now, service billing restarted, and that restart was not caused by its process running out of free RAM (the actual cause is not stated).
- Смысл: До t0 произошло событие e: перезапуск сервиса `billing` (обсуждаемый перезапуск). Событие «свободная оперативная память процесса сервиса `billing` исчерпалась» не является причиной e. Действительная причина e не утверждается. Прочтение «перезапуска не было, потому что не хватило памяти» отвергнуто.
- JSON: `{"act":"assert","event":{"type":"restart","service":"billing","time":"past"},"not_cause":{"type":"out_of_memory"}}`
- Ближайший M: M04 (там причина утверждается; здесь при утверждённом событии отрицается причинная связь).

### H18 — «а сейчас нет»: эллипсис отрицает свойство, а не существование
- RU: Вчера в 12:00 файл a.txt был пустым, а сейчас нет.
- EN: At noon yesterday a.txt was empty, but not now.
- ENp: At 12:00 UTC yesterday, the contents of file a.txt were 0 bytes long; now file a.txt exists and its contents are longer than 0 bytes.
- Смысл: В момент 12:00 UTC календарных суток, предшествующих суткам t0, длина содержимого файла `a.txt` равнялась 0 байт. В t0 файл `a.txt` существует, и длина его содержимого больше 0 байт. Прочтение «сейчас файла нет» отвергнуто.
- JSON: `{"act":"assert","states":[{"entity":{"file":"a.txt"},"prop":"size_bytes","value":0,"at":"yesterday 12:00Z"},{"entity":{"file":"a.txt"},"prop":"size_bytes","gt":0,"time":"now"}]}`
- Ближайший M: M02 (там одно состояние в t0; здесь два состояния в разные моменты, связанные эллиптическим отрицанием).

### H19 — «лежит» = не отвечает (с момента)
- RU: Сервер db2 лежит с 03:00.
- EN: Server db2 has been down since 03:00.
- ENp: At every moment from 03:00 UTC today up to now, server db2 has not responded to requests (no claim about its physical position, the cause, or its state before 03:00).
- Смысл: Для каждого момента t из интервала [03:00 UTC суток t0; t0] сервер `db2` в t не отвечает на запросы. Физическое положение машины, причина и состояние до 03:00 не утверждаются.
- JSON: `{"act":"assert","state":{"entity":{"server":"db2"},"prop":"not_responding","since":"03:00Z","until":"now"}}`
- Ближайший M: M12 (там «не отвечает» как счёт по множеству в точке t0; здесь один названный сервер, интервал «с момента» и лексическая ловушка в духе M37–M40).

### H20 — «если» = один раз, не «всякий раз»
- RU: Сообщи мне, если сборка core упадёт.
- EN: Let me know if the core build fails.
- ENp: Request, one-time: if the build of repository core under discussion (the current one) ends with an error, notify me that it failed; this does not cover other builds.
- Смысл: Однократное поручение S → R. Условие: обсуждаемая (текущая) сборка репозитория `core` завершится с ошибкой. Если условие выполнится, R должен сообщить S, что эта сборка завершилась с ошибкой. О других сборках `core` поручения нет. Прочтение «всякий раз, когда сборка падает» отвергнуто.
- JSON: `{"act":"request","once":true,"rule":{"if":{"event":{"type":"build","target":{"repo":"core"},"ref":"current","status":"failed"}},"then":{"type":"notify","to":"S"}}}`
- Ближайший M: M25 (там «всякий раз» и действие масштабирования; здесь одно конкретное событие и уведомление, как в M35).

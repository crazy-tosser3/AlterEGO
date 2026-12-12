<div align="center">

# AlterEGO

**Автоответчик для Telegram Business, который отвечает за вас в вашем же стиле**

[![n8n](https://img.shields.io/badge/n8n-3.5.6-EA4B71?style=for-the-badge&logo=n8n&logoColor=white)](https://n8n.io)
[![Docker Compose](https://img.shields.io/badge/Docker_Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![Telegram Business](https://img.shields.io/badge/Telegram_Business-26A5E4?style=for-the-badge&logo=telegram&logoColor=white)](https://core.telegram.org/bots/api#business)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org)
[![SearXNG](https://img.shields.io/badge/SearXNG-search-475569?style=for-the-badge)](https://searxng.org)

</div>

## О проекте

AlterEGO — это сценарий [n8n](https://n8n.io), который подключается к вашему Telegram-аккаунту через **Telegram Business** и отвечает на входящие сообщения в выбранных чатах. Ответы пишет языковая модель в стиле, который вы описали сами: тон, длина, лексика, пунктуация.

Бот не отвечает на сообщения владельца, сообщения других ботов и неподдерживаемые типы вложений. Он не выдумывает факты: если нужен ответ владельца, модель отвечает нейтрально в его стиле. На прямой вопрос не скрывает, что он бот. Пишет на языке собеседника.

> Внутренние имена сохранены, чтобы не ломать регистрацию вебхука: файл `TextMail.json`, сценарий **TextMail_Buisness** в n8n и маршрут `/webhook/textmail`.

## Возможности

- 🤖 **Ответы от имени аккаунта.** Сообщения приходят в те же чаты, где пишут вам.
- ✍️ **Ваш стиль.** Команда `/setstyle` сохраняет описание стиля в PostgreSQL, `/style` показывает его.
- 🧠 **Память диалога.** Последние 10 сообщений каждого чата хранятся в PostgreSQL, поэтому ответы учитывают контекст.
- 🔎 **Поиск в интернете.** Агент может уточнить факты через встроенный SearXNG.
- 🛡️ **Защищённый вебхук.** Запросы принимаются только с секретным заголовком Telegram.
- 🖼️ **Фото.** Telegram-файл скачивается по `file_id` и передаётся vision-модели.
- 🎙️ **Голос и аудио.** До 180 секунд расшифровываются локальным Whisper-сервисом.
- 🎬 **Видео и кружки.** Модель получает до трёх кадров и расшифровку речи. Немой ролик можно понять по кадрам. Для длинного ролика используется миниатюра, если Telegram её прислал.
- 🚫 **Без спама.** Игнорируются сообщения владельца и ботов; стикеры и документы пропускаются.

## Как это работает

```mermaid
flowchart LR
    TG([Telegram]) -->|HTTPS| TUN[Туннель serveo]
    TUN --> WH[Webhook n8n<br/>POST /webhook/textmail]
    WH --> SW{Route Update}
    SW -->|business_message| LS[Load Style<br/>PostgreSQL]
    LS --> MD{Prepare Message}
    MD -->|текст| AG[AI Agent]
    MD -->|медиа| FILE[Telegram getFile + Download]
    FILE -->|фото или миниатюра| IMG[Attach Telegram JPEG]
    FILE -->|голос, аудио, видео| STT[Transcribe Locally]
    IMG --> AG
    STT --> AG
    LLM[LLM<br/>minimax-m4] --> AG
    MEM[Память чата<br/>PostgreSQL] --> AG
    WEB[SearXNG] --> AG
    AG --> RP[Reply to Business Chat]
    RP --> TG
    SW -->|"/setstyle"| SS[Save Style]
    SS --> CF[Подтверждение]
    SW -->|"/style"| SH[Показ стиля]
```

1. Telegram присылает обновление на вебхук n8n через туннель serveo. Запрос без секретного заголовка отклоняется.
2. Узел **Route Update** разделяет события: бизнес-сообщение, `/setstyle`, `/style`.
3. **Load Style** читает описание стиля из PostgreSQL.
4. **Prepare Message** выбирает тип входа. Фото остаётся бинарным изображением для vision-модели; голос, аудио и видео уходят во внутренний `speech:8000`. Из видео извлекаются и речь, и кадры.
5. **AI Agent** формирует ответ: модель, память чата и поиск через SearXNG.
6. **Reply to Business Chat** отправляет ответ в тот же чат от имени вашего аккаунта.

## Команды бота

Отправляйте их самому боту с аккаунта владельца.

| Команда | Что делает |
| --- | --- |
| `/setstyle <описание>` | Сохраняет описание вашего стиля общения |
| `/style` | Показывает сохранённый стиль |

## Конфигурация

Все переменные окружения лежат только в `.env`. `compose.yml` подключает этот файл через `env_file` и не содержит значений; шаблон — `.env.example`. После изменения `.env` пересоздайте контейнеры: `docker compose --profile speech up -d --force-recreate`. Обычный `restart` не перечитывает файл. Профиль `speech` при первом запуске скачает локальную модель Whisper (около 150 МБ).

| Переменная | Назначение | Пример |
| --- | --- | --- |
| `DB_TYPE` | Тип базы данных n8n | `postgresdb` |
| `DB_POSTGRESDB_HOST` | Хост PostgreSQL | `n8n-db` |
| `DB_POSTGRESDB_PORT` | Порт PostgreSQL | `5432` |
| `DB_POSTGRESDB_DATABASE` | База данных n8n | `n8n` |
| `DB_POSTGRESDB_USER` | Пользователь PostgreSQL | `postgres` |
| `DB_POSTGRESDB_PASSWORD` | Пароль PostgreSQL, секрет | — |
| `WEBHOOK_URL` | Публичный базовый адрес n8n | `https://example.serveousercontent.com/` |
| `PUBLIC_WEBHOOK_URL` | Полный адрес вебхука | `https://example.serveousercontent.com/webhook/textmail` |
| `N8N_PROXY_HOPS` | Число прокси перед n8n | `1` |
| `TG_BOT_TOKEN` | Токен бота от BotFather, секрет | — |
| `TG_WEBHOOK_SECRET` | Секретный заголовок вебхука, секрет | — |
| `OWNER_ID` | Telegram ID владельца | `123456789` |
| `N8N_BLOCK_ENV_ACCESS_IN_NODE` | Доступ к `$env` из узлов | `false` |
| `POSTGRES_DB` | База данных контейнера PostgreSQL | `n8n` |
| `POSTGRES_USER` | Пользователь контейнера PostgreSQL | `postgres` |
| `POSTGRES_PASSWORD` | Пароль контейнера PostgreSQL, секрет | — |
| `SEARXNG_CONFIG_DIR` | Каталог с настройками SearXNG на хосте | `/absolute/path/to/searxng` |

Ключ API подключаемой LLM задаётся в n8n credential, а не в JSON workflow. Для узла **LLM** выберите `Custom Model Endpoint` (или совместимый `OpenAI`) и укажите URL, модель и токен. В workflow уже включён `passthroughBinaryImages`.

## Запуск

1. Создайте сеть (`docker network create n8n-internal`), если её ещё нет. Подготовьте `.env` по `.env.example`, затем выполните `docker compose --profile speech up -d --build`.
2. Откройте http://localhost:5678 и настройте учётную запись владельца **до открытия туннеля**. В новом экземпляре импортируйте `TextMail.json`, если сценария ещё нет. Импорт JSON не переносит секреты.
3. Проверьте подключения **Postgres account** (хост `n8n-db`, значения из `.env`) и **TextMail Telegram Webhook** (Header Auth, имя `X-Telegram-Bot-Api-Secret-Token`, значение `TG_WEBHOOK_SECRET`). Настройте **LLM** как указано выше.
4. Опубликуйте сценарий и запустите туннель `ssh -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -R dedisse:80:localhost:5678 serveo.net`. Он открывает весь редактор, не только вебхук. Убедитесь, что адрес совпадает с `WEBHOOK_URL` и `PUBLIC_WEBHOOK_URL`.
5. Вручную запустите **Setup (run once)** для создания таблицы стиля и регистрации вебхука. Проверка готовности n8n: `curl http://localhost:5678/healthz`.

Пока туннель выключен, Telegram не может доставить сообщения боту. Они накапливаются в очереди и приходят после восстановления туннеля.

## Перезапуск Docker и восстановление Telegram

Для обычного перезапуска из каталога проекта используйте `docker compose --profile speech restart`. Если контейнеры удалены, но тома остались, достаточно `docker compose --profile speech up -d`. Не удаляйте тома `postgres_data` и `n8n_data`: они содержат базу n8n и ключи шифрования. `docker compose down -v` удаляет данные. Для резервного копирования сохраняйте оба тома и `.env` в защищённом месте.

Если после удаления томов вы уже импортировали `TextMail.json` и подключили PostgreSQL и LLM, но Telegram получает `404`, выполните в каталоге проекта:

```sh
./scripts/restore-telegram.sh
```

Скрипт находит единственный неопубликованный TextMail или TextMail_Buisness в локальной базе, восстанавливает POST `/webhook/textmail`, привязывает Header Auth и публикует сценарий. Если `TextMail Telegram Webhook` отсутствует, создаёт его из `TG_WEBHOOK_SECRET` работающего контейнера. Существующий секрет не перезаписывает. Уже опубликованный сценарий не меняет. Это не восстановление истории переписки или подключения LLM.

Запустите туннель и один раз **Setup (run once)**, если ещё не создали таблицу стиля и не зарегистрировали URL в Telegram. В режиме **Execute / Test URL** оставаться не нужно. Обновите открытую страницу редактора после запуска скрипта, чтобы не сохранить устаревшую версию.

## Смена токена того же бота

1. Перевыпустите токен в BotFather и замените только `TG_BOT_TOKEN` в `.env`. `TG_WEBHOOK_SECRET` — отдельный секрет, который должен совпадать с credential `TextMail Telegram Webhook` в n8n.
2. В каталоге проекта выполните `docker compose --profile speech up -d --no-deps --force-recreate n8n`.
3. Убедитесь, что SSH-туннель запущен и публичный адрес отвечает на `/healthz` кодом `200`.
4. Откройте **TextMail_Buisness** и запустите ручную ветку **Setup (run once)**. Последний узел **Set Webhook (business updates)** должен вернуть `ok: true`. Оставьте workflow опубликованным. При смене домена обновите `WEBHOOK_URL` и `PUBLIC_WEBHOOK_URL` в `.env` до пересоздания контейнера и повторной регистрации вебхука.

## Обработка медиа и ограничения

- Telegram `photo` берётся в максимальном доступном размере и ограничен 20 МБ.
- `voice`, `audio`, `video` и `video_note` скачиваются и передаются в локальный `speech`-сервис; декодируемый звук ограничен 180 секундами и 20 МБ.
- Для видео и кружков сервис выбирает кадры примерно на 10%, 50% и 90% длительности и собирает их слева направо в один JPEG. Модель не видит события между кадрами. Если не удалось извлечь изображение или речь, используется доступная часть. Для роликов вне лимитов берётся миниатюра Telegram, если она есть.
- Если файл не скачался, сервис недоступен или не удалось извлечь ни кадры, ни речь, агент получает подпись и просьбу уточнить содержание. Для ответа по-прежнему нужны работающие LLM и Telegram. Фото, выбранные кадры, миниатюры, подписи и расшифровки передаются провайдеру LLM; записи выполнений n8n могут содержать исходные файлы.

## Проверка

`docker compose exec -T speech python < tests/video.py` проверяет, что из немого MP4 получается JPEG с тремя сценами в правильном порядке.

`node tests/media.cjs` проверяет обработку сообщений и фильтрацию отправителей без сетевых запросов. В `docker compose logs speech` дождитесь `Speech server ready`; healthcheck сервиса после этого станет `healthy`. Порт сервиса доступен только в сети Docker. Без профиля `speech` текст и фото работают отдельно.

В чате с ботом отправьте `/style`. Для проверки автоответа отправьте текст с другого аккаунта в один из разрешённых бизнес-чатов владельца. В n8n → Executions последний узел должен быть **Reply to Business Chat**. Сообщения самого владельца и исходящие сообщения бота пропускаются. Пустая таблица стиля не препятствует ответу.

## Структура проекта

```text
.
├── compose.yml      # n8n, PostgreSQL, SearXNG; значения только из .env
├── .env             # все переменные окружения, не публиковать
├── .env.example     # шаблон переменных
├── TextMail.json    # схема workflow для импорта в n8n
├── speech/          # локальный Whisper HTTP-сервис
├── tests/           # проверки маршрутизации медиа
└── README.md
```

## Безопасность

- `.env` содержит токен бота, пароль базы данных и секрет вебхука. Не публикуйте файл, он добавлен в `.gitignore`.
- Вебхук принимает только запросы с заголовком `X-Telegram-Bot-Api-Secret-Token`.
- Ответы уходят от вашего имени. Проверьте стиль и список чатов, в которых боту разрешено отвечать.

---

<div align="center">
  <sub>AlterEGO · сценарий для n8n · Telegram Business</sub>
</div>

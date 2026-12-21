# Crypto Payment Service

Учебный проект: бэкенд-сервис платёжной системы, который принимает оплату в **BTC** через open-source криптокошелёк **Bitcoin Core** (тестовая сеть regtest).

**Стек:** Python 3.12 · FastAPI · SQLite · Bitcoin Core 27.1 · Docker Compose

## Что умеет

1. Принимает от другого сервиса запрос «взять оплату с клиента» (`POST /api/v1/payments`).
2. Проверяет, есть ли у клиента кошелёк, и получает данные клиента.
3. Отдельным запросом проверяет, хватает ли денег.
4. Списывает деньги на кошелёк сервиса и отвечает «Деньги сняты успешно» с `txid`.
5. Делает возврат (`POST /api/v1/payments/{id}/refund`).
6. Хранит историю статусов каждого платежа.
7. Веб-интерфейс «кабинет магазина» (`/`): оплата, шаги обработки, поиск, список платежей, возврат.

**Проверено:** 48 автотестов и 20 Selenium-тестов веб-интерфейса проходят. Демо-скрипт отработал все 8 сценариев на настоящем Bitcoin Core 27.1 (regtest): успешная оплата, нехватка денег, нет кошелька, дубль заказа, статус, возврат, повторный возврат и неверный ключ.

## Документы

| # | Документ |
|---|---|
| 1 | [Требования](docs/01_requirements.md) |
| 2 | [4 диаграммы: Context, Sequence, Class, State](docs/02_diagrams.md) |
| 3 | [Архитектура и SOLID](docs/03_architecture_solid.md) |
| 4 | [Запуск на сервере (DigitalOcean)](docs/04_deploy.md) |
| 5 | [Шпаргалка к защите](docs/05_defense_cheatsheet.md) |
| 6 | [Тест-стратегия](docs/06_test_strategy.md) |
| 7 | [Тест-кейсы и скриншоты интерфейса](docs/07_test_cases.md) |
| 8 | [Вопросы к защите финального проекта](docs/08_testing_defense_questions.md) |

## Быстрый старт

```bash
cp .env.example .env                                  # поменять пароль и ключи
docker compose up -d --build
docker compose exec api python -m scripts.seed_regtest  # клиенты alice, bob
./scripts/demo.sh                                       # демонстрация
```

Кабинет магазина: `http://<сервер>:8000/` (ключ из `MERCHANT_API_KEYS`, по умолчанию `demo-key`)
Swagger UI: `http://<сервер>:8000/docs`

Без Docker и Bitcoin Core (имитация кошелька):

```bash
pip install -r requirements-dev.txt
pytest
WALLET_BACKEND=fake uvicorn app.main:app --reload
```

## Как показать в VS Code

Проект уже настроен для VS Code (папка `.vscode`).

1. **Файл → Открыть папку** → папка проекта. Установите предложенное расширение **Python**.
2. `Ctrl+Shift+P` → **Python: Create Environment** → **Venv** → версия Python → отметить `requirements-ui.txt` → OK. VS Code сам создаст окружение и поставит зависимости.
3. **Тесты:** слева значок колбы (**Тестирование**) → видны `tests` (48 модульных) и `ui_tests` (20 Selenium) → **Run Tests** (▶▶). Selenium откроет Chrome и пройдёт сценарии.
4. **Сервис:** слева **Запуск и отладка** (`Ctrl+Shift+D`) → «Запустить сервис (кабинет магазина)» → **F5**. Браузер откроет `http://127.0.0.1:8000/`, ключ `demo-key`.
5. **Документы:** открыть `docs/06_test_strategy.md` или `docs/07_test_cases.md` → `Ctrl+Shift+V` (просмотр).

## Без установки: VS Code в браузере (GitHub Codespaces)

Если на компьютере нет Python и его нельзя поставить: на странице репозитория **Code → Codespaces → Create codespace**. Откроется VS Code в браузере, Python, Chromium и зависимости поставятся сами (2–4 минуты). Дальше всё как в VS Code: вкладка **Тестирование** → **Run Tests**; **F5** → «Запустить сервис». Selenium в Codespaces работает без окна браузера, результат видно по зелёным галочкам.

## Запуск на Windows в один клик (для защиты)

Нужны только Python 3.10+ (если его нет, скрипт попробует поставить сам) и Google Chrome. Docker и Bitcoin Core не нужны.

1. На GitHub: **Code → Download ZIP**, распаковать архив.
2. Открыть папку `scripts` и дважды кликнуть:
   - `1_start_project.bat` — запускает сервис и открывает кабинет магазина в браузере (ключ `demo-key`);
   - `2_run_selenium_tests.bat` — запускает Selenium-тесты с видимым окном Chrome.

Если Windows покажет «Система Windows защитила ваш компьютер», нажмите «Подробнее» → «Выполнить в любом случае».

## Selenium-тесты

Selenium открывает кабинет магазина (`/`) в Chrome и проходит шаги тест-кейсов из [docs/07_test_cases.md](docs/07_test_cases.md): вводит ключ, оплачивает, делает возврат и сверяет шаги обработки с ветками sequence-диаграммы. Сервис тесты запускают сами (имитация кошелька), интернет не нужен.

```bash
pip install -r requirements-ui.txt
pytest ui_tests -v                 # 20 тестов, браузер скрыт
HEADLESS=0 pytest ui_tests -v      # с окном браузера (PowerShell: $env:HEADLESS="0")
```

## Структура

```
app/
  domain/      Payment, статусы, машина состояний, доменные ошибки
  ports/       интерфейсы: WalletReader, WalletTransfer, PaymentRepository
  services/    PaymentService — бизнес-логика
  adapters/    Bitcoin Core (JSON-RPC), SQLite, имитации для тестов
  api/         FastAPI: роуты, схемы, API-ключи
  web/         веб-интерфейс «кабинет магазина» (index.html)
  main.py      сборка приложения (Dependency Injection)
docker/bitcoind/  Dockerfile Bitcoin Core
scripts/       seed_regtest.py (тестовые клиенты), demo.sh (демо)
tests/         автотесты (pytest)
ui_tests/      Selenium-тесты веб-интерфейса (Page Object PaymentPage)
docs/          требования, диаграммы, архитектура, деплой, шпаргалка
```

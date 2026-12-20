# Тест-кейсы: Crypto Payment Service

Тест-кейсы построены по sequence-диаграмме оплаты и state-диаграмме из [02_diagrams.md](02_diagrams.md). Каждый автоматизирован на Selenium: тест с тем же номером лежит в `ui_tests/test_payment_ui.py`.

**Общие предусловия:** сервис запущен (`WALLET_BACKEND=fake`), в браузере открыт Swagger UI `http://<сервер>:8000/docs`. Ключ магазина 1 — `demo-key`, магазина 2 — `another-key`. Клиенты: `alice` (1 BTC), `bob` (0.001 BTC), `carol` (нет кошелька).

**Как выполнить запрос в Swagger UI:** развернуть эндпоинт → «Try it out» → заполнить поля → «Execute» → посмотреть «Server response».

## Сводка

| ID | Название | Требование | Приоритет | Автотест |
|---|---|---|---|---|
| TC-01 | Swagger UI открывается, видны все эндпоинты | NFR-4 | Высокий | `test_tc01_swagger_ui_opens` |
| TC-02 | Проверка работоспособности `/health` | FR-16 | Высокий | `test_tc02_health` |
| TC-03 | Успешная оплата | FR-1, FR-3…FR-5, FR-7 | Высокий | `test_tc03_successful_payment` |
| TC-04 | У клиента нет кошелька | FR-2 | Высокий | `test_tc04_wallet_not_found` |
| TC-05 | Не хватает денег | FR-4 | Высокий | `test_tc05_insufficient_funds` |
| TC-06 | Повторный заказ (защита от двойного списания) | BR-4 | Высокий | `test_tc06_duplicate_order` |
| TC-07 | Статус платежа по id | FR-14 | Средний | `test_tc07_get_payment_status` |
| TC-08 | Список платежей магазина | FR-15 | Средний | `test_tc08_list_payments` |
| TC-09 | Возврат успешного платежа | FR-9, FR-11, FR-12 | Высокий | `test_tc09_refund` |
| TC-10 | Повторный возврат запрещён | FR-10 | Высокий | `test_tc10_refund_twice_is_rejected` |
| TC-11 | Возврат неуспешного платежа запрещён | FR-10, BR-6 | Средний | `test_tc11_refund_failed_payment_is_rejected` |
| TC-12 | Неверный API-ключ | NFR-1 | Высокий | `test_tc12_wrong_api_key` |
| TC-13 | Чужой магазин не видит платёж | BR-5 | Высокий | `test_tc13_other_merchant_cannot_see_payment` |
| TC-14 | Несуществующий платёж | FR-14 | Низкий | `test_tc14_unknown_payment_id` |
| TC-15 | Неверные входные данные (5 вариантов) | BR-1…BR-3 | Средний | `test_tc15_invalid_input` |

## Подробно

### TC-01. Swagger UI открывается
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | Открыть `/docs` | Страница загрузилась, заголовок «Crypto Payment Service» |
| 2 | Посмотреть список эндпоинтов | Есть `GET /health`, `POST /api/v1/payments`, `GET /api/v1/payments`, `GET /api/v1/payments/{payment_id}`, `POST /api/v1/payments/{payment_id}/refund` |

### TC-02. Проверка `/health`
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | `GET /health` → Try it out → Execute | Код `200`, тело `{"status": "ok"}` |

### TC-03. Успешная оплата
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | `POST /api/v1/payments` → Try it out | Появились поля `X-API-Key` и тело запроса |
| 2 | `X-API-Key` = `demo-key`; тело `{"order_id": "<новый>", "customer_id": "alice", "amount": "0.01", "currency": "BTC"}` | — |
| 3 | Execute | Код `201`; `status` = `COMPLETED`; `message` = «Деньги сняты успешно»; есть `txid`; `amount` = `"0.01"` |
| 4 | Посмотреть `history` | Статусы по порядку: `CREATED → WALLET_VERIFIED → FUNDS_CONFIRMED → COMPLETED` |

### TC-04. У клиента нет кошелька
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | `POST /api/v1/payments`, ключ `demo-key`, `customer_id` = `carol`, `amount` = `0.01` | Код `201`; `status` = `FAILED`; `failure_reason` = `WALLET_NOT_FOUND`; `txid` = `null` |
| 2 | Посмотреть `history` | `CREATED → FAILED` |

### TC-05. Не хватает денег
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | `POST /api/v1/payments`, ключ `demo-key`, `customer_id` = `bob`, `amount` = `0.5` | Код `201`; `status` = `FAILED`; `failure_reason` = `INSUFFICIENT_FUNDS`; `txid` = `null` |
| 2 | Посмотреть `history` | `CREATED → WALLET_VERIFIED → FAILED` (кошелёк проверен, баланс не прошёл) |

### TC-06. Повторный заказ
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | Создать оплату `alice`, `order_id` = `X` | Код `201`, запомнить `id` |
| 2 | Ещё раз отправить тот же запрос с `order_id` = `X` | Код `409`; `error` = `DUPLICATE_ORDER`; `existing_payment_id` = `id` из шага 1. Деньги второй раз не списаны |

### TC-07. Статус платежа по id
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | Создать успешную оплату `alice`, запомнить `id` | Код `201` |
| 2 | `GET /api/v1/payments/{payment_id}`, `payment_id` = `id`, ключ `demo-key` | Код `200`; тот же `id`; `status` = `COMPLETED`; полная `history` из 4 статусов |

### TC-08. Список платежей магазина
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | Создать оплату `alice`, запомнить `id` | Код `201` |
| 2 | `GET /api/v1/payments`, `limit` = `200`, ключ `demo-key` | Код `200`; ответ — массив; в нём есть платёж с `id` из шага 1 |

### TC-09. Возврат
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | Создать успешную оплату `alice`, запомнить `id` | `status` = `COMPLETED` |
| 2 | `POST /api/v1/payments/{payment_id}/refund`, `payment_id` = `id`, ключ `demo-key` | Код `200`; `status` = `REFUNDED`; `message` = «Деньги возвращены клиенту»; есть `refund_txid`; последний статус в `history` — `REFUNDED` |

### TC-10. Повторный возврат запрещён
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | Создать оплату и сделать возврат (как в TC-09) | `status` = `REFUNDED` |
| 2 | Ещё раз вызвать возврат для того же `id` | Код `409`; `error` = `INVALID_STATUS` |

### TC-11. Возврат неуспешного платежа запрещён
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | Создать оплату `carol` (нет кошелька), запомнить `id` | `status` = `FAILED` |
| 2 | Вызвать возврат для этого `id` | Код `409`; `error` = `INVALID_STATUS` |

### TC-12. Неверный API-ключ
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | `POST /api/v1/payments` с `X-API-Key` = `wrong-key`, корректное тело | Код `401`, платёж не создан |

### TC-13. Чужой магазин не видит платёж
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | Создать оплату с ключом `demo-key`, запомнить `id` | Код `201` |
| 2 | `GET /api/v1/payments/{payment_id}` с этим `id` и ключом `another-key` | Код `404`; `error` = `PAYMENT_NOT_FOUND` |

### TC-14. Несуществующий платёж
| Шаг | Действие | Ожидаемый результат |
|---|---|---|
| 1 | `GET /api/v1/payments/{payment_id}`, `payment_id` = `no-such-id`, ключ `demo-key` | Код `404` |

### TC-15. Неверные входные данные
Шаг: `POST /api/v1/payments`, ключ `demo-key`, в корректном запросе (`alice`, `0.01`, `BTC`) меняется одно поле. Ожидаемый результат для всех вариантов: код `422`, платёж не создан.

| Вариант | Поле | Значение | Правило |
|---|---|---|---|
| 15.1 | `amount` | `-1` | BR-1: сумма > 0 |
| 15.2 | `amount` | `0` | BR-1: сумма > 0 (граница) |
| 15.3 | `amount` | `0.123456789` | BR-1: не более 8 знаков (граница) |
| 15.4 | `currency` | `ETH` | BR-2: только BTC |
| 15.5 | `customer_id` | `_payment_service` | BR-3: нельзя начинать с `_` |

## Результат последнего прогона

`pytest ui_tests -v`: **19 из 19 прошли** (15 тест-кейсов, TC-15 — 5 вариантов), около 45 секунд в Chrome headless.

![Результат прогона](screenshots/05_pytest_ui_tests_19_passed.png)

## Скриншоты: что видит Selenium

Swagger UI, который открывает Selenium:

![Swagger UI](screenshots/01_swagger_ui.png)

TC-03, успешная оплата: `201`, `COMPLETED`, «Деньги сняты успешно», есть `txid`:

![TC-03](screenshots/02_tc03_success_payment.png)

TC-05, не хватает денег: `FAILED`, `INSUFFICIENT_FUNDS`, история `CREATED → WALLET_VERIFIED → FAILED`:

![TC-05](screenshots/03_tc05_insufficient_funds.png)

TC-06, повторный заказ: `409 DUPLICATE_ORDER` и id существующего платежа:

![TC-06](screenshots/04_tc06_duplicate_order.png)

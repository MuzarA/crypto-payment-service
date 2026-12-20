"""Selenium-тесты по тест-кейсам из docs/07_test_cases.md.

Каждый тест открывает Swagger UI (/docs) в Chrome и проходит шаги тест-кейса:
заполняет запрос, нажимает Execute и проверяет ответ на странице.

Запуск:  pytest ui_tests -v           (HEADLESS=0 — чтобы видеть браузер)
"""

from __future__ import annotations

import os
import uuid

import pytest

from ui_tests.swagger_page import OPERATIONS

RICH = os.getenv("RICH_CUSTOMER", "alice")       # кошелёк с деньгами
POOR = os.getenv("POOR_CUSTOMER", "bob")         # кошелёк почти без денег (0.001 BTC)
NO_WALLET = os.getenv("NO_WALLET_CUSTOMER", "carol")  # кошелька нет

HAPPY_PATH = ["CREATED", "WALLET_VERIFIED", "FUNDS_CONFIRMED", "COMPLETED"]


def new_order() -> str:
    return f"ui-{uuid.uuid4().hex[:10]}"


def pay(swagger, key, customer, amount="0.01", order=None, currency="BTC"):
    return swagger.call("create_payment", params={"X-API-Key": key}, body={
        "order_id": order or new_order(), "customer_id": customer,
        "amount": amount, "currency": currency})


def statuses(body) -> list[str]:
    return [h["status"] for h in body["history"]]


# ---------- TC-01, TC-02: сервис доступен ----------

def test_tc01_swagger_ui_opens(swagger):
    swagger.open()
    assert "Crypto Payment Service" in swagger.title()
    ids = swagger.endpoint_ids()
    for op in OPERATIONS.values():
        assert f"operations-default-{op}" in ids


def test_tc02_health(swagger):
    r = swagger.call("health")
    assert r.status == 200
    assert r.body == {"status": "ok"}


# ---------- TC-03 … TC-05: ветки sequence-диаграммы оплаты ----------

def test_tc03_successful_payment(swagger, api_key):
    r = pay(swagger, api_key, RICH, "0.01")
    assert r.status == 201
    assert r.body["status"] == "COMPLETED"
    assert r.body["message"] == "Деньги сняты успешно"
    assert r.body["txid"]
    assert r.body["amount"] == "0.01"
    assert statuses(r.body) == HAPPY_PATH


def test_tc04_wallet_not_found(swagger, api_key):
    r = pay(swagger, api_key, NO_WALLET)
    assert r.status == 201
    assert r.body["status"] == "FAILED"
    assert r.body["failure_reason"] == "WALLET_NOT_FOUND"
    assert r.body["txid"] is None
    assert statuses(r.body) == ["CREATED", "FAILED"]


def test_tc05_insufficient_funds(swagger, api_key):
    r = pay(swagger, api_key, POOR, "0.5")
    assert r.status == 201
    assert r.body["status"] == "FAILED"
    assert r.body["failure_reason"] == "INSUFFICIENT_FUNDS"
    assert r.body["txid"] is None
    assert statuses(r.body) == ["CREATED", "WALLET_VERIFIED", "FAILED"]


# ---------- TC-06: защита от двойного списания ----------

def test_tc06_duplicate_order(swagger, api_key):
    order = new_order()
    first = pay(swagger, api_key, RICH, order=order)
    assert first.status == 201
    second = pay(swagger, api_key, RICH, order=order)
    assert second.status == 409
    assert second.body["error"] == "DUPLICATE_ORDER"
    assert second.body["existing_payment_id"] == first.body["id"]


# ---------- TC-07, TC-08: просмотр ----------

def test_tc07_get_payment_status(swagger, api_key):
    pid = pay(swagger, api_key, RICH).body["id"]
    r = swagger.call("get_payment", params={"payment_id": pid, "X-API-Key": api_key})
    assert r.status == 200
    assert r.body["id"] == pid
    assert r.body["status"] == "COMPLETED"
    assert statuses(r.body) == HAPPY_PATH


def test_tc08_list_payments(swagger, api_key):
    pid = pay(swagger, api_key, RICH).body["id"]
    r = swagger.call("list_payments", params={"limit": 200, "X-API-Key": api_key})
    assert r.status == 200
    assert isinstance(r.body, list)
    assert pid in [p["id"] for p in r.body]


# ---------- TC-09 … TC-11: возврат ----------

def test_tc09_refund(swagger, api_key):
    pid = pay(swagger, api_key, RICH).body["id"]
    r = swagger.call("refund_payment", params={"payment_id": pid, "X-API-Key": api_key})
    assert r.status == 200
    assert r.body["status"] == "REFUNDED"
    assert r.body["message"] == "Деньги возвращены клиенту"
    assert r.body["refund_txid"]
    assert statuses(r.body)[-1] == "REFUNDED"


def test_tc10_refund_twice_is_rejected(swagger, api_key):
    pid = pay(swagger, api_key, RICH).body["id"]
    swagger.call("refund_payment", params={"payment_id": pid, "X-API-Key": api_key})
    r = swagger.call("refund_payment", params={"payment_id": pid, "X-API-Key": api_key})
    assert r.status == 409
    assert r.body["error"] == "INVALID_STATUS"


def test_tc11_refund_failed_payment_is_rejected(swagger, api_key):
    pid = pay(swagger, api_key, NO_WALLET).body["id"]
    r = swagger.call("refund_payment", params={"payment_id": pid, "X-API-Key": api_key})
    assert r.status == 409
    assert r.body["error"] == "INVALID_STATUS"


# ---------- TC-12 … TC-14: безопасность ----------

def test_tc12_wrong_api_key(swagger):
    r = pay(swagger, "wrong-key", RICH)
    assert r.status == 401


def test_tc13_other_merchant_cannot_see_payment(swagger, api_key, other_api_key):
    pid = pay(swagger, api_key, RICH).body["id"]
    r = swagger.call("get_payment", params={"payment_id": pid, "X-API-Key": other_api_key})
    assert r.status == 404
    assert r.body["error"] == "PAYMENT_NOT_FOUND"


def test_tc14_unknown_payment_id(swagger, api_key):
    r = swagger.call("get_payment", params={"payment_id": "no-such-id", "X-API-Key": api_key})
    assert r.status == 404


# ---------- TC-15: проверка входных данных ----------

@pytest.mark.parametrize("field, value", [
    ("amount", "-1"),                     # сумма меньше 0
    ("amount", "0"),                      # сумма равна 0
    ("amount", "0.123456789"),            # больше 8 знаков после запятой
    ("currency", "ETH"),                  # неподдерживаемая валюта
    ("customer_id", "_payment_service"),  # служебный кошелёк
])
def test_tc15_invalid_input(swagger, api_key, field, value):
    data = {"customer": RICH, "amount": "0.01", "currency": "BTC"}
    data["customer" if field == "customer_id" else field] = value
    r = pay(swagger, api_key, data["customer"], data["amount"], currency=data["currency"])
    assert r.status == 422

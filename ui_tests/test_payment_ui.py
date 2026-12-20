"""Selenium-тесты веб-интерфейса по тест-кейсам из docs/07_test_cases.md.

Каждый тест открывает кабинет магазина (/) в Chrome и проходит шаги тест-кейса:
вводит API-ключ, заполняет форму оплаты, нажимает кнопки и проверяет, что
показано на экране. Главные тесты (TC-02 … TC-05) проверяют ветки sequence-диаграммы
оплаты по шагам обработки, которые показывает страница.

Запуск:  pytest ui_tests -v           (HEADLESS=0 — чтобы видеть браузер)
"""

from __future__ import annotations

import os
import uuid

import pytest

RICH = os.getenv("RICH_CUSTOMER", "alice")            # кошелёк с деньгами
POOR = os.getenv("POOR_CUSTOMER", "bob")              # кошелёк почти без денег (0.001 BTC)
NO_WALLET = os.getenv("NO_WALLET_CUSTOMER", "carol")  # кошелька нет

# Ветки sequence-диаграммы оплаты (docs/diagrams/2_sequence.mmd)
FLOW_SUCCESS = ["CREATED", "WALLET_VERIFIED", "FUNDS_CONFIRMED", "COMPLETED"]
FLOW_NO_WALLET = ["CREATED", "FAILED"]
FLOW_NO_FUNDS = ["CREATED", "WALLET_VERIFIED", "FAILED"]


def new_order() -> str:
    return f"ui-{uuid.uuid4().hex[:10]}"


@pytest.fixture
def logged_in(page, api_key):
    """Открытая страница с введённым ключом магазина."""
    return page.open().set_api_key(api_key)


# ---------- TC-01: страница открывается ----------

def test_tc01_page_opens(page):
    page.open()
    assert "Crypto Payment Service" in page.title()
    assert "кабинет магазина" in page.heading()
    assert not page.result_visible()
    assert page.order_id_value().startswith("order-")  # номер заказа подставлен автоматически


# ---------- TC-02 … TC-05: sequence flow оплаты ----------

def test_tc02_successful_payment(logged_in):
    card = logged_in.pay(RICH, "0.01").card()
    assert card.status == "COMPLETED"
    assert card.message == "Деньги сняты успешно"
    assert card.txid not in ("", "—")
    assert card.customer == RICH
    assert card.amount == "0.01 BTC"
    assert card.reason == "—"
    assert card.steps == FLOW_SUCCESS
    assert card.refund_button_visible


def test_tc03_wallet_not_found(logged_in):
    card = logged_in.pay(NO_WALLET, "0.01").card()
    assert card.status == "FAILED"
    assert card.message == "Оплата не прошла"
    assert card.reason.startswith("WALLET_NOT_FOUND")
    assert card.txid == "—"
    assert card.steps == FLOW_NO_WALLET
    assert not card.refund_button_visible


def test_tc04_insufficient_funds(logged_in):
    card = logged_in.pay(POOR, "0.5").card()
    assert card.status == "FAILED"
    assert card.reason.startswith("INSUFFICIENT_FUNDS")
    assert card.txid == "—"
    assert card.steps == FLOW_NO_FUNDS
    assert not card.refund_button_visible


def test_tc05_duplicate_order(logged_in):
    order = new_order()
    first = logged_in.pay(RICH, "0.01", order_id=order).card()
    logged_in.pay(RICH, "0.01", order_id=order)
    err = logged_in.error()
    assert err is not None and err.code == "DUPLICATE_ORDER"
    assert first.payment_id in err.text           # показан id уже существующего платежа
    assert logged_in.card().payment_id == first.payment_id  # второй платёж не создан


# ---------- TC-06, TC-07: просмотр ----------

def test_tc06_find_payment_by_id(logged_in, api_key):
    pid = logged_in.pay(RICH, "0.01").card().payment_id
    logged_in.open().set_api_key(api_key)  # «чистая» страница
    card = logged_in.find_payment(pid).card()
    assert card.payment_id == pid
    assert card.status == "COMPLETED"
    assert card.steps == FLOW_SUCCESS


def test_tc07_payments_list(logged_in):
    ok = logged_in.pay(RICH, "0.01").card().payment_id
    failed = logged_in.pay(NO_WALLET, "0.01").card().payment_id
    rows = logged_in.refresh_list().list_rows()
    assert rows[ok] == "COMPLETED"
    assert rows[failed] == "FAILED"
    card = logged_in.open_from_list(ok).card()       # клик по строке открывает платёж
    assert card.payment_id == ok


# ---------- TC-08 … TC-10: возврат ----------

def test_tc08_refund(logged_in):
    logged_in.pay(RICH, "0.01")
    card = logged_in.refund().card()
    assert card.status == "REFUNDED"
    assert card.message == "Деньги возвращены клиенту"
    assert card.refund_txid not in ("", "—")
    assert card.steps == FLOW_SUCCESS + ["REFUNDED"]


def test_tc09_second_refund_impossible(logged_in):
    pid = logged_in.pay(RICH, "0.01").card().payment_id
    assert not logged_in.refund().card().refund_button_visible
    card = logged_in.find_payment(pid).card()        # и после повторного открытия
    assert card.status == "REFUNDED"
    assert not card.refund_button_visible


def test_tc10_failed_payment_has_no_refund(logged_in):
    card = logged_in.pay(POOR, "0.5").card()
    assert card.status == "FAILED"
    assert not card.refund_button_visible


# ---------- TC-11 … TC-14: доступ ----------

def test_tc11_no_api_key(page):
    page.open().pay(RICH, "0.01")
    err = page.error()
    assert err is not None and err.code == "NO_API_KEY"
    assert not page.result_visible()


def test_tc12_wrong_api_key(page):
    page.open().set_api_key("wrong-key").pay(RICH, "0.01")
    err = page.error()
    assert err is not None and err.code == "UNAUTHORIZED"
    assert err.title == "Неверный API-ключ"
    assert not page.result_visible()


def test_tc13_other_merchant_cannot_see_payment(logged_in, page, other_api_key):
    pid = logged_in.pay(RICH, "0.01").card().payment_id
    page.open().set_api_key(other_api_key).find_payment(pid)
    err = page.error()
    assert err is not None and err.title == "Платёж не найден"
    assert not page.result_visible()
    assert pid not in page.refresh_list().list_rows()


def test_tc14_unknown_payment_id(logged_in):
    logged_in.find_payment("no-such-id")
    err = logged_in.error()
    assert err is not None and err.title == "Платёж не найден"


# ---------- TC-15: проверка входных данных ----------

@pytest.mark.parametrize("customer, amount, currency", [
    (RICH, "-1", "BTC"),                    # сумма меньше 0
    (RICH, "0", "BTC"),                     # сумма равна 0
    (RICH, "0.123456789", "BTC"),           # больше 8 знаков после запятой
    (RICH, "abc", "BTC"),                   # не число
    (RICH, "0.01", "ETH"),                  # неподдерживаемая валюта
    ("_payment_service", "0.01", "BTC"),    # служебный кошелёк
], ids=["amount-negative", "amount-zero", "amount-9-decimals", "amount-text",
        "currency-ETH", "customer-underscore"])
def test_tc15_invalid_input(logged_in, customer, amount, currency):
    logged_in.pay(customer, amount, currency=currency)
    err = logged_in.error()
    assert err is not None and err.code == "VALIDATION_ERROR"
    assert err.title == "Ошибка в данных"
    assert not logged_in.result_visible()

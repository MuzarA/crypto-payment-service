"""Page Object для веб-интерфейса «кабинет магазина» (страница /).

Тесты не знают, где на странице какие поля и кнопки: они вызывают методы этого
класса («ввести ключ», «оплатить», «вернуть деньги») и проверяют то, что видно на экране.
"""

from __future__ import annotations

from dataclasses import dataclass

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait


@dataclass
class PaymentCard:
    """То, что показано в карточке результата."""
    payment_id: str
    status: str
    message: str
    order_id: str
    customer: str
    amount: str
    txid: str
    refund_txid: str
    reason: str
    steps: list[str]            # шаги обработки по порядку (история статусов)
    refund_button_visible: bool


@dataclass
class ErrorBox:
    code: str
    title: str
    text: str


class PaymentPage:
    def __init__(self, driver: WebDriver, base_url: str, timeout: float = 10):
        self.driver = driver
        self.base_url = base_url.rstrip("/")
        self.wait = WebDriverWait(driver, timeout)

    # ---------- навигация ----------

    def open(self) -> "PaymentPage":
        self.driver.get(f"{self.base_url}/")
        self.wait.until(EC.element_to_be_clickable((By.ID, "pay-btn")))
        return self

    def title(self) -> str:
        return self.driver.title

    def heading(self) -> str:
        return self._el("header h1", By.CSS_SELECTOR).text

    # ---------- действия пользователя ----------

    def set_api_key(self, key: str) -> "PaymentPage":
        self._type("api-key", key)
        return self

    def pay(self, customer: str, amount: str, order_id: str | None = None,
            currency: str = "BTC") -> "PaymentPage":
        """Заполнить форму оплаты и нажать «Списать оплату»."""
        if order_id is not None:
            self._type("order-id", order_id)
        self._type("customer-id", customer)
        self._type("amount", amount)
        Select(self._el("currency")).select_by_visible_text(currency)
        self._click_and_wait("pay-btn")
        return self

    def order_id_value(self) -> str:
        return self._el("order-id").get_attribute("value") or ""

    def find_payment(self, payment_id: str) -> "PaymentPage":
        self._type("search-id", payment_id)
        self._click_and_wait("search-btn")
        return self

    def refund(self) -> "PaymentPage":
        self._click_and_wait("refund-btn")
        return self

    def refresh_list(self) -> "PaymentPage":
        self._click_and_wait("refresh-btn")
        return self

    def open_from_list(self, payment_id: str) -> "PaymentPage":
        row = self._el(f'#payments tbody tr[data-id="{payment_id}"]', By.CSS_SELECTOR)
        row.click()
        self._wait_idle()
        return self

    # ---------- что видно на экране ----------

    def card(self) -> PaymentCard:
        self.wait.until(EC.visibility_of_element_located((By.ID, "result")))
        steps = [li.get_attribute("data-status")
                 for li in self.driver.find_elements(By.CSS_SELECTOR, "#timeline li")]
        return PaymentCard(
            payment_id=self._text("result-id"), status=self._text("result-status"),
            message=self._text("result-message"), order_id=self._text("result-order"),
            customer=self._text("result-customer"), amount=self._text("result-amount"),
            txid=self._text("result-txid"), refund_txid=self._text("result-refund-txid"),
            reason=self._text("result-reason"), steps=steps,
            refund_button_visible=self._el("refund-btn").is_displayed(),
        )

    def result_visible(self) -> bool:
        return self._el("result").is_displayed()

    def error(self) -> ErrorBox | None:
        box = self._el("error")
        if not box.is_displayed():
            return None
        return ErrorBox(box.get_attribute("data-code") or "", self._text("error-title"), self._text("error-text"))

    def list_rows(self) -> dict[str, str]:
        """{id платежа: статус} из таблицы «Мои платежи»."""
        rows = self.driver.find_elements(By.CSS_SELECTOR, "#payments tbody tr")
        return {r.get_attribute("data-id"): r.find_element(By.CSS_SELECTOR, "td.status").text for r in rows}

    # ---------- внутреннее ----------

    def _el(self, locator: str, by: str = By.ID) -> WebElement:
        return self.wait.until(EC.presence_of_element_located((by, locator)))

    def _text(self, element_id: str) -> str:
        return self._el(element_id).text.strip()

    def _type(self, element_id: str, value: str) -> None:
        field = self._el(element_id)
        field.clear()
        field.send_keys(value)

    def _click_and_wait(self, element_id: str) -> None:
        self.wait.until(EC.element_to_be_clickable((By.ID, element_id))).click()
        self._wait_idle()

    def _wait_idle(self) -> None:
        """Дождаться, пока страница получит ответ сервера (body[data-busy] снова «0»)."""
        self.wait.until(lambda d: d.find_element(By.TAG_NAME, "body").get_attribute("data-busy") == "0")

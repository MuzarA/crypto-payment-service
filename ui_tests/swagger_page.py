"""Page Object для Swagger UI (/docs).

У сервиса нет своего интерфейса, поэтому Selenium работает со Swagger UI:
открывает /docs, разворачивает нужный эндпоинт, нажимает «Try it out»,
заполняет параметры и JSON, нажимает «Execute» и читает ответ сервера
со страницы (код и тело ответа).
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from typing import Any

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

# operationId, которые FastAPI генерирует для эндпоинтов в app/api/routes.py
OPERATIONS = {
    "health": "health_health_get",
    "create_payment": "create_payment_api_v1_payments_post",
    "list_payments": "list_payments_api_v1_payments_get",
    "get_payment": "get_payment_api_v1_payments__payment_id__get",
    "refund_payment": "refund_payment_api_v1_payments__payment_id__refund_post",
}

SELECT_ALL = Keys.COMMAND if sys.platform == "darwin" else Keys.CONTROL


@dataclass
class ApiResponse:
    status: int          # HTTP-код, который показал Swagger UI
    body: Any            # тело ответа (JSON)


class SwaggerPage:
    def __init__(self, driver: WebDriver, base_url: str, timeout: float = 15):
        self.driver = driver
        self.base_url = base_url.rstrip("/")
        self.wait = WebDriverWait(driver, timeout)

    # ---------- шаги ----------

    def open(self) -> None:
        """Открыть Swagger UI и дождаться, пока загрузится список эндпоинтов."""
        self.driver.get(f"{self.base_url}/docs")
        self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".opblock")))

    def title(self) -> str:
        return self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".info .title"))).text

    def endpoint_ids(self) -> list[str]:
        return [el.get_attribute("id") for el in self.driver.find_elements(By.CSS_SELECTOR, ".opblock")]

    def call(self, operation: str, params: dict[str, Any] | None = None,
             body: dict[str, Any] | None = None) -> ApiResponse:
        """Выполнить запрос через интерфейс Swagger UI так, как это сделал бы человек."""
        self.open()
        block = self._expand(operation)
        self._click(self.wait.until(lambda _: block.find_element(By.CSS_SELECTOR, ".try-out__btn")))

        for name, value in (params or {}).items():
            field = self.wait.until(
                lambda _: block.find_element(By.CSS_SELECTOR, f'tr[data-param-name="{name}"] input'))
            field.clear()
            field.send_keys(str(value))

        if body is not None:
            textarea = block.find_element(By.CSS_SELECTOR, "textarea.body-param__text")
            textarea.send_keys(SELECT_ALL, "a")
            textarea.send_keys(Keys.DELETE)
            textarea.send_keys(json.dumps(body, ensure_ascii=False))

        self._click(block.find_element(By.CSS_SELECTOR, "button.execute"))
        return self._read_response(block)

    # ---------- внутреннее ----------

    def _expand(self, operation: str) -> WebElement:
        block_id = f"operations-default-{OPERATIONS[operation]}"
        block = self.wait.until(EC.presence_of_element_located((By.ID, block_id)))
        if "is-open" not in (block.get_attribute("class") or ""):
            self._click(block.find_element(By.CSS_SELECTOR, ".opblock-summary"))
        return block

    def _read_response(self, block: WebElement) -> ApiResponse:
        status_cell = self.wait.until(lambda _: block.find_element(
            By.CSS_SELECTOR, ".live-responses-table .response .response-col_status"))
        status = int(status_cell.text.strip().split()[0])
        body_el = block.find_element(
            By.CSS_SELECTOR, ".live-responses-table .response .response-col_description .highlight-code pre")
        text = body_el.get_attribute("textContent") or ""
        try:
            body = json.loads(text)
        except json.JSONDecodeError:
            body = text
        return ApiResponse(status, body)

    def _click(self, element: WebElement) -> None:
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
        try:
            element.click()
        except Exception:  # элемент перекрыт: кликаем через JavaScript
            self.driver.execute_script("arguments[0].click();", element)

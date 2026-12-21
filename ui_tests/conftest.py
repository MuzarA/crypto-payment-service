"""Общие настройки Selenium-тестов веб-интерфейса (страница /).

По умолчанию тесты сами запускают сервис (uvicorn, WALLET_BACKEND=fake, отдельная
временная база) и браузер Chrome. Чтобы проверить уже запущенный сервис
(например, в Docker с настоящим Bitcoin Core), задайте BASE_URL:

    BASE_URL=http://<сервер>:8000 pytest ui_tests -v

Переменные окружения:
    BASE_URL       адрес уже запущенного сервиса (тогда свой сервер не запускается)
    API_KEY        ключ магазина 1 (по умолчанию demo-key)
    OTHER_API_KEY  ключ магазина 2 (по умолчанию another-key)
    HEADLESS=0     показать окно браузера (удобно на защите)
    CHROMEDRIVER   путь к chromedriver, если Selenium не находит его сам
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service

from ui_tests.payment_page import PaymentPage

ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS = Path(__file__).resolve().parent / "screenshots"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_until_up(url: str, proc: subprocess.Popen, log: Path, timeout: float = 30) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Сервис не запустился:\n{log.read_text(encoding='utf-8', errors='replace')}")
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=1) as r:
                if r.status == 200:
                    return
        except OSError:
            time.sleep(0.3)
    raise RuntimeError("Сервис не ответил на /health за 30 секунд")


@pytest.fixture(scope="session")
def base_url():
    external = os.getenv("BASE_URL")
    if external:
        yield external.rstrip("/")
        return

    tmp = Path(tempfile.mkdtemp(prefix="ui_tests_"))
    port = _free_port()
    env = {
        **os.environ,
        "WALLET_BACKEND": "fake",  # имитация кошелька: alice = 1 BTC, bob = 0.001 BTC
        "DB_PATH": str(tmp / "payments.db"),
        "MERCHANT_API_KEYS": "demo-shop:demo-key,another-shop:another-key",
    }
    log = tmp / "server.log"
    with open(log, "w", encoding="utf-8") as log_file:
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app",
             "--host", "127.0.0.1", "--port", str(port)],
            cwd=ROOT, env=env, stdout=log_file, stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}"
    try:
        _wait_until_up(url, proc, log)
        yield url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.fixture(scope="session")
def driver():
    options = webdriver.ChromeOptions()
    headless = os.getenv("HEADLESS", "1") != "0"
    if sys.platform.startswith("linux") and not (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")):
        headless = True  # нет экрана (Codespaces, сервер): окно браузера показать негде
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1400,1000")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    chromedriver = os.getenv("CHROMEDRIVER")
    service = Service(executable_path=chromedriver) if chromedriver else Service()
    drv = webdriver.Chrome(options=options, service=service)
    yield drv
    drv.quit()


@pytest.fixture
def page(driver, base_url) -> PaymentPage:
    return PaymentPage(driver, base_url)


@pytest.fixture(scope="session")
def api_key() -> str:
    return os.getenv("API_KEY", "demo-key")


@pytest.fixture(scope="session")
def other_api_key() -> str:
    return os.getenv("OTHER_API_KEY", "another-key")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Если тест упал, сохранить скриншот браузера в ui_tests/screenshots/."""
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed and "driver" in item.fixturenames:
        SCREENSHOTS.mkdir(exist_ok=True)
        item.funcargs["driver"].save_screenshot(str(SCREENSHOTS / f"{item.name}.png"))

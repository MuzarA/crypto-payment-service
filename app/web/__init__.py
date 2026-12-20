"""Веб-интерфейс «кабинет магазина»: одна HTML-страница, которая вызывает REST API сервиса.

Бизнес-логики здесь нет: страница отправляет те же запросы, что и любой другой
сервис-клиент (POST /api/v1/payments, GET /api/v1/payments/{id}, refund), с ключом X-API-Key.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

INDEX_HTML = Path(__file__).with_name("index.html")

web_router = APIRouter()


@web_router.get("/", response_class=HTMLResponse, include_in_schema=False)
def index() -> HTMLResponse:
    return HTMLResponse(INDEX_HTML.read_text(encoding="utf-8"))

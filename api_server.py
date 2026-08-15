# -*- coding: utf-8 -*-
"""
api_server.py — HTTP API для генерации скриншотов (чек Media Expert + Заметка iOS).

Запуск:
    pip install fastapi uvicorn
    python api_server.py

Или через uvicorn напрямую:
    uvicorn api_server:app --host 0.0.0.0 --port 8000 --reload
"""

import os
import sys
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import logging
import secrets
from datetime import datetime
from io import BytesIO

from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.responses import Response, JSONResponse
from pydantic import BaseModel, Field

# ─── Импортируем генераторы из unified_bot.py ──────────────────────────────
from unified_bot import generate_receipt, generate_note_html, generate_check1, generate_check2, generate_check3

# ─── КОНФИГУРАЦИЯ ──────────────────────────────────────────────────────────
# Список разрешённых API-ключей. Добавляй новые ключи сюда или перенеси в .env
API_KEYS: set[str] = {
    "lotus_team_H9xL2pQ5mN8vK4cR7tB3jW6f",   # Ключ для кодера команды
}

HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", 8000))

# ─── ЛОГИРОВАНИЕ ───────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("api_server")

# ─── FASTAPI APP ────────────────────────────────────────────────────────────
app = FastAPI(
    title="Lotus Screenshot Generator API",
    description="API для генерации скриншотов чека Media Expert и Заметки iOS",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ─── ЗАВИСИМОСТЬ: ПРОВЕРКА API-КЛЮЧА ───────────────────────────────────────
def verify_api_key(x_api_key: str = Header(..., description="Ваш API-ключ")):
    """Проверяет заголовок X-Api-Key. Выбрасывает 401 если ключ неверный."""
    if x_api_key not in API_KEYS:
        logger.warning(f"Отклонён запрос с неверным API-ключом: {x_api_key[:8]}...")
        raise HTTPException(status_code=401, detail="Неверный API-ключ")
    return x_api_key


# ─── СХЕМЫ ЗАПРОСОВ ─────────────────────────────────────────────────────────

class ReceiptRequest(BaseModel):
    product: str = Field(
        ...,
        min_length=1,
        max_length=60,
        example="Samsung Galaxy S24",
        description="Название товара (до 60 символов)",
    )
    price: str = Field(
        ...,
        min_length=1,
        max_length=20,
        example="2499",
        description="Цена товара. Можно передавать как '2499', '2499.99' или '2 499,99'",
    )

class NoteRequest(BaseModel):
    name: str = Field(
        ...,
        min_length=1,
        max_length=60,
        example="Jan Kowalski",
        description="Имя и фамилия получателя (или любой текст)",
    )
    account: str = Field(
        ...,
        min_length=1,
        max_length=80,
        example="PL61 1090 1014 0000 0712 1981 2874",
        description="Номер счёта IBAN или любой номер",
    )

class CheckRequest(BaseModel):
    product: str = Field(
        ...,
        min_length=1,
        max_length=60,
        example="Apple AirPods Pro",
        description="Название товара",
    )
    price: str = Field(
        ...,
        min_length=1,
        max_length=20,
        example="499.00",
        description="Итоговая цена товара",
    )
    address: str = Field(
        ...,
        min_length=1,
        max_length=200,
        example="Media Markt\n11105 Berlin\nMmarkt 40",
        description="Адрес магазина (переносы строк поддерживаются)",
    )
    order_date: str = Field(
        ...,
        min_length=1,
        max_length=20,
        example="23.09.2023",
        description="Дата заказа",
    )
    delivery_date: str = Field(
        ...,
        min_length=1,
        max_length=20,
        example="25.09.2023",
        description="Дата доставки/фактуры",
    )


# ─── РОУТЫ ──────────────────────────────────────────────────────────────────

@app.get("/", tags=["Info"])
async def root():
    """Проверка работоспособности сервера (health-check)."""
    return {
        "status": "ok",
        "service": "Lotus Screenshot Generator API",
        "version": "1.0.0",
        "endpoints": {
            "receipt":  "POST /generate/receipt",
            "note":     "POST /generate/note",
            "check1":   "POST /generate/check1",
            "check2":   "POST /generate/check2",
            "check3":   "POST /generate/check3",
            "health":   "GET  /health",
            "docs":     "GET  /docs",
        },
    }


@app.get("/health", tags=["Info"])
async def health():
    """Быстрый health-check без авторизации."""
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat() + "Z"}


@app.post(
    "/generate/receipt",
    tags=["Generate"],
    response_class=Response,
    summary="Генерация чека Media Expert",
    responses={
        200: {
            "content": {"image/jpeg": {}},
            "description": "JPEG-скриншот чека",
        },
        401: {"description": "Неверный или отсутствующий API-ключ"},
        422: {"description": "Ошибка валидации параметров"},
        500: {"description": "Ошибка генерации"},
    },
)
async def api_generate_receipt(
    body: ReceiptRequest,
    api_key: str = Depends(verify_api_key),
):
    """
    Генерирует JPEG-скриншот чека Media Expert с указанным товаром и ценой.

    Возвращает изображение напрямую в теле ответа (Content-Type: image/jpeg).
    """
    logger.info(f"[RECEIPT] product={body.product!r}  price={body.price!r}")
    try:
        img_bytes = await generate_receipt(body.product, body.price)
        return Response(content=img_bytes, media_type="image/jpeg")
    except FileNotFoundError as e:
        logger.error(f"[RECEIPT] Файл шаблона не найден: {e}")
        raise HTTPException(status_code=500, detail=f"Шаблон не найден: {e}")
    except Exception as e:
        logger.exception(f"[RECEIPT] Ошибка генерации: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка генерации: {e}")


@app.post(
    "/generate/note",
    tags=["Generate"],
    response_class=Response,
    summary="Генерация Заметки iOS",
    responses={
        200: {
            "content": {"image/png": {}},
            "description": "PNG-скриншот Заметки iOS",
        },
        401: {"description": "Неверный или отсутствующий API-ключ"},
        422: {"description": "Ошибка валидации параметров"},
        500: {"description": "Ошибка генерации"},
    },
)
async def api_generate_note(
    body: NoteRequest,
    api_key: str = Depends(verify_api_key),
):
    """
    Генерирует PNG-скриншот Заметки iOS с именем и номером счёта.

    Возвращает изображение напрямую в теле ответа (Content-Type: image/png).
    """
    logger.info(f"[NOTE] name={body.name!r}  account={body.account!r}")
    try:
        img_bytes = await generate_note_html(body.name, body.account)
        return Response(content=img_bytes, media_type="image/png")
    except Exception as e:
        import traceback
        with open("error.log", "w") as f:
            f.write(traceback.format_exc())
        logger.exception(f"[NOTE] Ошибка генерации: {repr(e)}")
        raise HTTPException(status_code=500, detail=f"Ошибка генерации: {repr(e)}")


@app.post(
    "/generate/check1",
    tags=["Generate"],
    response_class=Response,
    summary="Генерация Чека 1 (A4 MediaMarkt)",
    responses={
        200: {"content": {"image/jpeg": {}}, "description": "JPEG-скриншот чека"},
        401: {"description": "Неверный или отсутствующий API-ключ"},
        422: {"description": "Ошибка валидации параметров"},
        500: {"description": "Ошибка генерации"},
    },
)
async def api_generate_check1(
    body: CheckRequest,
    api_key: str = Depends(verify_api_key),
):
    logger.info(f"[CHECK1] product={body.product!r} price={body.price!r} address={body.address!r}")
    try:
        img_bytes = await generate_check1(body.product, body.price, body.address, body.order_date, body.delivery_date)
        return Response(content=img_bytes, media_type="image/jpeg")
    except Exception as e:
        logger.exception(f"[CHECK1] Ошибка генерации: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка генерации: {e}")

@app.post(
    "/generate/check2",
    tags=["Generate"],
    response_class=Response,
    summary="Генерация Чека 2 (A4 MediaMarkt)",
    responses={
        200: {"content": {"image/jpeg": {}}, "description": "JPEG-скриншот чека"},
        401: {"description": "Неверный или отсутствующий API-ключ"},
        422: {"description": "Ошибка валидации параметров"},
        500: {"description": "Ошибка генерации"},
    },
)
async def api_generate_check2(
    body: CheckRequest,
    api_key: str = Depends(verify_api_key),
):
    logger.info(f"[CHECK2] product={body.product!r} price={body.price!r} address={body.address!r}")
    try:
        img_bytes = await generate_check2(body.product, body.price, body.address, body.order_date, body.delivery_date)
        return Response(content=img_bytes, media_type="image/jpeg")
    except Exception as e:
        logger.exception(f"[CHECK2] Ошибка генерации: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка генерации: {e}")

@app.post(
    "/generate/check3",
    tags=["Generate"],
    response_class=Response,
    summary="Генерация Чека 3 (A4 MediaMarkt)",
    responses={
        200: {"content": {"image/jpeg": {}}, "description": "JPEG-скриншот чека"},
        401: {"description": "Неверный или отсутствующий API-ключ"},
        422: {"description": "Ошибка валидации параметров"},
        500: {"description": "Ошибка генерации"},
    },
)
async def api_generate_check3(
    body: CheckRequest,
    api_key: str = Depends(verify_api_key),
):
    logger.info(f"[CHECK3] product={body.product!r} price={body.price!r} address={body.address!r}")
    try:
        img_bytes = await generate_check3(body.product, body.price, body.address, body.order_date, body.delivery_date)
        return Response(content=img_bytes, media_type="image/jpeg")
    except Exception as e:
        logger.exception(f"[CHECK3] Ошибка генерации: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка генерации: {e}")


# ─── ТОЧКА ВХОДА ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    logger.info(f"Запуск API сервера на http://{HOST}:{PORT}")
    uvicorn.run("api_server:app", host=HOST, port=PORT, reload=False, log_level="info")

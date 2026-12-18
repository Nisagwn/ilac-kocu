"""Ortak hata işleyicileri: bozuk istemci girdisi 500 değil 422 döner ve girdi yanıta yansıtılmaz."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

logger = logging.getLogger(__name__)
INVALID_INPUT_DETAIL = "Geçersiz karakter veya değer"


async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI varsayılanı `input` alanıyla gönderilen değeri (parola, sağlık verisi) geri yazar; ayrıca
    NaN/Infinity JSON'a çevrilemediği için 500'e düşer. Yalnızca alan yolu, tür ve mesaj döner."""
    detail = [{"type": e["type"], "loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
    return JSONResponse({"detail": detail}, status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)


async def _unstorable_input(_: Request, exc: Exception) -> JSONResponse:
    """Şemadan geçen ama saklanamayan metin: eşlenmemiş vekil karakter (UTF-8'e çevrilemez) ya da
    PostgreSQL'in kabul etmediği NUL karakteri / aralık dışı sayı."""
    logger.warning("Saklanamayan istek girdisi (%s)", type(exc).__name__)
    return JSONResponse({"detail": INVALID_INPUT_DETAIL}, status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(UnicodeEncodeError, _unstorable_input)
    app.add_exception_handler(DataError, _unstorable_input)

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api import admin, auth, documents, listings, me, measurements, offers, properties, social, valuation
from app.config import get_settings
from app.db import engine
from app.deps import get_redis

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

s = get_settings()
if s.ortam == "uretim" and s.jwt_secret == "degistir-bunu":
    raise RuntimeError("Üretimde JWT_SECRET ayarlanmalı.")

app = FastAPI(
    title="DoğruEv API",
    version="1.0.0",
    description="Yapay zekâ ile metrekare doğrulama, şeffaf teklif ve açıklanabilir değerleme.",
    docs_url=None if s.ortam == "uretim" else "/docs",
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in s.cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def dogrulama_hatasi(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Pydantic hatalarını uygulamanın doğrudan gösterebileceği tek bir mesaja indir.
    hatalar = exc.errors()
    ilk = hatalar[0] if hatalar else {}
    mesaj = str(ilk.get("msg", "Geçersiz istek")).removeprefix("Value error, ")
    alan = ".".join(str(p) for p in ilk.get("loc", [])[1:])
    return JSONResponse(
        status_code=422,
        content={"detail": f"{alan}: {mesaj}" if alan else mesaj, "hatalar": [
            {"loc": h.get("loc"), "msg": h.get("msg")} for h in hatalar
        ]},
    )


for r in (auth, me, properties, measurements, listings, valuation, documents, offers, social, admin):
    app.include_router(r.router)


@app.get("/health", tags=["Sistem"])
def saglik() -> dict:
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    get_redis().ping()
    return {"durum": "ok"}

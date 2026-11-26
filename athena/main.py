"""FastAPI application entrypoint."""
from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from athena.config import settings
from athena.db.session import Base, engine
from athena.whatsapp.webhook import router as webhook_router
from athena.api.health import router as health_router
from athena.api.admin import router as admin_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

# create tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Athena - Multi-Agent WhatsApp Commerce Engine", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(webhook_router)
app.include_router(admin_router)


@app.on_event("startup")
async def startup():
    # seed if empty
    try:
        from scripts.seed_db import main as seed
        seed()
    except Exception as e:
        logging.getLogger("athena").warning("seed failed: %s", e)
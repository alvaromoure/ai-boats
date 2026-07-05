from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from ai_boats.api.admin import router as admin_router
from ai_boats.api.payments import router as payments_router
from ai_boats.api.public import router as public_router
from ai_boats.api.webhooks import router as webhooks_router
from ai_boats.scheduler.tasks import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    await start_scheduler()
    yield
    await stop_scheduler()


app = FastAPI(
    title="AI Boats",
    description="AI-powered boat rental management system",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(webhooks_router, prefix="/webhooks", tags=["webhooks"])
app.include_router(admin_router, prefix="/admin", tags=["admin"])
app.include_router(public_router, prefix="/api", tags=["public"])
app.include_router(payments_router, prefix="/payments", tags=["payments"])


@app.get("/health")
async def health_check():
    return {"status": "ok"}

from ai_boats.api.admin import router as admin_router
from ai_boats.api.payments import router as payments_router
from ai_boats.api.public import router as public_router
from ai_boats.api.webhooks import router as webhooks_router

__all__ = ["admin_router", "payments_router", "public_router", "webhooks_router"]

from fastapi import APIRouter

from app.views.admin import router as admin_router
from app.views.clients import router as clients_router
from app.views.payments import router as payments_router

router = APIRouter(prefix='/api/v1')

router.include_router(admin_router)
router.include_router(clients_router)
router.include_router(payments_router)

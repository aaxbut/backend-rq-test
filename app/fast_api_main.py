import wireup.integration.fastapi as wireup_fastapi
from fastapi import FastAPI

from app.core.config import EnvSecrets
from app.core.containers import container
from app.resources.exc_handlers import exception_handlers
from app.views import router as views_router


def create_fast_api_app() -> FastAPI:
    settings = EnvSecrets()
    app = FastAPI(
        title=settings.APP_TITLE,
        version=settings.VERSION,
        exception_handlers=exception_handlers,
    )
    app.include_router(router=views_router)
    wireup_fastapi.setup(container, app, middleware_mode=True)
    return app


app = create_fast_api_app()

import asyncio

from fastapi import FastAPI
from faststream.rabbit.fastapi import RabbitRouter

from app.core.containers import container
from app.views import router as views_router


async def create_fast_api_app() -> FastAPI:
    router = await container.get(RabbitRouter)
    app = FastAPI()
    app.include_router(router=router)
    app.include_router(router=views_router)
    return app


app = asyncio.run(create_fast_api_app())

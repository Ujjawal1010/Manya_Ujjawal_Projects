from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.routes.restaurants import router as restaurants_router
from app.routes.orders import router as orders_router


def create_app() -> FastAPI:
    app = FastAPI(title="FoodFinder API", version="0.1")

    # Allow Streamlit (and local browsers) to call the API.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:8501", "http://localhost:3000", "*"],  # "*" is permissive for dev
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers 
    app.include_router(restaurants_router, prefix="/restaurants", tags=["restaurants"])
    app.include_router(orders_router, prefix="/orders", tags=["orders"])

    # Startup event: initialize the database/ODM
    @app.on_event("startup")
    async def on_startup():
        await init_db()

    @app.get("/", tags=["health"])
    async def health():
        return {"ok": True, "msg": "FoodFinder backend is running"}

    return app

app = create_app()

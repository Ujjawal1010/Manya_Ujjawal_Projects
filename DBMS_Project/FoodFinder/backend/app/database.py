from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie

from app.config import settings
from app.models.restaurant import Restaurant
from app.models.order import Order

async def init_db():
    client = AsyncIOMotorClient(settings.MONGODB_URI)

    db = client[settings.DB_NAME]

    await init_beanie(
        database=db,
        document_models=[Restaurant, Order]
    )

    print("Connected to MongoDB and initialized Beanie models")

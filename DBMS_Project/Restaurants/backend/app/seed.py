import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie

from app.config import settings
from app.models.restaurant import Restaurant

SAMPLE_RESTAURANTS = [
    {
        "name": "Spice Corner",
        "cuisine": ["Indian"],
        "location": {"type": "Point", "coordinates": [77.2090, 28.6139]},
        "address": "Connaught Place, New Delhi",
        "menu": [
            {"itemId": "i1", "name": "Paneer Butter Masala", "price": 200, "desc": "Creamy tomato gravy"},
            {"itemId": "i2", "name": "Tandoori Roti", "price": 30, "desc": "Stone-baked flatbread"}
        ]
    },
    {
        "name": "Noodle Hub",
        "cuisine": ["Chinese"],
        "location": {"type": "Point", "coordinates": [77.2200, 28.6200]},
        "address": "Karol Bagh, New Delhi",
        "menu": [
            {"itemId": "i1", "name": "Chow Mein", "price": 150, "desc": ""},
            {"itemId": "i2", "name": "Veg Manchurian", "price": 180, "desc": ""}
        ]
    },
    {
        "name": "Pizza Plaza",
        "cuisine": ["Italian"],
        "location": {"type": "Point", "coordinates": [77.2150, 28.6150]},
        "address": "Rajiv Chowk, New Delhi",
        "menu": [
            {"itemId": "i1", "name": "Margherita", "price": 300, "desc": ""},
            {"itemId": "i2", "name": "Veggie Supreme", "price": 350, "desc": ""}
        ]
    }
]


async def run_seed():
    # Connect motor client using settings
    client = AsyncIOMotorClient(settings.MONGODB_URI)
    db = client[settings.DB_NAME]

    # Initialize Beanie with models so we can use Document helpers
    await init_beanie(database=db, document_models=[Restaurant])

    print("Connected to DB — seeding restaurants...")

    # Clear existing sample restaurants 
    await Restaurant.get_motor_collection().delete_many({})

    # 4) Insert sample restaurants
    # Use the underlying motor collection to insert the dicts directly
    result = await Restaurant.get_motor_collection().insert_many(SAMPLE_RESTAURANTS)
    print(f"Inserted restaurant ids: {result.inserted_ids}")

    # 5) Ensure 2dsphere index on location for geo queries
    await Restaurant.get_motor_collection().create_index([("location", "2dsphere")])
    print("Created 2dsphere index on 'location' field")

    # 6) Close client
    client.close()
    print("Seeding complete.")


if __name__ == "__main__":
    asyncio.run(run_seed())

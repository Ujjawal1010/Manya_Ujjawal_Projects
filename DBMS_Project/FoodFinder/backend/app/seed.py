import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie

from app.config import settings
from app.models.restaurant import Restaurant

SAMPLE_RESTAURANTS = [
  {
    "name": "Kandoli Adda",
    "cuisine": ["Cafe", "Fast Food"],
    "location": { "type": "Point", "coordinates": [77.9695, 30.3907] },
    "address": "Kandoli, Pondha, Dehradun, Uttarakhand 248007",
    "menu": [
        { "itemId": "k1", "name": "Farmhouse Pizza", "price": 260, "desc": "Stone-oven veggie pizza" },
        { "itemId": "k2", "name": "Cold Coffee", "price": 90, "desc": "Chilled creamy coffee" },
        { "itemId": "k3", "name": "Cheese Garlic Bread", "price": 120, "desc": "Crispy garlic bread topped with cheese" },
        { "itemId": "k4", "name": "Choco Lava Cake", "price": 80, "desc": "Warm chocolate cake with molten center" },
        { "itemId": "k5", "name": "Veg Burger", "price": 70, "desc": "Patty burger with sauces and veggies" }
    ],
    "rating": 4.3,
    "ratingsCount": 235
  },
  {
    "name": "Swadu Cafe",
    "cuisine": ["Cafe", "Chinese", "Snacks"],
    "location": { "type": "Point", "coordinates": [77.9702, 30.3860] },
    "address": "Near Girls Hostel, Kandoli, Pondha, Dehradun, Uttarakhand 248007",
    "menu": [
        { "itemId": "s1", "name": "Veg Noodles", "price": 120, "desc": "Stir-fried noodles with vegetables" },
        { "itemId": "s2", "name": "Paneer Momos", "price": 80, "desc": "Steamed dumplings stuffed with paneer" },
        { "itemId": "s3", "name": "Hakka Noodles", "price": 130, "desc": "Classic Indo-Chinese fried noodles" },
        { "itemId": "s4", "name": "Cold Coffee", "price": 70, "desc": "Iced coffee served chilled" },
        { "itemId": "s5", "name": "Veg Fried Rice", "price": 110, "desc": "Fried rice with vegetables and sauces" }
    ],
    "rating": 4.1,
    "ratingsCount": 111
  },
  {
    "name": "Food Planet",
    "cuisine": ["North Indian", "Snacks"],
    "location": { "type": "Point", "coordinates": [77.9685, 30.3820] },
    "address": "Pondha Road, Near Bidholi, Dehradun, Uttarakhand 248007",
    "menu": [
        { "itemId": "f1", "name": "Chole Bhature", "price": 70, "desc": "Spicy chickpeas with fried bhature" },
        { "itemId": "f2", "name": "Aloo Paratha", "price": 40, "desc": "Stuffed potato paratha with curd" },
        { "itemId": "f3", "name": "Rajma Rice", "price": 60, "desc": "Red kidney beans served with steamed rice" },
        { "itemId": "f4", "name": "Paneer Thali", "price": 90, "desc": "Thali with paneer curry, roti and rice" },
        { "itemId": "f5", "name": "Masala Dosa", "price": 80, "desc": "Crispy dosa stuffed with masala potatoes" }
    ],
    "rating": 4.0,
    "ratingsCounts": 987
  },
  {
    "name": "Himalayan Bites",
    "cuisine": ["Chinese", "Tibetan", "Snacks"],
    "location": { "type": "Point", "coordinates": [77.9710, 30.3890] },
    "address": "Bidholi Market, Pondha, Dehradun, Uttarakhand 248007",
    "menu": [
        { "itemId": "h1", "name": "Chicken Momos", "price": 90, "desc": "Juicy steamed momo with chutney" },
        { "itemId": "h2", "name": "Veg Spring Roll", "price": 60, "desc": "Crispy rolls stuffed with veggies" },
        { "itemId": "h3", "name": "Chicken Fried Rice", "price": 120, "desc": "Fried rice with chicken pieces" },
        { "itemId": "h4", "name": "Veg Thukpa", "price": 80, "desc": "Tibetan noodle soup with vegetables" },
        { "itemId": "h5", "name": "Paneer Momos", "price": 70, "desc": "Soft paneer-stuffed steamed momos" }
    ],
    "rating": 4.2,
    "ratingsCount": 678
  },
  {
    "name": "Hunger Point",
    "cuisine": ["Fast Food", "Snacks"],
    "location": { "type": "Point", "coordinates": [77.9728, 30.3848] },
    "address": "Near Petroleum University Road, Bidholi, Dehradun, Uttarakhand 248007",
    "menu": [
        { "itemId": "hp1", "name": "Cheese Maggi", "price": 50, "desc": "Creamy Maggi topped with cheese" },
        { "itemId": "hp2", "name": "Veg Burger", "price": 40, "desc": "Soft bun burger with veg patty" },
        { "itemId": "hp3", "name": "French Fries", "price": 45, "desc": "Crispy salted fries" },
        { "itemId": "hp4", "name": "Masala Sandwich", "price": 55, "desc": "Toasted sandwich with spicy filling" },
        { "itemId": "hp5", "name": "Oreo Shake", "price": 80, "desc": "Thick shake blended with Oreo" }
    ],
    "rating": 4.0,
    "ratingsCount": 666
  },
  {
    "name": "Night Owl Kitchen",
    "cuisine": ["Fast Food", "Chinese", "Snacks"],
    "location": { "type": "Point", "coordinates": [77.9679, 30.3881] },
    "address": "Opposite UPES, Bidholi, Dehradun, Uttarakhand 248007",
    "menu": [
        { "itemId": "n1", "name": "Chicken Roll", "price": 90, "desc": "Soft paratha roll filled with chicken" },
        { "itemId": "n2", "name": "Veg Momos", "price": 50, "desc": "Steamed vegetable momos" },
        { "itemId": "n3", "name": "Paneer Roll", "price": 80, "desc": "Stuffed paneer wrap with sauces" },
        { "itemId": "n4", "name": "Tandoori Momos", "price": 110, "desc": "Tandoor-finished spicy momos" },
        { "itemId": "n5", "name": "Fried Chicken Momos", "price": 100, "desc": "Crispy fried chicken momos" }
    ],
    "rating": 4.1,
    "ratingsCount": 456
  }
]

async def run_seed():
    # 1) Create motor client and select database
    client = AsyncIOMotorClient(settings.MONGODB_URI)
    db = client[settings.DB_NAME]

    # 2) Initialize Beanie with your models (so app works later)
    await init_beanie(database=db, document_models=[Restaurant])
    print("Connected to DB — seeding restaurants...")

    # 3) Use Motor collection operations directly (works with any Beanie version)
    coll = db.get_collection("restaurants")

    # 4) Clear existing sample restaurants (useful in dev)
    await coll.delete_many({})

    # 5) Insert sample restaurants (insert_many returns InsertManyResult)
    result = await coll.insert_many(SAMPLE_RESTAURANTS)
    print(f"Inserted restaurant ids: {result.inserted_ids}")

    # 6) Ensure 2dsphere index on location for geo queries
    await coll.create_index([("location", "2dsphere")])
    print("Created 2dsphere index on 'location' field")

    # 7) Close client
    client.close()
    print("Seeding complete.")


if __name__ == "__main__":
    asyncio.run(run_seed())

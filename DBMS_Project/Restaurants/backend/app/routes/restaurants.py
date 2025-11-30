# backend/app/routes/restaurants.py

from typing import Optional, List
from fastapi import APIRouter, HTTPException, Query
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorClient

from app.config import settings
from app.models.restaurant import Restaurant

router = APIRouter()

# Create a Motor client & DB at module import (reuse across requests)
_motor_client: AsyncIOMotorClient = AsyncIOMotorClient(settings.MONGODB_URI)
_motor_db = _motor_client[settings.DB_NAME]


@router.get("/near", summary="Find restaurants near a point")
async def find_nearby(
    lng: float = Query(..., description="Longitude (x coordinate)"),
    lat: float = Query(..., description="Latitude (y coordinate)"),
    radius: int = Query(5000, description="Search radius in meters"),
    cuisine: Optional[str] = Query(None, description="Optional cuisine filter"),
    limit: int = Query(50, description="Max number of results to return"),
):
    """
    Search for restaurants near a given longitude/latitude.
    Returns restaurants sorted by distance (meters) and a 'dist' field.
    """
    # Validate inputs
    if limit <= 0 or limit > 200:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 200")

    # Build aggregation pipeline using $geoNear (must be the first stage)
    geo_near_stage = {
        "$geoNear": {
            "near": {"type": "Point", "coordinates": [lng, lat]},
            "distanceField": "dist",
            "spherical": True,
            "maxDistance": radius
        }
    }

    pipeline = [geo_near_stage]

    # Optional cuisine match
    if cuisine:
        pipeline.append({"$match": {"cuisine": cuisine}})

    # Projection: return only required fields
    pipeline.append({
        "$project": {
            "name": 1,
            "cuisine": 1,
            "address": 1,
            "rating": 1,
            "dist": 1
        }
    })

    pipeline.append({"$limit": limit})

    # Use Motor async collection to run aggregation (non-blocking)
    coll = _motor_db.get_collection("restaurants")
    cursor = coll.aggregate(pipeline)

    results = []
    async for doc in cursor:
        # convert ObjectId to string for JSON friendliness
        if "_id" in doc:
            doc["_id"] = str(doc["_id"])
        # Optionally convert distance to float and round
        if "dist" in doc:
            try:
                doc["dist"] = float(doc["dist"])
            except Exception:
                pass
        results.append(doc)

    return results


@router.get("/{restaurant_id}", summary="Get restaurant details (including menu)")
async def get_restaurant(restaurant_id: str):
    """
    Return full restaurant document (including embedded menu).
    restaurant_id should be a string ObjectId.
    """
    if not ObjectId.is_valid(restaurant_id):
        raise HTTPException(status_code=400, detail="Invalid restaurant id")

    restaurant = await Restaurant.get(ObjectId(restaurant_id))
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    # Beanie Document is Pydantic, FastAPI will serialize it automatically.
    return restaurant

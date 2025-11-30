from typing import Optional, List
from fastapi import APIRouter, HTTPException, Query
from bson import ObjectId

from app.models.restaurant import Restaurant

router = APIRouter()


@router.get("/near", summary="Find restaurants near a point")
async def find_nearby(
    lng: float = Query(..., description="Longitude (x coordinate)"),
    lat: float = Query(..., description="Latitude (y coordinate)"),
    radius: int = Query(5000, description="Search radius in meters"),
    cuisine: Optional[str] = Query(None, description="Optional cuisine filter"),
    limit: int = Query(50, description="Max number of results to return"),
):
   
    if limit <= 0 or limit > 200:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 200")

    # Build aggregation pipeline using $geoNear
    geo_near_stage = {
        "$geoNear": {
            "near": {"type": "Point", "coordinates": [lng, lat]},
            "distanceField": "dist",
            "spherical": True,
            "maxDistance": radius
        }
    }

    pipeline = [geo_near_stage]

    if cuisine:
        pipeline.append({"$match": {"cuisine": cuisine}})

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

    cursor = Restaurant.get_motor_collection().aggregate(pipeline)
    results = []
    async for doc in cursor:
        # convert ObjectId to string for JSON friendliness
        doc["_id"] = str(doc["_id"])
        results.append(doc)

    return results


@router.get("/{restaurant_id}", summary="Get restaurant details (including menu)")
async def get_restaurant(restaurant_id: str):

    if not ObjectId.is_valid(restaurant_id):
        raise HTTPException(status_code=400, detail="Invalid restaurant id")

    restaurant = await Restaurant.get(ObjectId(restaurant_id))
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    return restaurant

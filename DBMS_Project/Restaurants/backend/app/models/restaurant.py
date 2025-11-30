from typing import List, Dict
from pydantic import BaseModel, Field
from beanie import Document

class MenuItem(BaseModel):
    itemId: str = Field(..., description="unique id for the menu item (string)")
    name: str
    price: float
    desc: str = ""

class Restaurant(Document):
    """
    Restaurant document stored in the `restaurants` collection.

    location must be a GeoJSON Point: {"type": "Point", "coordinates": [lng, lat]}
    (NOTE: order is longitude, latitude)
    """
    name: str
    cuisine: List[str] = []
    rating: float = 0.0
    ratingsCount: int = 0

    # GeoJSON point: {"type": "Point", "coordinates": [lng, lat]}
    location: Dict[str, object]

    address: str = ""
    menu: List[MenuItem] = []

    class Collection:
        name = "restaurants"

from typing import List
from pydantic import BaseModel, Field
from beanie import Document
from datetime import datetime
from bson import ObjectId


class OrderItem(BaseModel):
    """
    Each item in the order (snapshot from restaurant's menu)
    """
    itemId: str
    name: str
    price: float
    qty: int


class Order(Document):
    """
    Order document stored in the `orders` collection.
    """
    user_name: str
    phone: str
    restaurant_id: ObjectId

    items: List[OrderItem] = []
    total_price: float

    delivery_address: str

    status: str = "pending"  # pending / accepted / delivered
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Collection:
        name = "orders"

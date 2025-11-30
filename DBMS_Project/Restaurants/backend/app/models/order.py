from typing import List
from pydantic import BaseModel, Field
from beanie import Document, PydanticObjectId
from datetime import datetime
from bson import ObjectId


class OrderItem(BaseModel):
    itemId: str
    name: str
    price: float
    qty: int


class Order(Document):
    user_name: str
    phone: str
    restaurant_id: PydanticObjectId

    items: List[OrderItem] = []
    total_price: float

    delivery_address: str

    status: str = "pending"
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "orders"

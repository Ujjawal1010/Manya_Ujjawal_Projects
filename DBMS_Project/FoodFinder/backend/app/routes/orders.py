from typing import List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from bson import ObjectId

from app.models.order import Order, OrderItem
from app.models.restaurant import Restaurant

router = APIRouter()

class OrderRequestItem(BaseModel):
    itemId: str = Field(..., description="menu item id from restaurant.menu")
    qty: int = Field(1, gt=0, description="quantity (> 0)")

class PlaceOrderRequest(BaseModel):
    user_name: str = Field(..., description="Customer name")
    phone: str = Field(..., description="Phone number")
    restaurant_id: str = Field(..., description="Restaurant ObjectId as string")
    items: List[OrderRequestItem] = Field(..., description="List of items with qty")
    delivery_address: str = Field("", description="Delivery address (optional)")


@router.post("/", response_model=Order, status_code=201, summary="Place an order")
async def place_order(payload: PlaceOrderRequest):

    # Validate restaurant id
    if not ObjectId.is_valid(payload.restaurant_id):
        raise HTTPException(status_code=400, detail="Invalid restaurant_id")

    rest = await Restaurant.get(ObjectId(payload.restaurant_id))
    if not rest:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    # Build order items by looking up menu entries in the restaurant document
    order_items = []
    for req_item in payload.items:
        menu_item = next((m for m in rest.menu if m.itemId == req_item.itemId), None)
        if not menu_item:
            raise HTTPException(status_code=400, detail=f"Menu item not found: {req_item.itemId}")
        order_item = OrderItem(
            itemId=menu_item.itemId,
            name=menu_item.name,
            price=float(menu_item.price),
            qty=int(req_item.qty)
        )
        order_items.append(order_item)

    # Compute total (server-side)
    total_price = sum(it.price * it.qty for it in order_items)

    # Create and insert the Order document
    order_doc = Order(
        user_name=payload.user_name,
        phone=payload.phone,
        restaurant_id=ObjectId(payload.restaurant_id),
        items=order_items,
        total_price=float(total_price),
        delivery_address=payload.delivery_address,
    )

    await order_doc.insert()  # inserts and populates .id

    return order_doc


@router.get("/{order_id}", response_model=Order, summary="Get order by id")
async def get_order(order_id: str):
    """
    Return stored order document by id.
    """
    if not ObjectId.is_valid(order_id):
        raise HTTPException(status_code=400, detail="Invalid order id")

    order = await Order.get(ObjectId(order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    return order

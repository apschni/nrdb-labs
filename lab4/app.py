import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal
from urllib.error import URLError
from urllib.request import Request, urlopen
from uuid import uuid4

from fastapi import Body, FastAPI, HTTPException
from pydantic import BaseModel, Field


CATALOG = {
    "Stationery": Decimal("249.90"),
    "Books": Decimal("699.90"),
    "Home": Decimal("1799.90"),
    "Electronics": Decimal("5499.90"),
}

app = FastAPI(title="Shop orders")


class Order(BaseModel):
    category: Literal["Stationery", "Books", "Home", "Electronics"]
    channel: Literal["Organic", "Ads", "Email"]
    quantity: int = Field(ge=1, le=10)
    payment_success: bool


class CreatedOrders(BaseModel):
    inserted: int
    created_at: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/catalog")
def catalog():
    return {name: str(price) for name, price in CATALOG.items()}


@app.post("/orders", status_code=201, response_model=CreatedOrders)
def create_orders(orders: Annotated[list[Order], Body(min_length=1, max_length=1000)]):
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    rows = [
        {
            "order_id": uuid4().int >> 64,
            "created_at": created_at,
            "category": order.category,
            "channel": order.channel,
            "status": "paid" if order.payment_success else "cancelled",
            "amount": str(CATALOG[order.category] * order.quantity),
        }
        for order in orders
    ]
    request = Request(
        "http://clickhouse:8123/?query=INSERT%20INTO%20shop.orders%20FORMAT%20JSONEachRow",
        data="\n".join(json.dumps(row) for row in rows).encode(),
        headers={"X-ClickHouse-User": "shop_writer", "X-ClickHouse-Key": "lab4-writer"},
    )
    try:
        with urlopen(request, timeout=10) as response:
            response.read()
    except (URLError, TimeoutError) as error:
        raise HTTPException(status_code=503, detail="Order storage unavailable") from error
    return {"inserted": len(rows), "created_at": created_at}

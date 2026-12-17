from datetime import date
from pydantic import BaseModel, Field
from typing import Literal

class PurchaseCreate(BaseModel):
    product_id: int
    purchase_date: date
    quantity: int = Field(gt=0)
    unit_cost_rub: float = Field(gt=0)
    document_number: str = "MANUAL"

class SaleCreate(BaseModel):
    product_id: int
    sale_date: date
    marketplace: Literal["Ozon", "WB"]
    quantity: int = Field(gt=0)
    unit_price_rub: float = Field(gt=0)
    commission_rub: float = Field(default=0, ge=0)
    logistics_rub: float = Field(default=0, ge=0)
    advertising_rub: float = Field(default=0, ge=0)
    external_id: str | None = None

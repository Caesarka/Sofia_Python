from datetime import datetime
from pydantic import BaseModel, Field
from typing import Literal, Optional

# Listing status values stored in the database ('inactive' = pending review).
# See L3_Business_Logic/listing_status.py for the lifecycle rules.
RealtyStatus = Literal['inactive', 'active', 'on_hold', 'sold', 'withdrawn']

class Realty(BaseModel):
    

    title: str
    price: float
    city: str
    address: str
    image: str | None = None
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    published_at: Optional[datetime] = None
    status: str | None = 'inactive'
    user_id: int
    is_deleted: int = 0
    id: int | None = None
    
    #class Config:
    #    orm_mode = True

class RealtyPatch(BaseModel):
    
    title: Optional[str] = None
    price: Optional[float] = None
    city: Optional[str] = None
    address: Optional[str] = None
    image: Optional[str] = None
    # Was Optional[int], but the database stores 'active' / 'inactive'.
    status: Optional[RealtyStatus] = None
    is_deleted: Optional[int] = None
    # The ORM column is DateTime, so it needs a datetime object (ISO strings are parsed).
    published_at: Optional[datetime] = None

    #class Config:
    #    orm_mode = True
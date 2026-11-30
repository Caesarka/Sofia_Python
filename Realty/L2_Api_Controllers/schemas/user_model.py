from pydantic import BaseModel, ConfigDict, Field, EmailStr
from datetime import datetime
import hashlib
#from enum import Enum


#class UserRole(str, Enum):
#    BUYER = "buyer"
#    REALTOR = "realtor"
#    ADMIN = "admin"
#

class UserLogin(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str
    password: str

class UserAuth(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    name: str
    email: str
    password: str
    reg_date: str = Field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    role: str
    status: str = 'active'


    
    @staticmethod
    def hash_password(password):
        return hashlib.sha256(password.encode()).hexdigest()


class UserPublic(BaseModel):
    """What the API is allowed to return about a user: everything except the password hash."""
    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    name: str
    email: str
    reg_date: str
    role: str
    status: str = 'active'



class UserUpdate(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str | None = None
    email: str | None = None
    password: str | None = None


class UserCreate(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: int | None = None
    name: str | None = None
    email: EmailStr | None = None
    password: str | None = None
    role: str | None = None

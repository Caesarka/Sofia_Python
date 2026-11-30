from pydantic import BaseModel, ConfigDict, Field, EmailStr
from datetime import datetime
from passlib.context import CryptContext
#from enum import Enum

# New passwords: PBKDF2-SHA256 (random salt per password, deliberately slow).
# Old accounts still have unsalted SHA-256 hex hashes ("hex_sha256"): they are
# accepted at login and replaced with a PBKDF2 hash right after a successful login.
pwd_context = CryptContext(schemes=["pbkdf2_sha256", "hex_sha256"], deprecated=["hex_sha256"])

MIN_PASSWORD_LENGTH = 8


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
    def hash_password(password: str) -> str:
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(password: str, stored_hash: str) -> tuple[bool, str | None]:
        """Check a password against a stored hash.

        Returns (is_valid, new_hash). new_hash is set when the stored hash uses an
        outdated scheme and should be replaced; otherwise it is None.
        """
        try:
            return pwd_context.verify_and_update(password, stored_hash)
        except (ValueError, TypeError):
            # Empty or unrecognised hash in the database: treat as a failed login.
            return False, None


class NewPassword(BaseModel):
    """Rules for a password chosen by the user (registration or change)."""
    password: str = Field(min_length=MIN_PASSWORD_LENGTH)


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
    password: str | None = Field(default=None, min_length=MIN_PASSWORD_LENGTH)


class UserCreate(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: int | None = None
    name: str | None = None
    email: EmailStr | None = None
    password: str | None = None
    role: str | None = None

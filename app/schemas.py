from pydantic import BaseModel
from fastapi_users import schemas
import uuid


class PostCreate(BaseModel):
    title:str
    content:str

class UserRead(schemas.BaseUser[uuid.UUID]):
    id: uuid.UUID
    email: str
    is_active: bool
    is_superuser: bool
    is_verified: bool

class UserCreate(schemas.BaseUserCreate):
    email: str
    password: str

class UserUpdate(schemas.BaseUserUpdate):
    email: str
    password: str
from datetime import datetime

from typing import Literal

from pydantic import BaseModel, EmailStr, constr, validator


class TaskCreate(BaseModel):
    title: constr(strip_whitespace=True, min_length=1, max_length=255)
    priority: Literal["low", "medium", "high"] = "medium"
    description: str | None = None


class UserCreate(BaseModel):
    name: constr(strip_whitespace=True, min_length=1, max_length=255)
    email: EmailStr
    password: str

    @validator("password")
    def password_length(cls, v):
        if len(v) < 8 or len(v.encode()) > 72:
            raise ValueError("Use 8 to 72 characters.")
        return v


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    created_at: datetime

    class Config:
        orm_mode = True


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str
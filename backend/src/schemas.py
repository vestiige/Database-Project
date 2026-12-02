from typing import Literal

from pydantic import BaseModel, EmailStr, Field

TicketPriority = Literal["low", "medium", "high", "critical"]
TicketStatus = Literal["open", "in progress", "closed"]


class LoginInput(BaseModel):
    identifier: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


class CreateCustomerInput(BaseModel):
    email: EmailStr = Field(min_length=3, max_length=254)
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=8, max_length=64)


class ChangePasswordInput(BaseModel):
    current_password: str = Field(min_length=1, max_length=64)
    new_password: str = Field(min_length=8, max_length=64)


class CreateTicketInput(BaseModel):
    category: str = Field(min_length=1, max_length=50)
    priority: str = "medium"
    description: str = Field(min_length=1, max_length=2000)


class SendMessageInput(BaseModel):
    content: str = Field(min_length=1)


class ChangeTicketPriorityInput(BaseModel):
    priority: TicketPriority


class ChangeTicketStatusInput(BaseModel):
    status: TicketStatus


class CreateStaffInput(BaseModel):
    email: EmailStr = Field(min_length=3, max_length=254)
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=8, max_length=64)
    department_id: int
    role: str
    manager_id: int | None = None


# the Update* inputs below are partial: a field left out stays unchanged
class UpdateProfileInput(BaseModel):
    email: EmailStr | None = Field(default=None, max_length=254)
    username: str | None = Field(default=None, min_length=1, max_length=50)


class CreateDepartmentInput(BaseModel):
    department_name: str = Field(min_length=1, max_length=100)
    manager_id: int | None = None


class UpdateDepartmentInput(BaseModel):
    department_name: str | None = Field(default=None, min_length=1, max_length=100)
    manager_id: int | None = None


class UpdateStaffInput(BaseModel):
    department_id: int | None = None
    reports_to: int | None = None

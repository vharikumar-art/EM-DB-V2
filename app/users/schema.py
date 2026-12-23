from pydantic import BaseModel, EmailStr, Field

from app.users.model import AdminAccessLevel, UserRole, UserStatus


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    phoneNumber: str | None = Field(default=None, min_length=7, max_length=20)
    accessLevel: AdminAccessLevel = AdminAccessLevel.FULL
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.EMPLOYEE
    branch: str | None = Field(default=None, max_length=100, description="Branch name (department, location, etc.)")
    assignedToAdmin: str | None = Field(default=None, description="Employee ID of the admin this user is assigned to")
    status: UserStatus = UserStatus.ACTIVE


class UserUpdate(BaseModel):
    name: str | None = None
    phoneNumber: str | None = Field(default=None, min_length=7, max_length=20)
    accessLevel: AdminAccessLevel | None = AdminAccessLevel.FULL
    role: UserRole | None = None
    status: UserStatus | None = None
    branch: str | None = None
    assignedToAdmin: str | None = None


class UserOut(BaseModel):
    id: str
    name: str
    email: EmailStr
    phoneNumber: str | None = None
    accessLevel: AdminAccessLevel = AdminAccessLevel.FULL
    role: UserRole
    status: UserStatus
    branch: str | None = None
    user_last_login: str | None = None
    createdAt: str | None = None
    updatedAt: str | None = None


class UserProfileOut(BaseModel):
    id: str
    name: str
    email: EmailStr
    phoneNumber: str | None = None
    branch: str | None = None
    role: UserRole
    accessLevel: AdminAccessLevel = AdminAccessLevel.FULL
    status: UserStatus
    profilePictureUrl: str | None = None
    createdAt: str | None = None
    updatedAt: str | None = None


class PasswordUpdate(BaseModel):
    old_password: str | None = Field(default=None, min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class PasswordReset(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)

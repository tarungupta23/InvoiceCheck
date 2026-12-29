from pydantic import BaseModel, ConfigDict, EmailStr, Field, PositiveInt, SecretStr, field_validator


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: SecretStr = Field(min_length=1)

    @field_validator("password")
    @classmethod
    def bcrypt_limit(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode()) > 72:
            raise ValueError("Password exceeds 72 bytes")
        return value


class Register(Login):
    name: str = Field(min_length=1, max_length=120, pattern=r"\S")
    department_id: PositiveInt
    password: SecretStr = Field(min_length=8)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    role: str
    department_id: int


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

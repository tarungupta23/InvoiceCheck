from pydantic import BaseModel, Field


class Review(BaseModel):
    comments: str | None = Field(default=None, max_length=2000)

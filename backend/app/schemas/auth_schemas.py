from pydantic import BaseModel


class Token(BaseModel):
    access_token: str
    token_type: str


class UserOut(BaseModel):
    id: int
    username: str
    role: str

    class Config:
        orm_mode = True

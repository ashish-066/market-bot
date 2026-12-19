from pydantic import BaseModel, Field, ConfigDict


class ChatRequest(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    client_id: str = Field(
        min_length=1,
        max_length=128
    )

    session_id: str = Field(
        min_length=1,
        max_length=128
    )

    message: str = Field(
        min_length=1,
        max_length=10000
    )

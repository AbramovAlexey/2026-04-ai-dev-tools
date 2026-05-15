import json
from typing import Literal, Union

from pydantic import BaseModel


class Item(BaseModel):
    id: int
    name: str
    description: str | None = None


class ItemList(BaseModel):
    items: list[Item]


class AgentResponse(BaseModel):
    status: Literal["success", "error"]
    action: str
    data: Union[dict, list, None] = None
    errors: str | None = None

    def to_text(self) -> str:
        data_str = json.dumps(self.data, ensure_ascii=False) if self.data is not None else "-"
        return (
            f"Status: {self.status}\n"
            f"Action: {self.action}\n"
            f"Data: {data_str}\n"
            f"Errors: {self.errors or '-'}"
        )

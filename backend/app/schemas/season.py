from datetime import datetime

from pydantic import BaseModel, computed_field


class SeasonOut(BaseModel):
    id: int
    number: int
    start_date: datetime
    end_date: datetime
    is_active: bool

    @computed_field
    @property
    def name(self) -> str:
        return f"Сезон {self.number}"

    model_config = {"from_attributes": True}


class SeasonHistoryEntry(BaseModel):
    rank: int
    player_id: int
    username: str
    rating: int
    league: str

    model_config = {"from_attributes": True}

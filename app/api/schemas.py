"""Contratos Pydantic dos endpoints REST."""
from typing import Any, Literal
from pydantic import BaseModel, Field, ConfigDict, StrictInt


class MatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    match_id: StrictInt = Field(gt=0, description="ID da partida no StatsBomb Open Data")


class PlayerProfileRequest(MatchRequest):
    player_name: str = Field(min_length=1, max_length=120)


class NarrationRequest(MatchRequest):
    style: Literal["formal", "humoristico", "tecnico"] = "formal"


class KeyEvent(BaseModel):
    minute: int | None = None
    second: int = 0
    period: int | None = None
    event: str
    player: str | None = None
    team: str | None = None
    description: str


class MatchSummaryResponse(BaseModel):
    match_id: int
    teams: list[str]
    score: dict[str, int]
    winner: str | None
    key_events: list[KeyEvent]
    event_counts: dict[str, int]
    total_events: int
    summary: str


class PlayerProfileResponse(BaseModel):
    match_id: int
    player_name: str
    team: str | None = None
    period_filter: int | None = None
    stats: dict[str, Any]
    analysis: str


class NarrationResponse(BaseModel):
    match_id: int
    style: str
    narration: str


class EventsResponse(BaseModel):
    match_id: int
    events: list[KeyEvent]


class PlayerListItem(BaseModel):
    player_id: int | None = None
    player_name: str
    team: str | None = None


class PlayersResponse(BaseModel):
    match_id: int
    players: list[PlayerListItem]


class PlayerCompareRequest(MatchRequest):
    player_a: str = Field(min_length=1, max_length=120)
    player_b: str = Field(min_length=1, max_length=120)


class PlayerCompareResponse(BaseModel):
    match_id: int
    player_a: dict[str, Any]
    player_b: dict[str, Any]
    comparison: dict[str, Any]


class AgentQuestionRequest(MatchRequest):
    question: str = Field(min_length=3, max_length=1000)


class AgentQuestionResponse(BaseModel):
    match_id: int
    question: str
    answer: str

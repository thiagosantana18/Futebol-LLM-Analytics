"""API REST para resumos, perfis de jogador, eventos e narração."""
from fastapi import FastAPI, HTTPException

from app.api.schemas import (
    AgentQuestionRequest,
    AgentQuestionResponse,
    EventsResponse,
    MatchRequest,
    MatchSummaryResponse,
    NarrationRequest,
    NarrationResponse,
    PlayerCompareRequest,
    PlayerCompareResponse,
    PlayerProfileRequest,
    PlayerProfileResponse,
    PlayersResponse,
)
from app.agents.react_agent import ask_match_agent
from app.core.analytics import compare_players, key_events, list_players
from app.data.statsbomb_client import StatsBombDataError
from app.services.football_service import (
    build_player_profile,
    load_match,
    narrate_match,
    summarize_match,
)

app = FastAPI(
    title="Futebol Analytics API",
    description=(
        "Análises de partidas StatsBomb com estatísticas calculadas a partir de eventos "
        "e geração textual por um LLM local."
    ),
    version="1.0.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "futebol-analytics-api"}


@app.post("/match_summary", response_model=MatchSummaryResponse)
def match_summary(payload: MatchRequest) -> dict:
    try:
        return summarize_match(payload.match_id)
    except StatsBombDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (RuntimeError, OSError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/player_profile", response_model=PlayerProfileResponse)
def player_profile_endpoint(payload: PlayerProfileRequest) -> dict:
    try:
        return build_player_profile(payload.match_id, payload.player_name)
    except StatsBombDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (RuntimeError, OSError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/narration", response_model=NarrationResponse)
def narration(payload: NarrationRequest) -> dict:
    try:
        return narrate_match(payload.match_id, payload.style)
    except StatsBombDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (RuntimeError, OSError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/players", response_model=PlayersResponse)
def match_players(payload: MatchRequest) -> dict:
    try:
        data = load_match(payload.match_id)
        return {"match_id": payload.match_id, "players": list_players(data)}
    except StatsBombDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/player_compare", response_model=PlayerCompareResponse)
def player_compare(payload: PlayerCompareRequest) -> dict:
    try:
        data = load_match(payload.match_id)
        result = compare_players(data, payload.player_a, payload.player_b)
        return {"match_id": payload.match_id, **result}
    except StatsBombDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/match_events", response_model=EventsResponse)
def match_events(payload: MatchRequest) -> dict:
    try:
        data = load_match(payload.match_id)
        return {"match_id": payload.match_id, "events": key_events(data)}
    except StatsBombDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/ask_match", response_model=AgentQuestionResponse)
def ask_match(payload: AgentQuestionRequest) -> dict:
    try:
        data = load_match(payload.match_id)
        answer = ask_match_agent(data, payload.question)
        return {"match_id": payload.match_id, "question": payload.question, "answer": answer}
    except StatsBombDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (RuntimeError, OSError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

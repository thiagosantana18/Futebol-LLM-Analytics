"""Cálculos determinísticos sobre eventos e escalações do StatsBomb."""
from __future__ import annotations

from collections import Counter
from typing import Any, Iterable


def _name(value: Any) -> str | None:
    if isinstance(value, dict):
        return value.get("name") or value.get("player_name") or value.get("team_name")
    if value is None:
        return None
    return str(value)


def _nested(event: dict[str, Any], root: str, key: str, default: Any = None) -> Any:
    value = event.get(root)
    if isinstance(value, dict):
        return value.get(key, default)
    # Compatibilidade com DataFrames/exports achatados do StatsBombPy.
    return event.get(f"{root}_{key}", default)


def _event_type(event: dict[str, Any]) -> str:
    return (_name(event.get("type")) or event.get("type_name") or "").strip()


def _player_name(event: dict[str, Any]) -> str | None:
    return _name(event.get("player")) or event.get("player_name")


def _team_name(event: dict[str, Any]) -> str | None:
    return _name(event.get("team")) or event.get("team_name")


def _period(event: dict[str, Any]) -> int | None:
    try:
        return int(event.get("period"))
    except (TypeError, ValueError):
        return None


def _minute(event: dict[str, Any]) -> int | None:
    try:
        return int(event.get("minute"))
    except (TypeError, ValueError):
        return None


def _second(event: dict[str, Any]) -> int:
    try:
        return int(event.get("second") or 0)
    except (TypeError, ValueError):
        return 0


def _is_goal(event: dict[str, Any]) -> bool:
    """Gol em finalização; gols contra são tratados separadamente no placar."""
    if _event_type(event) != "Shot":
        return False
    outcome = _name(_nested(event, "shot", "outcome"))
    return outcome == "Goal" or event.get("shot_outcome_name") == "Goal"


def _goal_team(event: dict[str, Any], team_names: list[str]) -> str | None:
    """Equipe creditada pelo gol, incluindo a semântica de gols contra StatsBomb."""
    event_type = _event_type(event)
    event_team = _team_name(event)
    if _is_goal(event):
        return event_team
    if event_type == "Own Goal For":
        return event_team
    if event_type == "Own Goal Against" and event_team:
        opponents = [team for team in team_names if team != event_team]
        return opponents[0] if len(opponents) == 1 else None
    return None


def _assist_flag(event: dict[str, Any]) -> bool:
    return bool(_nested(event, "pass", "goal_assist", event.get("pass_goal_assist", False)))


def _card_name(event: dict[str, Any]) -> str | None:
    for root in ("foul_committed", "bad_behaviour"):
        card = _nested(event, root, "card")
        card_name = _name(card)
        if card_name:
            return card_name
    # Algumas versões exportam diretamente a coluna achatada.
    for key in (
        "foul_committed_card_name",
        "bad_behaviour_card_name",
        "card_name",
    ):
        if event.get(key):
            return str(event[key])
    return _name(event.get("card"))


def _is_tackle(event: dict[str, Any]) -> bool:
    event_type = _event_type(event)
    duel_type = _name(_nested(event, "duel", "type")) or _name(event.get("duel_type"))
    return (event_type == "Duel" and duel_type == "Tackle") or event_type == "Tackle"


def _iter_lineup_players(lineups: Any) -> Iterable[tuple[str | None, dict[str, Any]]]:
    if not isinstance(lineups, dict):
        return
    for team_key, team_data in lineups.items():
        team_name = team_data.get("team_name") if isinstance(team_data, dict) else None
        team_name = team_name or str(team_key)
        if isinstance(team_data, dict):
            players = team_data.get("lineup", [])
        elif isinstance(team_data, list):
            players = team_data
        else:
            players = []
        for player in players or []:
            if isinstance(player, dict):
                yield team_name, player


def _clock_to_seconds(value: Any) -> float | None:
    """Converte relógios StatsBomb como HH:MM:SS.mmm em segundos."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    try:
        parts = text.split(":")
        if len(parts) == 3:
            hours, minutes, seconds = parts
            return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
        if len(parts) == 2:
            minutes, seconds = parts
            return int(minutes) * 60 + float(seconds)
        return float(text)
    except (TypeError, ValueError):
        return None


def _lineup_minutes(match_data: dict[str, Any], player_name: str) -> float | None:
    target = player_name.casefold()
    for _team, player in _iter_lineup_players(match_data.get("lineups", {})):
        candidate = _name(player.get("player")) or player.get("player_name")
        if not candidate or candidate.casefold() != target:
            continue
        positions = player.get("positions") or []
        durations: list[float] = []
        for position in positions:
            if not isinstance(position, dict):
                continue
            start = _clock_to_seconds(position.get("from"))
            end = _clock_to_seconds(position.get("to"))
            if start is not None and end is not None and end >= start:
                durations.append((end - start) / 60.0)
        if durations:
            return round(sum(durations), 1)
    return None


def _fallback_event_minutes(events: list[dict[str, Any]], player_name: str) -> float | None:
    """Estimativa conservadora: intervalo entre primeiro e último evento do atleta."""
    times: list[float] = []
    for event in events:
        if (_player_name(event) or "").casefold() != player_name.casefold():
            continue
        minute = _minute(event)
        if minute is not None:
            times.append(minute + _second(event) / 60.0)
    if len(times) >= 2:
        return round(max(times) - min(times), 1)
    # Um único evento não permite estimar a duração de participação.
    return None


def list_players(match_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Lista jogadores identificados em eventos e escalações."""
    players: dict[str, dict[str, Any]] = {}
    for team, player in _iter_lineup_players(match_data.get("lineups", {})):
        name = _name(player.get("player")) or player.get("player_name")
        if name:
            pid = player.get("player_id")
            players[str(pid or name)] = {"player_id": pid, "player_name": name, "team": team}
    for event in match_data.get("events", []):
        name = _player_name(event)
        if not name:
            continue
        player_id = event.get("player_id")
        key = str(player_id or name)
        players.setdefault(key, {
            "player_id": player_id,
            "player_name": name,
            "team": _team_name(event),
        })
        if not players[key].get("team"):
            players[key]["team"] = _team_name(event)
    return sorted(players.values(), key=lambda row: ((row.get("team") or ""), row["player_name"]))


def player_profile(
    match_data: dict[str, Any], player_name: str, period: int | None = None
) -> dict[str, Any]:
    """Calcula um perfil de jogador; `period=1` restringe as ações ao 1º tempo."""
    if not player_name or not player_name.strip():
        raise ValueError("Informe o nome do jogador.")
    all_events = match_data.get("events", [])
    matching_all = [
        event for event in all_events
        if (_player_name(event) or "").casefold() == player_name.casefold()
    ]
    if not matching_all:
        # Aceita correspondência sem diferenciar maiúsculas/minúsculas.
        available = [p["player_name"] for p in list_players(match_data)]
        suggestion = next((n for n in available if n.casefold() == player_name.casefold()), None)
        if suggestion:
            player_name = suggestion
            matching_all = [e for e in all_events if (_player_name(e) or "").casefold() == player_name.casefold()]
        else:
            raise LookupError(f"Jogador '{player_name}' não encontrado nesta partida.")

    events = [e for e in matching_all if period is None or _period(e) == period]
    types = Counter(_event_type(event) for event in events)
    goals = sum(_is_goal(event) for event in events)
    assists = sum(_assist_flag(event) for event in events)
    cards = [_card_name(event) for event in events if _card_name(event)]
    tackles = sum(_is_tackle(event) for event in events)
    interceptions = sum(_event_type(event) == "Interception" for event in events)
    shots = types.get("Shot", 0)
    passes = types.get("Pass", 0)

    team_counts = Counter(_team_name(event) for event in matching_all if _team_name(event))
    team = team_counts.most_common(1)[0][0] if team_counts else None
    if team is None:
        for lineup_team, lineup_player in _iter_lineup_players(match_data.get("lineups", {})):
            lineup_name = _name(lineup_player.get("player")) or lineup_player.get("player_name")
            if lineup_name and lineup_name.casefold() == player_name.casefold():
                team = lineup_team
                break
    minutes = _lineup_minutes(match_data, player_name)
    minutes_source = "lineup_positions" if minutes is not None else "event_interval_estimate"
    if minutes is None:
        minutes = _fallback_event_minutes(all_events, player_name)
    if minutes is None:
        minutes_source = "unavailable"

    return {
        "player_name": player_name,
        "team": team,
        "period_filter": period,
        "stats": {
            "passes": passes,
            "shots": shots,
            "goals": goals,
            "assists": assists,
            "tackles": tackles,
            "interceptions": interceptions,
            "yellow_cards": sum(("Yellow" in card) or ("Second Yellow" in card) for card in cards),
            "red_cards": sum(("Red" in card) or ("Second Yellow" in card) for card in cards),
            "minutes_played": minutes,
            "minutes_source": minutes_source,
        },
    }


def key_events(match_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Extrai gols, assistências, cartões e substituições relevantes."""
    result: list[dict[str, Any]] = []
    for event in match_data.get("events", []):
        event_type = _event_type(event)
        player = _player_name(event)
        team = _team_name(event)
        minute = _minute(event)
        second = _second(event)
        period = _period(event)
        kind: str | None = None
        detail = ""

        if _is_goal(event):
            kind = "Gol"
            detail = "gol"
        elif event_type in ("Own Goal Against", "Own Goal For"):
            kind = "Gol contra"
            detail = "gol contra"
        elif event_type == "Pass" and _assist_flag(event):
            kind = "Assistência"
            detail = "assistência para gol"
        elif _card_name(event):
            kind = "Cartão"
            detail = _card_name(event) or "cartão"
        elif event_type == "Substitution":
            kind = "Substituição"
            replacement = _nested(event, "substitution", "replacement")
            replacement_name = _name(replacement)
            detail = f"saiu; entrou {replacement_name}" if replacement_name else "substituição"

        if kind:
            result.append({
                "minute": minute,
                "second": second,
                "period": period,
                "event": kind,
                "player": player,
                "team": team,
                "description": f"{player or 'Jogador não identificado'} — {detail}",
            })

    return sorted(result, key=lambda row: (row["period"] or 0, row["minute"] or 0, row["second"]))


def match_overview(match_data: dict[str, Any]) -> dict[str, Any]:
    """Produz placar, times, eventos principais e contagens por tipo."""
    team_names: list[str] = []
    for event in match_data.get("events", []):
        team = _team_name(event)
        if team and team not in team_names:
            team_names.append(team)
    # A escalação pode identificar uma equipe mesmo que ela não tenha ações
    # de bola registradas no fluxo de eventos consultado.
    lineups = match_data.get("lineups", {})
    if isinstance(lineups, dict):
        for team_key, team_data in lineups.items():
            team = team_data.get("team_name") if isinstance(team_data, dict) else None
            team = team or str(team_key)
            if team and team not in team_names:
                team_names.append(team)
    scores = {team: 0 for team in team_names}
    for event in match_data.get("events", []):
        team = _goal_team(event, team_names)
        if team:
            scores[team] = scores.get(team, 0) + 1
    if len(scores) < 2:
        # Garante estrutura previsível mesmo quando a amostra é parcial.
        scores.setdefault("Time não identificado", 0)
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    if len(ordered) >= 2 and ordered[0][1] != ordered[1][1]:
        winner = ordered[0][0]
    else:
        winner = None
    event_counts = Counter(_event_type(event) for event in match_data.get("events", []))
    return {
        "match_id": match_data.get("match_id"),
        "teams": team_names,
        "score": scores,
        "winner": winner,
        "key_events": key_events(match_data),
        "event_counts": dict(event_counts),
        "total_events": len(match_data.get("events", [])),
    }


def compare_players(match_data: dict[str, Any], player_a: str, player_b: str) -> dict[str, Any]:
    """Compara os indicadores básicos de dois jogadores na mesma partida."""
    a = player_profile(match_data, player_a)
    b = player_profile(match_data, player_b)
    metrics = ("passes", "shots", "goals", "assists", "tackles", "interceptions", "minutes_played")
    comparison = {}
    for metric in metrics:
        av = a["stats"].get(metric)
        bv = b["stats"].get(metric)
        if isinstance(av, (int, float)) and isinstance(bv, (int, float)):
            leader = a["player_name"] if av > bv else b["player_name"] if bv > av else "Empate"
            comparison[metric] = {a["player_name"]: av, b["player_name"]: bv, "leader": leader}
    return {"player_a": a, "player_b": b, "comparison": comparison}


def top_player_for_metric(
    match_data: dict[str, Any], metric: str, period: int | None = None
) -> dict[str, Any] | None:
    """Retorna o jogador com maior volume em passes, finalizações ou desarmes."""
    metric_map = {
        "passes": "passes",
        "pass": "passes",
        "finalizacoes": "shots",
        "finalizações": "shots",
        "shots": "shots",
        "desarmes": "tackles",
        "tackles": "tackles",
    }
    normalized = metric.casefold().strip()
    stat_key = metric_map.get(normalized)
    if not stat_key:
        raise ValueError("Métrica não reconhecida. Use passes, finalizações ou desarmes.")
    profiles = []
    for player in list_players(match_data):
        try:
            profile = player_profile(match_data, player["player_name"], period=period)
            profiles.append(profile)
        except LookupError:
            continue
    if not profiles:
        return None
    best = max(profiles, key=lambda item: item["stats"].get(stat_key, 0))
    if best["stats"].get(stat_key, 0) <= 0:
        return None
    return {
        "metric": stat_key,
        "period": period,
        "player_name": best["player_name"],
        "team": best["team"],
        "value": best["stats"].get(stat_key, 0),
    }

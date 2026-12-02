from app.core.analytics import (
    compare_players,
    key_events,
    match_overview,
    player_profile,
    top_player_for_metric,
)


def make_match_data():
    def ev(event_id, event_type, team, player=None, minute=1, period=1, **kwargs):
        row = {
            "id": event_id,
            "type": {"name": event_type},
            "team": {"name": team},
            "minute": minute,
            "second": 0,
            "period": period,
        }
        if player:
            row["player"] = {"name": player}
        row.update(kwargs)
        return row

    events = [
        ev("1", "Pass", "Azul FC", "Ana", minute=3, **{"pass": {"goal_assist": True}}),
        ev("2", "Pass", "Azul FC", "Ana", minute=5, **{"pass": {}}),
        ev("3", "Pass", "Azul FC", "Ana", minute=10, **{"pass": {}}),
        ev("4", "Shot", "Azul FC", "Bia", minute=11, **{"shot": {"outcome": {"name": "Goal"}}}),
        ev("5", "Shot", "Vermelho FC", "Caio", minute=24, **{"shot": {"outcome": {"name": "Saved"}}}),
        ev("6", "Duel", "Vermelho FC", "Caio", minute=30, **{"duel": {"type": {"name": "Tackle"}}}),
        ev("7", "Foul Committed", "Vermelho FC", "Caio", minute=40,
           **{"foul_committed": {"card": {"name": "Yellow Card"}}}),
    ]
    lineups = {
        "Azul FC": {
            "team_name": "Azul FC",
            "lineup": [{
                "player_id": 10,
                "player": {"id": 10, "name": "Ana"},
                "positions": [{"from": "00:00:00.000", "to": "01:30:00.000"}],
            }],
        }
    }
    return {"match_id": 123, "events": events, "lineups": lineups}


def test_match_overview_counts_goal_and_key_events():
    overview = match_overview(make_match_data())
    assert overview["score"]["Azul FC"] == 1
    assert overview["score"]["Vermelho FC"] == 0
    assert overview["winner"] == "Azul FC"
    assert {item["event"] for item in overview["key_events"]} == {"Gol", "Assistência", "Cartão"}


def test_player_profile_calculates_event_stats_and_lineup_minutes():
    profile = player_profile(make_match_data(), "Ana")
    assert profile["stats"]["passes"] == 3
    assert profile["stats"]["assists"] == 1
    assert profile["stats"]["minutes_played"] == 90.0
    assert profile["stats"]["minutes_source"] == "lineup_positions"


def test_defensive_stats_and_leader():
    data = make_match_data()
    caio = player_profile(data, "Caio")
    assert caio["stats"]["tackles"] == 1
    assert caio["stats"]["yellow_cards"] == 1
    leader = top_player_for_metric(data, "passes")
    assert leader["player_name"] == "Ana"
    assert leader["value"] == 3


def test_compare_players_has_comparable_metrics():
    result = compare_players(make_match_data(), "Ana", "Caio")
    assert result["comparison"]["passes"]["leader"] == "Ana"


def test_key_events_are_chronological():
    events = key_events(make_match_data())
    assert [event["minute"] for event in events] == [3, 11, 40]


def test_lineup_player_without_event_has_zero_stats_and_team():
    data = make_match_data()
    data["lineups"]["Azul FC"]["lineup"].append({
        "player_id": 11,
        "player_name": "Goleiro Reserva",
        "positions": [],
    })
    profile = player_profile(data, "Goleiro Reserva")
    assert profile["team"] == "Azul FC"
    assert profile["stats"]["passes"] == 0
    assert profile["stats"]["minutes_played"] is None


def test_single_event_does_not_claim_zero_minutes():
    data = {
        "match_id": 456,
        "events": [
            {
                "id": "one",
                "type": {"name": "Pass"},
                "team": {"name": "Azul FC"},
                "player": {"name": "Jogador Isolado"},
                "minute": 12,
                "second": 10,
                "period": 1,
            }
        ],
        "lineups": {},
    }
    profile = player_profile(data, "Jogador Isolado")
    assert profile["stats"]["minutes_played"] is None
    assert profile["stats"]["minutes_source"] == "unavailable"


def test_agent_event_query_can_filter_first_half():
    from app.agents.react_agent import _event_rows_for_query

    data = make_match_data()
    rows = _event_rows_for_query(data, "passes no primeiro tempo")
    assert len(rows) == 3
    assert {row["period"] for row in rows} == {1}


def test_score_includes_statsbomb_own_goal_event_semantics():
    data = {
        "match_id": 789,
        "events": [
            {
                "id": "og-against",
                "type": {"name": "Own Goal Against"},
                "team": {"name": "Azul FC"},
                "player": {"name": "Defensor Azul"},
                "minute": 25,
                "period": 1,
            },
            {
                "id": "og-for",
                "type": {"name": "Own Goal For"},
                "team": {"name": "Azul FC"},
                "player": {"name": "Atacante Azul"},
                "minute": 60,
                "period": 2,
            },
        ],
        "lineups": {"Vermelho FC": {"team_name": "Vermelho FC", "lineup": []}},
    }
    overview = match_overview(data)
    assert overview["score"] == {"Azul FC": 1, "Vermelho FC": 1}
    assert [item["event"] for item in overview["key_events"]] == ["Gol contra", "Gol contra"]

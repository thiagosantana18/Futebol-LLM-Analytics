import pytest

from app.data.statsbomb_client import StatsBombDataError, _normalize_events


def test_normalize_events_converts_statsbombpy_dict_to_list():
    first = {"id": "event-1", "type": {"name": "Pass"}}
    second = {"id": "event-2", "type": {"name": "Shot"}}

    result = _normalize_events({"event-1": first, "event-2": second})

    assert result == [first, second]
    assert len(result) == 2


def test_normalize_events_keeps_list_compatible():
    events = [{"id": "event-1"}]
    assert _normalize_events(events) == events


def test_normalize_events_accepts_empty_dict_as_empty_collection():
    assert _normalize_events({}) == []


def test_normalize_events_rejects_unexpected_type():
    with pytest.raises(StatsBombDataError, match="Formato inesperado"):
        _normalize_events("not events")


def test_normalize_events_rejects_non_dict_event_values():
    with pytest.raises(StatsBombDataError, match="formato inválido"):
        _normalize_events({"event-1": "not an event"})


def test_fetch_cached_uses_statsbombpy_dict_format_and_normalizes_events(monkeypatch):
    import sys
    from types import ModuleType, SimpleNamespace

    from app.data.statsbomb_client import _fetch_cached

    raw_event = {"id": "event-1", "type": {"name": "Pass"}}
    calls = {}

    def fake_events(**kwargs):
        calls["events"] = kwargs
        return {"event-1": raw_event}

    def fake_lineups(**kwargs):
        calls["lineups"] = kwargs
        return {"home-team": {"team_name": "Home FC", "lineup": []}}

    fake_statsbombpy = ModuleType("statsbombpy")
    fake_statsbombpy.sb = SimpleNamespace(events=fake_events, lineups=fake_lineups)
    monkeypatch.setitem(sys.modules, "statsbombpy", fake_statsbombpy)
    _fetch_cached.cache_clear()

    result = _fetch_cached(987654321)

    assert result["events"] == [raw_event]
    assert result["lineups"]["home-team"]["team_name"] == "Home FC"
    assert calls["events"]["fmt"] == "dict"
    assert calls["lineups"]["fmt"] == "dict"
    _fetch_cached.cache_clear()

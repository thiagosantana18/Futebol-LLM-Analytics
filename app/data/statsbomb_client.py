"""Acesso à camada pública do StatsBomb Open Data via StatsBombPy."""
from copy import deepcopy
from functools import lru_cache
from typing import Any


class StatsBombDataError(RuntimeError):
    """Falha ao consultar ou interpretar dados de uma partida."""


def _normalize_events(raw_events: Any) -> list[dict[str, Any]]:
    """Converte a resposta bruta do StatsBombPy em uma lista de eventos.

    Com ``fmt="dict"``, StatsBombPy devolve um dicionário indexado pelo UUID
    do evento (e não uma lista). Aceitamos também listas para compatibilidade
    com respostas/mocks de versões diferentes.
    """
    if isinstance(raw_events, dict):
        events = list(raw_events.values())
    elif isinstance(raw_events, list):
        events = raw_events
    else:
        raise StatsBombDataError(
            "Formato inesperado retornado pelo StatsBombPy para os eventos: "
            f"{type(raw_events).__name__}. Esperado dict ou list."
        )

    if not all(isinstance(event, dict) for event in events):
        raise StatsBombDataError(
            "A resposta do StatsBomb contém registros de eventos em formato inválido."
        )
    return events


@lru_cache(maxsize=16)
def _fetch_cached(match_id: int) -> dict[str, Any]:
    """Busca eventos e escalações brutos via StatsBombPy, sem achatar campos."""
    # Importação sob demanda: /health e cálculos simulados não dependem
    # de carregar a biblioteca de integração durante a inicialização.
    try:
        from statsbombpy import sb
    except ImportError as exc:
        raise StatsBombDataError(
            "StatsBombPy não está instalado. Execute: pip install -r requirements.txt"
        ) from exc

    try:
        # StatsBombPy usa fmt="dict" para entregar os dados brutos. Nesse
        # formato, events é um dicionário {event_uuid: evento}, não uma lista.
        raw_events = sb.events(match_id=match_id, fmt="dict", flatten_attrs=False)
        lineups = sb.lineups(match_id=match_id, fmt="dict")
    except Exception as exc:  # erro de rede, ID inexistente ou resposta inesperada
        raise StatsBombDataError(
            f"Não foi possível obter a partida {match_id} no StatsBomb Open Data. "
            "Verifique o ID e a conexão com a internet."
        ) from exc

    events = _normalize_events(raw_events)
    if not events:
        raise StatsBombDataError(
            f"A partida {match_id} existe, mas a consulta não retornou eventos. "
            "Confirme se o ID possui dados de eventos no StatsBomb Open Data."
        )
    if not isinstance(lineups, dict):
        lineups = {}

    return {
        "match_id": int(match_id),
        "events": events,
        "lineups": lineups,
        "source": "StatsBomb Open Data via StatsBombPy",
    }


def get_raw_match_data(match_id: int) -> dict[str, Any]:
    """Retorna os dados brutos de uma partida (eventos e escalações).

    Exemplo:
        raw = get_raw_match_data(3857271)
        print(len(raw["events"]))

    A função retorna uma cópia para impedir que consumidores alterem o cache.
    """
    if isinstance(match_id, bool):
        raise ValueError("match_id deve ser um inteiro positivo.")
    try:
        normalized_id = int(match_id)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("match_id deve ser um inteiro positivo.") from exc
    if normalized_id < 1 or str(normalized_id) != str(match_id).strip():
        raise ValueError("match_id deve ser um inteiro positivo, sem casas decimais.")
    return deepcopy(_fetch_cached(normalized_id))


def clear_match_cache() -> None:
    """Limpa o cache local da integração StatsBombPy."""
    _fetch_cached.cache_clear()

"""Casos de uso compartilhados pela API FastAPI e pela interface Streamlit."""
import json
from typing import Any

from app.core.analytics import match_overview, player_profile
from app.core.local_llm import generate_text
from app.data.statsbomb_client import get_raw_match_data

STYLE_GUIDANCE = {
    "formal": "Formal: linguagem jornalística sóbria, técnica e objetiva; frases diretas.",
    "humoristico": "Humorístico: linguagem leve e criativa, sem ofensas, sem inventar fatos e sem exagerar acontecimentos.",
    "tecnico": "Técnico: destaque contexto tático, sequência dos eventos e indicadores quantitativos, sem inferir o que os dados não mostram.",
}


def load_match(match_id: int) -> dict[str, Any]:
    return get_raw_match_data(match_id)


def summarize_match(match_id: int, match_data: dict[str, Any] | None = None) -> dict[str, Any]:
    data = match_data or load_match(match_id)
    overview = match_overview(data)
    prompt = (
        "Escreva uma síntese da partida em português do Brasil, em um ou dois parágrafos. "
        "Informe o placar somente com base no objeto fornecido. Destaque gols, assistências "
        "e cartões relevantes. Não invente nomes, estatísticas, contexto ou fatos. Se um dado "
        "não estiver disponível, omita-o. Diferencie ausência de registro de ausência do fato.\n\n"
        f"DADOS DA PARTIDA:\n{json.dumps(overview, ensure_ascii=False, default=str)}"
    )
    summary = generate_text(
        prompt,
        system_prompt="Você é um jornalista esportivo cuidadoso. Use apenas os dados apresentados.",
        max_new_tokens=220,
    )
    return {**overview, "summary": summary}


def build_player_profile(
    match_id: int,
    player_name: str,
    match_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    data = match_data or load_match(match_id)
    profile = player_profile(data, player_name)
    prompt = (
        "Escreva uma análise curta do desempenho do jogador, em português do Brasil. "
        "Interprete apenas os indicadores fornecidos, sem classificar o jogador como bom ou ruim "
        "sem evidência. Explique que minutos estimados por intervalo de eventos são aproximações.\n\n"
        f"PERFIL:\n{json.dumps(profile, ensure_ascii=False, default=str)}"
    )
    analysis = generate_text(prompt, max_new_tokens=150)
    return {"match_id": match_id, **profile, "analysis": analysis}


def narrate_match(
    match_id: int,
    style: str = "formal",
    match_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    normalized_style = style.casefold().strip()
    if normalized_style not in STYLE_GUIDANCE:
        raise ValueError("Estilo inválido. Escolha formal, humoristico ou tecnico.")
    data = match_data or load_match(match_id)
    overview = match_overview(data)
    prompt = (
        f"Produza uma narração da partida no estilo solicitado. {STYLE_GUIDANCE[normalized_style]} "
        "Organize os acontecimentos em ordem cronológica. Não invente jogadas, emoções, "
        "autores de gols ou estatísticas. Use somente os eventos e o placar abaixo.\n\n"
        f"DADOS:\n{json.dumps(overview, ensure_ascii=False, default=str)}"
    )
    narration = generate_text(
        prompt,
        system_prompt="Você é narrador esportivo. Narre em português do Brasil e respeite os dados.",
        max_new_tokens=280,
        temperature=0.55 if normalized_style == "humoristico" else 0.3,
    )
    return {"match_id": match_id, "style": normalized_style, "narration": narration}

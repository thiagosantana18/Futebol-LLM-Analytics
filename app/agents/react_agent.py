"""Agente ReAct para perguntas sobre os dados já carregados da partida."""
from __future__ import annotations

import json
import re
from typing import Any

from app.core.analytics import (
    _card_name,
    _event_type,
    _is_goal,
    _minute,
    _player_name,
    _period,
    _assist_flag,
    compare_players,
    key_events,
    player_profile,
    top_player_for_metric,
)


def _event_rows_for_query(match_data: dict[str, Any], query: str) -> list[dict[str, Any]]:
    q = query.casefold()
    events = match_data.get("events", [])
    if any(term in q for term in ("gol", "gols", "marcou")):
        selected = [
            event for event in events
            if _is_goal(event) or _event_type(event) in ("Own Goal Against", "Own Goal For")
        ]
    elif "cart" in q:
        selected = [event for event in events if _card_name(event)]
    elif "assist" in q:
        selected = [event for event in events if _event_type(event) == "Pass" and _assist_flag(event)]
    elif "passe" in q or "passes" in q:
        selected = [event for event in events if _event_type(event) == "Pass"]
    elif "finaliza" in q or "chute" in q:
        selected = [event for event in events if _event_type(event) == "Shot"]
    else:
        return key_events(match_data)[:30]

    if any(term in q for term in ("primeiro tempo", "1º tempo", "primeira etapa")):
        selected = [event for event in selected if _period(event) == 1]
    elif any(term in q for term in ("segundo tempo", "2º tempo", "segunda etapa")):
        selected = [event for event in selected if _period(event) == 2]

    output = []
    for event in selected[:50]:
        output.append({
            "minute": _minute(event),
            "period": _period(event),
            "event_type": _event_type(event),
            "player": _player_name(event),
            "team": (
                event.get("team", {}).get("name")
                if isinstance(event.get("team"), dict)
                else event.get("team_name")
            ),
            "card": _card_name(event),
        })
    return output


def _split_two_names(value: str) -> tuple[str, str] | None:
    parts = re.split(r"\s+(?:vs\.?|versus|x)\s+|\s*;\s*|\s*,\s*", value, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2 and all(part.strip() for part in parts):
        return parts[0].strip(), parts[1].strip()
    return None


def build_react_agent(match_data: dict[str, Any]) -> Any:
    """Cria AgentExecutor ReAct com ferramentas limitadas à partida atual."""
    try:
        from langchain_classic.agents import AgentExecutor, create_react_agent
        from langchain_core.prompts import PromptTemplate
        from langchain_core.tools import Tool
    except ImportError as exc:
        raise RuntimeError(
            "Dependências LangChain ausentes. Instale requirements.txt para usar o agente."
        ) from exc

    from app.core.local_llm import get_langchain_llm

    def consultar_eventos(query: str) -> str:
        rows = _event_rows_for_query(match_data, query)
        if not rows:
            return "Nenhum evento encontrado para esse filtro."
        return json.dumps(rows, ensure_ascii=False, default=str)

    def comparar_jogadores(value: str) -> str:
        names = _split_two_names(value)
        if not names:
            return "Informe dois nomes no formato 'Jogador A; Jogador B'."
        try:
            result = compare_players(match_data, names[0], names[1])
            return json.dumps(result, ensure_ascii=False, default=str)
        except (LookupError, ValueError) as exc:
            return f"Não foi possível comparar os jogadores: {exc}"

    def lideres_da_partida(query: str) -> str:
        q = query.casefold()
        if any(term in q for term in ("finaliza", "chute", "shot")):
            metric = "finalizações"
        elif any(term in q for term in ("desarme", "tackle")):
            metric = "desarmes"
        else:
            metric = "passes"
        period = 1 if any(term in q for term in ("primeiro tempo", "1º tempo", "primeira etapa")) else None
        if period is None and any(term in q for term in ("segundo tempo", "2º tempo", "segunda etapa")):
            period = 2
        result = top_player_for_metric(match_data, metric, period=period)
        return json.dumps(result, ensure_ascii=False, default=str)

    def perfil_de_jogador(name: str) -> str:
        try:
            return json.dumps(player_profile(match_data, name), ensure_ascii=False, default=str)
        except (LookupError, ValueError) as exc:
            return str(exc)

    tools = [
        Tool(
            name="consultar_eventos",
            func=consultar_eventos,
            description=(
                "Consulta eventos de uma partida. Entrada em português com filtro como gols, "
                "cartões, assistências, passes ou finalizações. Retorna minuto, jogador, equipe e tipo."
            ),
        ),
        Tool(
            name="comparar_jogadores",
            func=comparar_jogadores,
            description=(
                "Compara estatísticas de dois jogadores da partida. Entrada obrigatória no formato "
                "'Nome do jogador A; Nome do jogador B'."
            ),
        ),
        Tool(
            name="lideres_da_partida",
            func=lideres_da_partida,
            description=(
                "Identifica quem lidera em passes, finalizações ou desarmes. Inclua 'primeiro tempo' "
                "na entrada para limitar ao período 1; inclua 'segundo tempo' para período 2."
            ),
        ),
        Tool(
            name="perfil_de_jogador",
            func=perfil_de_jogador,
            description="Retorna os números de um jogador. Entrada: nome completo do jogador.",
        ),
    ]

    template = """Você é um assistente de análise de futebol. Responda em português do Brasil.
Use as ferramentas para consultar os dados. Não invente estatísticas nem nomes.
Quando a pergunta exigir uma comparação ou um líder, consulte a ferramenta adequada.
Se não houver evidência suficiente, diga isso com clareza.

Você tem acesso às seguintes ferramentas:
{tools}

Use exatamente este formato:
Question: pergunta do usuário
Thought: breve decisão sobre a consulta
Action: uma das ferramentas [{tool_names}]
Action Input: entrada para a ferramenta
Observation: resultado da ferramenta
... (repita se necessário)
Thought: já tenho os dados
Final Answer: resposta objetiva, explicando a métrica e o período considerados

Question: {input}
{agent_scratchpad}"""
    prompt = PromptTemplate.from_template(template)
    agent = create_react_agent(
        llm=get_langchain_llm(),
        tools=tools,
        prompt=prompt,
        stop_sequence=False,
    )
    return AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=False,
        handle_parsing_errors=True,
        max_iterations=4,
        return_intermediate_steps=False,
    )


def ask_match_agent(match_data: dict[str, Any], question: str) -> str:
    if not question or not question.strip():
        raise ValueError("Digite uma pergunta para o agente.")
    executor = build_react_agent(match_data)
    response = executor.invoke({"input": question.strip()})
    return str(response.get("output", "Não foi possível responder à pergunta.")).strip()

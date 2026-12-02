"""Interface Streamlit para explorar uma partida StatsBomb."""
from __future__ import annotations

import sys
from pathlib import Path

# Garante que a raiz do projeto esteja no caminho de importação mesmo quando
# o Streamlit for iniciado a partir de outro diretório no Windows.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import plotly.express as px
import streamlit as st

from app.agents.react_agent import ask_match_agent
from app.core.analytics import (
    _assist_flag,
    _card_name,
    _event_type,
    _is_goal,
    _is_tackle,
    _minute,
    _period,
    _player_name,
    _team_name,
    list_players,
    match_overview,
    player_profile,
)
from app.data.statsbomb_client import StatsBombDataError, get_raw_match_data
from app.services.football_service import narrate_match, summarize_match


st.set_page_config(page_title="Futebol Analytics", page_icon="⚽", layout="wide")
st.title("⚽ Futebol Analytics com LLM local")
st.caption("Explore eventos e estatísticas StatsBomb, gere análises e consulte um agente ReAct.")


@st.cache_data(ttl=3600, show_spinner="Consultando StatsBomb Open Data...")
def load_match_cached(match_id: int) -> dict:
    return get_raw_match_data(match_id)


def event_table(match_data: dict) -> pd.DataFrame:
    rows = []
    for event in match_data.get("events", []):
        kind = _event_type(event)
        if _is_goal(event):
            label = "Gol"
        elif kind in ("Own Goal Against", "Own Goal For"):
            label = "Gol contra"
        elif kind == "Pass" and _assist_flag(event):
            label = "Assistência"
        elif _card_name(event):
            label = "Cartão"
        elif kind == "Substitution":
            label = "Substituição"
        elif kind == "Shot":
            label = "Finalização"
        elif kind == "Pass":
            label = "Passe"
        elif _is_tackle(event):
            label = "Desarme"
        else:
            label = kind or "Outro"
        rows.append({
            "Minuto": _minute(event),
            "Tempo": _period(event),
            "Evento": label,
            "Tipo StatsBomb": kind,
            "Jogador": _player_name(event),
            "Equipe": _team_name(event),
            "Cartão": _card_name(event),
        })
    return pd.DataFrame(rows)


with st.sidebar:
    st.header("Selecionar partida")
    match_id = st.number_input("ID da partida (StatsBomb)", min_value=1, value=3857271, step=1)
    load_clicked = st.button("Carregar partida", type="primary", use_container_width=True)
    st.divider()
    st.caption("A primeira consulta precisa de conexão com a internet. O modelo local é baixado no primeiro uso.")

if load_clicked:
    try:
        st.session_state["match_data"] = load_match_cached(int(match_id))
        st.session_state["active_match_id"] = int(match_id)
        st.success(f"Partida {match_id} carregada.")
    except (StatsBombDataError, ValueError) as exc:
        st.error(str(exc))
    except Exception as exc:
        st.error(f"Falha ao carregar a partida: {exc}")

match_data = st.session_state.get("match_data")
active_match_id = st.session_state.get("active_match_id")
if not match_data:
    st.info("Informe um ID do StatsBomb e clique em **Carregar partida** para começar.")
    st.stop()

overview = match_overview(match_data)
score_items = list(overview["score"].items())
st.subheader(f"Partida {active_match_id}")
if len(score_items) >= 2:
    col_a, col_score, col_b = st.columns([2, 1, 2])
    col_a.metric("Equipe 1", score_items[0][0])
    col_score.metric("Placar", f"{score_items[0][1]} × {score_items[1][1]}")
    col_b.metric("Equipe 2", score_items[1][0])
else:
    st.write("Equipes identificadas:", ", ".join(overview["teams"]) or "Não identificadas")
st.caption(f"{overview['total_events']:,} eventos recebidos do StatsBomb Open Data")


tab_events, tab_players, tab_llm, tab_agent = st.tabs(
    ["Eventos", "Jogadores", "Resumo e narração", "Agente ReAct"]
)

with tab_events:
    st.subheader("Explorar eventos")
    events_df = event_table(match_data)
    if events_df.empty:
        st.warning("Não há eventos para exibir.")
    else:
        available = ["Todos"] + sorted(events_df["Evento"].dropna().unique().tolist())
        selected_event = st.selectbox("Filtrar por tipo de evento", available)
        filtered = events_df if selected_event == "Todos" else events_df[events_df["Evento"] == selected_event]
        period_filter = st.selectbox("Período", ["Todos", "1º tempo", "2º tempo", "Prorrogação"])
        if period_filter != "Todos":
            period_number = {"1º tempo": 1, "2º tempo": 2, "Prorrogação": 3}[period_filter]
            filtered = filtered[filtered["Tempo"] == period_number]
        st.dataframe(filtered, use_container_width=True, hide_index=True)

with tab_players:
    st.subheader("Estatísticas dos jogadores")
    players = list_players(match_data)
    player_names = sorted({player["player_name"] for player in players})
    if not player_names:
        st.warning("Não foi possível identificar jogadores nesta partida.")
    else:
        profiles = [player_profile(match_data, name) for name in player_names]
        summary_rows = []
        for profile in profiles:
            row = {"Jogador": profile["player_name"], "Equipe": profile["team"]}
            row.update({k: v for k, v in profile["stats"].items() if k != "minutes_source"})
            summary_rows.append(row)
        players_df = pd.DataFrame(summary_rows)
        st.dataframe(players_df, use_container_width=True, hide_index=True)

        metric_cols = ["passes", "shots", "tackles"]
        metric_labels = {"passes": "Passes", "shots": "Finalizações", "tackles": "Desarmes"}
        chart_metric = st.selectbox("Indicador do gráfico", metric_cols, format_func=lambda x: metric_labels[x])
        chart_df = players_df[["Jogador", chart_metric]].sort_values(chart_metric, ascending=False).head(15)
        fig = px.bar(chart_df, x="Jogador", y=chart_metric, title=f"Top 15 — {metric_labels[chart_metric]}")
        st.plotly_chart(fig, use_container_width=True)

        st.divider()
        st.markdown("#### Perfil individual")
        selected_player = st.selectbox("Jogador", player_names, key="profile_player")
        profile = player_profile(match_data, selected_player)
        stats = profile["stats"]
        cols = st.columns(5)
        for col, label, key in zip(
            cols,
            ["Passes", "Finalizações", "Desarmes", "Gols", "Assistências"],
            ["passes", "shots", "tackles", "goals", "assists"],
        ):
            col.metric(label, stats[key])
        minutes_text = "Não disponível" if stats["minutes_played"] is None else f"{stats['minutes_played']} min"
        st.write(f"**Equipe:** {profile['team'] or 'Não identificada'} · **Minutos:** {minutes_text}")
        if stats["minutes_source"] == "event_interval_estimate":
            st.caption("Minutos aproximados pelo intervalo entre eventos do jogador; não equivale a tempo oficial de jogo.")
        elif stats["minutes_source"] == "lineup_positions":
            st.caption("Minutos calculados a partir dos intervalos de posição presentes na escalação StatsBomb.")

        st.divider()
        st.markdown("#### Comparação direta")
        comp_a, comp_b = st.columns(2)
        first = comp_a.selectbox("Jogador A", player_names, index=0, key="compare_a")
        second_index = 1 if len(player_names) > 1 else 0
        second = comp_b.selectbox("Jogador B", player_names, index=second_index, key="compare_b")
        if first == second:
            st.info("Selecione dois jogadores diferentes para comparar.")
        else:
            a = player_profile(match_data, first)["stats"]
            b = player_profile(match_data, second)["stats"]
            comparison_df = pd.DataFrame({first: a, second: b})
            comparison_df = comparison_df.loc[["passes", "shots", "goals", "assists", "tackles", "interceptions"]]
            comparison_df.index = ["Passes", "Finalizações", "Gols", "Assistências", "Desarmes", "Interceptações"]
            st.dataframe(comparison_df, use_container_width=True)

with tab_llm:
    st.subheader("Resumo descritivo")
    if st.button("Gerar resumo da partida", key="summary_button"):
        try:
            with st.spinner("Gerando texto com o LLM local..."):
                result = summarize_match(active_match_id, match_data=match_data)
            st.session_state["match_summary"] = result["summary"]
        except Exception as exc:
            st.error(f"Não foi possível gerar o resumo: {exc}")
    if st.session_state.get("match_summary"):
        st.write(st.session_state["match_summary"])

    st.divider()
    st.subheader("Narração personalizada")
    style = st.selectbox(
        "Estilo",
        ["formal", "humoristico", "tecnico"],
        format_func=lambda value: {"formal": "Formal", "humoristico": "Humorístico", "tecnico": "Técnico"}[value],
    )
    if st.button("Gerar narração", key="narration_button"):
        try:
            with st.spinner("Preparando a narração com o LLM local..."):
                result = narrate_match(active_match_id, style=style, match_data=match_data)
            st.session_state["match_narration"] = result["narration"]
        except Exception as exc:
            st.error(f"Não foi possível gerar a narração: {exc}")
    if st.session_state.get("match_narration"):
        st.write(st.session_state["match_narration"])

with tab_agent:
    st.subheader("Pergunte sobre a partida")
    st.caption("Exemplos: Quem deu mais passes? Qual jogador teve mais finalizações no primeiro tempo? Compare Jogador A e Jogador B.")
    with st.form("agent_form"):
        question = st.text_input("Sua pergunta", placeholder="Quem teve mais finalizações no primeiro tempo?")
        submitted = st.form_submit_button("Consultar agente")
    if submitted:
        try:
            with st.spinner("O agente está consultando as ferramentas da partida..."):
                answer = ask_match_agent(match_data, question)
            st.session_state["agent_answer"] = answer
        except Exception as exc:
            st.error(f"Não foi possível consultar o agente: {exc}")
    if st.session_state.get("agent_answer"):
        st.markdown(st.session_state["agent_answer"])

st.divider()
st.caption("Fonte dos dados: StatsBomb Open Data. As métricas são calculadas a partir dos eventos públicos; consulte a documentação para limitações de interpretação.")

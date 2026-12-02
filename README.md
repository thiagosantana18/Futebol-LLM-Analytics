# Futebol Analytics com LLM local

Aplicação de análise de partidas de futebol baseada no **StatsBomb Open Data**, com duas formas independentes de uso:

1. **FastAPI + LLM:** API REST para gerar resumo de partida, perfil de jogador e narração personalizada.
2. **Streamlit + LangChain:** interface interativa para filtrar eventos, visualizar estatísticas, comparar atletas e consultar um agente ReAct com ferramentas.

As duas aplicações compartilham a integração StatsBombPy, os cálculos e o modelo local. O modelo padrão é `Qwen/Qwen2.5-0.5B-Instruct` (0,49 bilhão de parâmetros; licença Apache 2.0), executado localmente por Transformers. Não é utilizada API de inferência hospedada.

## 1. Funcionalidades

- Consulta de eventos e escalações por ID de partida com StatsBombPy.
- Resumo textual a partir de gols, assistências, cartões e placar calculado.
- Perfil de jogador com passes, finalizações, gols, assistências, desarmes, interceptações, cartões e minutos.
- Narração nos estilos `formal`, `humoristico` e `tecnico`.
- API FastAPI com validação Pydantic, consulta de elenco e comparação de jogadores.
- Interface Streamlit com filtros de eventos, gráficos, tabelas e comparação de dois jogadores.
- Agente LangChain ReAct com ferramentas para consulta de eventos, perfis, comparação e identificação de líderes estatísticos.

## 2. Requisitos

- Python 3.11 ou 3.12 (recomendado; Python 3.11+).
- Conexão com a internet na primeira consulta ao StatsBomb Open Data e no primeiro carregamento do modelo.
- Espaço em disco e memória suficientes para os pesos do modelo e o PyTorch. O Qwen de 0,5 bilhão de parâmetros é relativamente compacto, mas a inferência em CPU pode ser lenta.
- GPU NVIDIA é opcional. Por padrão, o projeto executa em CPU.

## 3. Estrutura do projeto

```text
futebol-llm-analytics/
├── app/
│   ├── agents/              # Agente ReAct e ferramentas
│   ├── api/                 # FastAPI e schemas Pydantic
│   ├── core/                # Configuração, métricas e LLM local
│   ├── data/                 # Cliente StatsBombPy
│   ├── services/             # Resumo, perfil e narração compartilhados
│   └── streamlit_app.py      # Interface interativa
├── docs/
│   ├── architecture.md
│   └── GITHUB.md
├── tests/                    # Testes unitários com fixtures simuladas
├── .env.example
├── .gitignore
├── README.md
└── requirements.txt
```

## 4. Instalação

### Windows (PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

### Linux ou macOS

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

**PyTorch:** a instalação padrão do `requirements.txt` instala PyTorch compatível com o ambiente resolvido pelo pip. Para configurações específicas de CPU, CUDA ou macOS, pode ser necessário escolher o comando de instalação apropriado na página oficial do PyTorch antes de executar os demais pacotes. Mantenha a versão compatível com a plataforma.

Edite o `.env` somente se desejar alterar o modelo ou o dispositivo:

```dotenv
MODEL_ID=Qwen/Qwen2.5-0.5B-Instruct
LLM_DEVICE=-1
LLM_MAX_NEW_TOKENS=220
LLM_TEMPERATURE=0.35
HF_LOCAL_FILES_ONLY=false
```

`LLM_DEVICE=-1` significa CPU; `LLM_DEVICE=0` seleciona a primeira GPU CUDA. Com `HF_LOCAL_FILES_ONLY=true`, o carregamento falha caso o modelo ainda não esteja no cache local. O modelo padrão é baixado do Hugging Face Hub no primeiro uso e depois reaproveitado do cache local.

## 5. Executar a aplicação

### FastAPI

Na raiz do projeto, com o ambiente virtual ativo:

```bash
uvicorn app.api.main:app --reload
```

A API estará em `http://127.0.0.1:8000`. A documentação interativa gerada pelo FastAPI estará em `http://127.0.0.1:8000/docs`.

Endpoints principais:

| Método | Endpoint | Entrada | Finalidade |
|---|---|---|---|
| `POST` | `/match_summary` | `{"match_id": 3857271}` | Resumo textual da partida |
| `POST` | `/player_profile` | `{"match_id": 3857271, "player_name": "Nome do jogador"}` | Perfil e análise do jogador |
| `POST` | `/players` | `{"match_id": 3857271}` | Lista de jogadores da partida |
| `POST` | `/player_compare` | `{"match_id": 3857271, "player_a": "Jogador A", "player_b": "Jogador B"}` | Comparação entre dois jogadores |
| `POST` | `/ask_match` | `{"match_id": 3857271, "question": "Quem deu mais passes?"}` | Perguntas com agente ReAct e ferramentas |
| `POST` | `/narration` | `{"match_id": 3857271, "style": "tecnico"}` | Narração personalizada |
| `POST` | `/match_events` | `{"match_id": 3857271}` | Eventos principais estruturados |
| `GET` | `/health` | — | Verificação da API, sem carregar o LLM |

Exemplo de chamada:

```bash
curl -X POST "http://127.0.0.1:8000/match_summary" \
  -H "Content-Type: application/json" \
  -d '{"match_id": 3857271}'
```

Exemplo de entrada de perfil:

```json
{
  "match_id": 3857271,
  "player_name": "Nome do jogador"
}
```

Exemplo ilustrativo de formato de saída (os números abaixo são apenas demonstração de estrutura, não resultados afirmados de uma partida):

```json
{
  "match_id": 3857271,
  "player_name": "Nome do jogador",
  "team": "Nome da equipe",
  "period_filter": null,
  "stats": {
    "passes": 42,
    "shots": 3,
    "goals": 1,
    "assists": 1,
    "tackles": 2,
    "interceptions": 1,
    "yellow_cards": 0,
    "red_cards": 0,
    "minutes_played": 90.0,
    "minutes_source": "lineup_positions"
  },
  "analysis": "Texto produzido localmente pelo modelo com base nos indicadores retornados."
}
```

### Streamlit

Em outro terminal, ainda na raiz e com o ambiente virtual ativo:

```bash
python -m streamlit run app/streamlit_app.py
```

A interface abre no navegador. Informe o ID de uma partida do conjunto StatsBomb Open Data e clique em **Carregar partida**. Depois, explore as abas de eventos, jogadores, resumo/narração e agente ReAct.

### Exemplo direto da função que retorna dados brutos

```python
from app.data.statsbomb_client import get_raw_match_data

raw = get_raw_match_data(3857271)

# IDs de teste disponíveis no FIFA World Cup 2022:
# 3857271 - Inglaterra x Irã
# 3857255 - Japão x Espanha
# 3857276 - Canadá x Marrocos
print(raw.keys())
print("Eventos:", len(raw["events"]))
print("Equipes na escalação:", list(raw["lineups"].keys()))
```

A função retorna `match_id`, `events` e `lineups` sem achatamento de atributos. Internamente, utiliza `fmt="dict"` do StatsBombPy e converte o dicionário indexado pelo UUID do evento em uma lista de registros para padronizar o processamento.

> O aviso `NoAuthWarning: credentials were not supplied. open data access only` é esperado ao utilizar o Open Data sem credenciais. Ele não impede o acesso às partidas públicas. Para testar a integração, use um dos IDs listados acima.

## 6. Exemplos de perguntas ao agente

- “Quem deu mais passes na partida?”
- “Qual jogador teve mais finalizações no primeiro tempo?”
- “Quem recebeu cartões?”
- “Compare Nome A; Nome B.”
- “Quais foram os gols e as assistências?”

O agente usa ferramentas que consultam os dados estruturados da partida carregada. A resposta depende dos eventos disponíveis para aquela partida.

## 7. Testes

```bash
pytest -q
```

Os testes usam dados simulados e não baixam eventos reais nem carregam o LLM. Para testar as integrações completas, execute a API ou o Streamlit com conexão à internet.

## 8. Limitações metodológicas

- O conjunto aberto do StatsBomb disponibiliza eventos, escalações e, para partidas selecionadas, dados 360. A disponibilidade varia por competição e temporada.
- Os números são calculados dos eventos públicos; eles não substituem estatísticas agregadas oficiais de endpoints autenticados.
- `Passes` conta eventos do tipo `Pass`; `Finalizações` conta `Shot`; o placar considera finalizações com resultado `Goal` e eventos `Own Goal For`/`Own Goal Against`; assistências dependem do sinalizador `goal_assist`.
- No perfil individual, `goals` conta gols de finalização (`Shot` com resultado `Goal`). Gols contra são destacados separadamente nos eventos para não atribuí-los automaticamente como gols marcados pelo atleta.
- `Desarmes` conta eventos `Duel` com subtipo `Tackle`. Não representa todas as ações defensivas.
- Minutos são calculados pelos intervalos de posição da escalação quando disponíveis. Na ausência desses intervalos, o sistema tenta estimar pelo primeiro e último evento do jogador, identificando o resultado como estimativa. Esse método pode subestimar o tempo efetivamente jogado.
- O LLM organiza os resultados em linguagem natural, mas pode cometer erros de redação ou interpretação. Confira os números na saída estruturada e nos eventos originais.

## 9. Fonte e atribuição

Dados: **StatsBomb Open Data**, consultados por meio da biblioteca StatsBombPy. Consulte o repositório e os termos de uso antes de publicar ou redistribuir análises. O projeto StatsBomb Open Data solicita atribuição explícita à StatsBomb e uso de seu logotipo em pesquisas, análises ou insights publicados/compartilhados, conforme os termos do repositório.

- [StatsBomb Open Data](https://github.com/hudl/open-data)
- [StatsBombPy](https://github.com/hudl/statsbombpy)
- [Modelo Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) — modelo instruído multilíngue, com cerca de 0,49 bilhão de parâmetros e licença Apache 2.0.

**Nota sobre o agente:** o uso de `create_react_agent` de `langchain-classic` é intencional. A documentação atual do LangChain trata essa implementação como clássica/legada e recomenda `create_agent` para sistemas novos em produção. Antes de uma implantação produtiva, reavalie a API do agente e valide a qualidade das respostas do modelo de 0,5B.

# Arquitetura

```text
                  StatsBomb Open Data
                     (StatsBombPy)
                           |
                           v
                 app/data/statsbomb_client.py
                           |
                           v
                  app/core/analytics.py
              (placar, eventos, perfis, comparação)
                    /                \
                   /                  \
                  v                    v
           FastAPI REST            Streamlit UI
          app/api/main.py       app/streamlit_app.py
                  \                    /
                   \                  /
                    v                v
                    app/services/football_service.py
                                  |
                                  v
                      app/core/local_llm.py
                      Transformers + Qwen local
                                  |
                                  v
                       Texto / narração / análise

          Streamlit -> app/agents/react_agent.py
                          | ferramentas
                          +-- consultar_eventos
                          +-- comparar_jogadores
                          +-- lideres_da_partida
                          +-- perfil_de_jogador
```

## Decisões

- A camada `app/core/analytics.py` calcula estatísticas sem depender de LLM. A LLM é usada para transformar resultados estruturados em texto, e não para inventar ou calcular números.
- FastAPI e Streamlit compartilham clientes e serviços, mas podem ser iniciados separadamente.
- A inferência é local, usando Transformers e o modelo configurado por `MODEL_ID`. A primeira execução precisa baixar os pesos do Hugging Face Hub, salvo quando o modelo já estiver em cache.
- StatsBombPy fornece eventos e escalações do conjunto público. Estatísticas agregadas de endpoints autenticados não são pressupostas.
- O agente ReAct usa ferramentas com escopo limitado à partida atualmente carregada.

## Métricas e limitações

- Passes: contagem de eventos `Pass` atribuídos ao jogador.
- Finalizações: contagem de eventos `Shot`.
- Gols: finalizações com resultado `Goal`; os eventos `Own Goal For` e `Own Goal Against` também são considerados no placar conforme a semântica da especificação StatsBomb.
- Assistências: eventos de passe marcados com `goal_assist`.
- Desarmes: eventos `Duel` cujo subtipo é `Tackle` (ou evento `Tackle`, se vier assim no formato recebido).
- Minutos: soma dos intervalos `from`/`to` da posição na escalação. Quando não houver intervalos, a aplicação tenta estimar pelo primeiro e último evento do atleta; esse resultado é identificado como estimativa e pode subestimar o tempo real.

A contagem de desarmes não deve ser confundida com todas as ações defensivas. Atribuição de assistência e disponibilidade dos intervalos de posição podem variar conforme a partida e a versão dos dados.

## Interface da API

- `POST /match_summary`: resumo e placar calculado.
- `POST /player_profile`: perfil de um atleta.
- `POST /players`: lista de atletas identificados na escalação ou nos eventos.
- `POST /player_compare`: comparação de dois atletas na mesma partida.
- `POST /ask_match`: pergunta em linguagem natural respondida pelo agente ReAct e suas ferramentas.
- `POST /match_events`: gols, assistências, cartões e substituições.
- `POST /narration`: narração `formal`, `humoristico` ou `tecnico`.
- `GET /health`: checagem simples, sem inicializar StatsBombPy ou o modelo.

## Fluxo de execução local

O modelo é carregado sob demanda e mantido em cache no processo. A API pode iniciar e responder a `/health` antes do primeiro uso do LLM. StatsBombPy também é importado somente quando uma partida é consultada. Essa separação deixa falhas de dependência/rede mais localizadas e acelera o startup.

## Observação sobre a implementação ReAct

O projeto usa `create_react_agent` de `langchain-classic` porque o requisito pede explicitamente o ciclo ReAct textual com `Thought`, `Action` e `Observation`. A própria documentação atual do LangChain classifica essa API como a implementação clássica/legada e recomenda `create_agent` para aplicações novas em produção. Para este projeto demonstrativo, a API clássica foi mantida para tornar o fluxo ReAct explícito; uma implantação produtiva deve reavaliar essa escolha e testar rigorosamente a qualidade do agente com o modelo local selecionado.

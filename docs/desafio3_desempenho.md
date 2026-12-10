# Desafio 3 – Teste de Desempenho (Locust)

## 1. Objetivo e Configuração dos Experimentos

Avaliar o comportamento da API **AgendaFácil** sob diferentes níveis de carga utilizando a ferramenta **Locust**, executando os **dois experimentos obrigatórios** sobre o mesmo endpoint e sob condições equivalentes:

- **Endpoint avaliado**: `GET /appointments/availability?service_id=1&date=2026-12-25` (**RF05 – Verificar disponibilidade de horários**)
- **Justificativa da escolha**: Diferente de uma rota estática, este endpoint executa leitura real em duas tabelas do SQLite (`services` e `appointments` ativos na data alvo, previamente populada com 5 agendamentos ativos) e realiza cálculo de sobreposição de intervalos em memória para todos os horários do expediente (08:00–18:00), sendo idempotente e permitindo comparação justa entre cargas.
- **Ambiente de execução**: Servidor `uvicorn` local (1 worker), banco SQLite dedicado com índice composto `(appointment_date, status)`, intervalo entre requisições por usuário virtual (`wait_time`) de `0.05s` a `0.15s`, *spawn rate* igual ao total de usuários para estabilização imediata da carga.

| Experimento | Usuários Virtuais Simultâneos | Duração | Endpoint |
| :---: | :---: | :---: | :--- |
| **A** | 10 | 1 minuto | `GET /appointments/availability?service_id=1&date=2026-12-25` |
| **B** | 30 | 1 minuto | `GET /appointments/availability?service_id=1&date=2026-12-25` |

---

## 2. Resultados das Métricas Coletadas

Os resultados abaixo foram coletados diretamente das execuções reais do Locust (disponíveis em [`evidences/performance/summary.json`](../evidences/performance/summary.json), nos CSVs e nos relatórios HTML interativos):

| Métrica | Experimento A (10 usuários / 1 min) | Experimento B (30 usuários / 1 min) | Variação (A → B) |
| :--- | :---: | :---: | :---: |
| **Total de requisições** | 4.659 | 9.272 | +99,0% (1,99×) |
| **Tempo médio de resposta** | **19,86 ms** | **88,27 ms** | **+344,5% (4,44×)** |
| **Mediana (p50)** | 16,00 ms | 83,00 ms | +418,8% (5,19×) |
| **Percentil 95 (p95)** | **47,00 ms** | **160,00 ms** | **+240,4% (3,40×)** |
| **Percentil 99 (p99)** | 65,00 ms | 230,00 ms | +253,8% (3,54×) |
| **Tempo mínimo / máximo** | 4,87 ms / 97,26 ms | 4,70 ms / 746,11 ms | Máx. +667,1% (7,67×) |
| **Requisições por segundo (RPS)** | **80,28 req/s** | **156,77 req/s** | **+95,3% (1,95×)** |
| **Taxa de erros** | **0,00%** (0 falhas) | **0,00%** (0 falhas) | Estável (0%) |

---

## 3. Comparação e Análise Crítica dos Resultados

1. **Estabilidade funcional (Taxa de erros = 0%)**: Em ambos os experimentos (totalizando **13.931 requisições**), a API não apresentou nenhuma falha HTTP ou erro de validação. Isso confirma que a aplicação manteve integridade mesmo sob triplicação da concorrência.
2. **Aumento expressivo da latência (Tempo médio e p95)**:
   - Ao passar de 10 para 30 usuários simultâneos (aumento de **3×** na concorrência), o tempo médio de resposta saltou de **19,86 ms para 88,27 ms** (+344,5%), e o **p95** subiu de **47 ms para 160 ms** (+240,4%).
   - O pico máximo (*tail latency*) subiu de **97,26 ms para 746,11 ms**, evidenciando enfileiramento de requisições nos momentos de maior contenção.
3. **Escalabilidade sublinear do throughput (RPS)**:
   - Embora a carga tenha triplicado (3,0×), o throughput cresceu apenas **1,95×** (de 80,28 para 156,77 req/s). Esse comportamento caracteriza o início de **saturação de recursos** no servidor de aplicação.
4. **Limitações identificadas na arquitetura atual**:
   - **Processo único (1 worker Uvicorn + GIL do Python)**: Como os endpoints são síncronos (`def`), o FastAPI despacha cada requisição para um *thread pool* compartilhado em um único processo Python; sob 30 usuários concorrentes, há contenção de CPU/GIL e fila no *thread pool*.
   - **Acesso síncrono ao SQLite em toda requisição**: Mesmo com índice em `(appointment_date, status)`, cada requisição realiza duas consultas ao banco em disco e recalcula todos os slots de 08:00 às 18:00.
   - **Ausência de cache de leitura**: Consultas repetidas para o mesmo `(service_id, date)` executam todo o ciclo de banco e processamento novamente, embora a disponibilidade só mude quando um agendamento é criado ou cancelado.

---

## 4. Propostas de Melhorias para Desempenho

1. **Cache de disponibilidade e catálogo de serviços (Redis ou cache em memória com invalidação por evento)**:
   - Armazenar em cache o catálogo `GET /services` e o resultado de `GET /appointments/availability` por chave `(service_id, date)`, invalidando a chave apenas em `POST /appointments` e `PATCH /appointments/{id}/cancel`. Isso reduziria drasticamente o acesso ao banco e a latência p95.
2. **Execução com múltiplos workers (Gunicorn + Uvicorn workers)**:
   - Escalar horizontalmente nos núcleos disponíveis da CPU (ex.: `uvicorn app.main:app --workers 4`), contornando a limitação do GIL em um único processo.
3. **Migração de SQLite para PostgreSQL com *connection pooling* e driver assíncrono (`asyncpg` + SQLAlchemy Async)**:
   - Em produção com alta concorrência de leitura e escrita simultâneas, PostgreSQL com pool de conexões e I/O assíncrono elimina gargalos de bloqueio de arquivo do SQLite.
4. **Otimização de consulta SQL**:
   - Projetar apenas as colunas necessárias (`start_time`, `end_time`) na busca de agendamentos ativos em vez de hidratar entidades ORM completas com relacionamentos.
5. **Rate limiting e observabilidade (Prometheus / OpenTelemetry)**:
   - Monitorar continuamente latência p95/p99 e saturação de *thread pool* para detectar degradação antes de atingir falhas por timeout.

---

## 5. Scripts e Evidências

- **Script Locust**: [`tests/performance/locustfile.py`](../tests/performance/locustfile.py)
- **Orquestrador dos experimentos**: [`tests/performance/run_experiments.py`](../tests/performance/run_experiments.py)
- **Relatórios HTML interativos (com gráficos de RPS e latência)**:
  - [`evidences/performance/exp_a_10u.html`](../evidences/performance/exp_a_10u.html)
  - [`evidences/performance/exp_b_30u.html`](../evidences/performance/exp_b_30u.html)
- **CSVs e resumo consolidado**:
  - [`evidences/performance/summary.json`](../evidences/performance/summary.json)
  - [`evidences/performance/exp_a_10u_stats.csv`](../evidences/performance/exp_a_10u_stats.csv)
  - [`evidences/performance/exp_b_30u_stats.csv`](../evidences/performance/exp_b_30u_stats.csv)

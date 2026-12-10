# Roteiro para Gravação do Vídeo Demonstrativo — AgendaFácil

Este roteiro segue exatamente os **5 tópicos obrigatórios** definidos no enunciado do Trabalho Final (página 6), combinando explicação objetiva com **demonstrações reais** da API, dos testes automatizados e das evidências coletadas (sem depender apenas de slides).

**Duração sugerida**: 8 a 12 minutos.

---

## Preparação Antes de Iniciar a Gravação

Deixe abertas no computador:
1. O VS Code / editor com o projeto aberto (deixando à mão `app/services.py`, `tests/bdd/features/agendamento.feature`, `tests/fault_injection/test_fault_injection.py` e `tests/performance/locustfile.py`).
2. Um terminal PowerShell na pasta do projeto (`TrabFinalTesteSoftware`) com a API rodando:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
   ```
3. O navegador com **3 abas abertas**:
   - Aba 1: `http://127.0.0.1:8000/docs` (Swagger UI da API AgendaFácil)
   - Aba 2: `evidences/performance/exp_a_10u.html` (Relatório HTML do Experimento A - 10 usuários)
   - Aba 3: `evidences/performance/exp_b_30u.html` (Relatório HTML do Experimento B - 30 usuários)
4. Um segundo terminal PowerShell limpo para rodar os testes ao vivo durante o vídeo.

---

## Parte 1 – Apresentação do Sistema (aprox. 2 min)

**O que falar:**
- Apresente o objetivo do trabalho: desenvolver a API REST **AgendaFácil** para agendamento simplificado de serviços e aplicar três técnicas de teste de software — **BDD**, **Fault Injection** e **Teste de Desempenho**.
- Explique que foram implementados **todos os 5 requisitos funcionais (RF01–RF05)** e **todas as 7 regras de negócio (RN01–RN07)**:
  - Consulta de serviços (`GET /services`), criação de agendamento (`POST /appointments`), listagem/consulta (`GET /appointments`), cancelamento (`PATCH /appointments/{id}/cancel`) e verificação de disponibilidade (`GET /appointments/availability`).
  - Destaque a arquitetura em camadas (`main` -> `services` -> `repositories` -> `database`) e as tecnologias escolhidas: **Python + FastAPI + SQLAlchemy + SQLite**, **Behave** (BDD), **Pytest + unittest.mock** (Fault Injection) e **Locust** (Desempenho).

**O que mostrar na tela (evidência real):**
- Abra a **Aba 1 (`http://127.0.0.1:8000/docs`)** no Swagger UI.
- Execute rapidamente ao vivo pelo botão **"Try it out"**:
  1. `GET /services` -> mostre os 5 serviços cadastrados automaticamente (nome, descrição, preço e duração).
  2. `POST /appointments` -> crie um agendamento em uma data futura (ex.: `2026-12-20`, `10:00`) e mostre o retorno `201 Created` com `status: "CONFIRMED"`.
  3. `GET /appointments/availability` -> mostre que o horário `10:00` passou para `occupied_slots`.

---

## Parte 2 – Desafio 1: BDD (aprox. 2 min)

**O que falar:**
- Explique que o **BDD** especifica o comportamento do sistema em linguagem natural de negócio (`Dado / Quando / Então`), servindo ao mesmo tempo como documentação viva e teste automatizado.
- Mostre que o enunciado pedia pelo menos 3 cenários (sucesso, falha e regra de negócio) e que foram implementados **6 cenários completos** em português (`# language: pt`) usando **Behave**, com banco SQLite limpo e isolado por cenário.

**O que mostrar na tela:**
1. Abra `tests/bdd/features/agendamento.feature` e destaque 3 cenários representativos:
   - Cenário de sucesso (agendamento em horário disponível -> HTTP 201 + slot bloqueado).
   - Cenário de regra de negócio/falha (conflito parcial de duração: serviço de 60 min às 10:00 bloqueando 10:30 -> HTTP 409 `TIME_SLOT_CONFLICT`).
   - Cenário de cancelamento (cancela agendamento ativo -> status `CANCELLED` + libera horário para novo agendamento).
2. Mostre rapidamente `tests/bdd/features/steps/agendamento_steps.py` (como os passos Gherkin chamam a API real).
3. No terminal, execute ao vivo:
   ```powershell
   .\.venv\Scripts\python.exe -m behave tests/bdd/features
   ```
   Destaque o resumo verde no terminal: **1 feature passed, 6 scenarios passed, 29 steps passed, 0 failed**.

---

## Parte 3 – Desafio 2: Fault Injection (aprox. 2,5 min)

**O que falar:**
- Explique o objetivo do **Fault Injection**: não basta provocar exceções — é preciso avaliar se a aplicação responde de forma segura, mantém as **regras de negócio** e preserva a **consistência dos dados** sob falhas inesperadas.
- Apresente os **4 cenários distintos** implementados em `tests/fault_injection/test_fault_injection.py`:
  1. **FI-01 (RF02 – Commit do agendamento)**: injeta `OperationalError` (`database is locked`) no `Session.commit`. Verifica resposta `HTTP 503`, ausência de vazamento de SQL/traceback, rollback completo (`0` registros no banco) e horário ainda disponível.
  2. **FI-02 (RF04 – Commit do cancelamento)**: injeta `SQLAlchemyError` durante o cancelamento. Verifica `HTTP 503`, rollback mantendo o agendamento `CONFIRMED` (`cancelled_at = None`) e proteção contra conflito (`409`) preservada.
  3. **FI-03 (RF01 – Consulta de serviços)**: injeta `TimeoutError` em `ServiceRepository.list_all`. Verifica `HTTP 504 Gateway Timeout` e recuperação automática na requisição seguinte.
  4. **FI-04 (RF05/RF02 – Verificação de conflitos)**: injeta `SQLAlchemyError` em `AppointmentRepository.find_active_by_date`. Destaque o comportamento ***fail-closed***: a API recusa tanto a disponibilidade quanto o agendamento (`HTTP 503`) em vez de permitir *double booking*.

**O que mostrar na tela:**
1. Passe rapidamente pelo código de `tests/fault_injection/test_fault_injection.py` destacando o uso de `patch.object` e as asserções diretas no SQLite (`db_session_factory`).
2. No terminal, execute ao vivo:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/fault_injection -vv
   ```
   Mostre os **4 cenários passando (4 passed)**.
3. Cite as melhorias propostas: *retry com backoff exponencial*, *Idempotency-Key*, *Circuit Breaker*, cache *stale-while-revalidate* para serviços e *Exclusion Constraint* no banco em produção.

---

## Parte 4 – Desafio 3: Teste de Desempenho (aprox. 2,5 min)

**O que falar:**
- Explique a escolha do endpoint `GET /appointments/availability` (consulta real ao banco + cálculo de conflitos de horários, sob condições equivalentes com 5 agendamentos ativos pré-carregados).
- Explique os dois experimentos obrigatórios executados com **Locust**:
  - **Experimento A**: 10 usuários simultâneos por 1 minuto.
  - **Experimento B**: 30 usuários simultâneos por 1 minuto.
- Apresente e compare os resultados reais obtidos:
  - **Tempo médio de resposta**: subiu de **19,86 ms** para **88,27 ms** (+344,5%, ou 4,44×).
  - **Percentil 95 (p95)**: subiu de **47 ms** para **160 ms** (+240,4%, ou 3,40×).
  - **Requisições por segundo (RPS)**: subiu de **80,28 req/s** para **156,77 req/s** (+95,3%, ou 1,95× — escalabilidade sublinear frente aos 3× mais usuários).
  - **Taxa de erros**: manteve-se em **0,00%** em ambos (13.931 requisições sem falhas).
- Analise os gargalos observados: 1 único worker Uvicorn (GIL + fila no *thread pool*), SQLite síncrono acessado em toda requisição e ausência de cache.

**O que mostrar na tela:**
1. Mostre brevemente `tests/performance/locustfile.py`.
2. (Opcional — dá ainda mais credibilidade!) Rode uma demonstração rápida de 10 segundos do Locust no terminal para mostrar a ferramenta gerando carga ao vivo:
   ```powershell
   .\.venv\Scripts\python.exe -m locust -f tests/performance/locustfile.py --headless -u 10 -r 10 -t 10s --host http://127.0.0.1:8000
   ```
3. Abra as **Abas 2 e 3** (`exp_a_10u.html` e `exp_b_30u.html`) mostrando os relatórios reais dos experimentos completos de 1 minuto (gráficos de RPS, percentis e tabela de métricas) e a tabela comparativa em `docs/desafio3_desempenho.md`.

---

## Parte 5 – Conclusão (aprox. 1 min)

**O que falar:**
- **Principais aprendizados**: Testar apenas o "caminho feliz" não garante qualidade. O BDD alinhou especificação e código; o Fault Injection comprovou resiliência, atomicidade e comportamento *fail-closed*; e o Teste de Desempenho revelou o ponto de saturação sublinear mesmo quando a taxa de erros ainda é 0%.
- **Limitações identificadas**: uso de SQLite com 1 único worker sem cache de leitura e ausência de mecanismos de *retry*/idempotência em falhas transitórias.
- **Melhorias propostas**: migração para PostgreSQL assíncrono com pool de conexões e *Exclusion Constraint*, cache Redis com invalidação em escrita/cancelamento, múltiplos workers Uvicorn/Gunicorn, *Circuit Breaker* e observabilidade (métricas p95/p99).
- Encerre agradecendo e informando que todo o código, documentação, scripts e evidências estão organizados e reproduzíveis no repositório Git.

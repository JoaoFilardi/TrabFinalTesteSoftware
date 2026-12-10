# AgendaFácil — Trabalho Final de Teste de Software

API REST para gerenciamento simplificado de agendamentos de serviços (**AgendaFácil**), acompanhada de suíte completa de validação de qualidade cobrindo os três desafios do trabalho final:

1. **Desafio 1 – BDD (*Behavior-Driven Development*)** com **Behave** (Gherkin em português).
2. **Desafio 2 – Fault Injection (Injeção de Falhas)** com **Pytest + `unittest.mock`** e validação de consistência transacional no banco.
3. **Desafio 3 – Teste de Desempenho** com **Locust** (experimentos de 10 e 30 usuários simultâneos por 1 minuto cada).

---

## Escopo Implementado

Foram implementados **todos os 5 requisitos funcionais (RF01–RF05)** e **todas as 7 regras de negócio (RN01–RN07)**:

| Método | Endpoint | Requisito | Descrição |
| :---: | :--- | :---: | :--- |
| `GET` | `/health` | — | Verificação de saúde da API |
| `GET` | `/services` | RF01 | Consultar serviços disponíveis (nome, descrição, preço, duração) |
| `GET` | `/services/{id}` | RF01 | Consultar um serviço específico |
| `POST` | `/appointments` | RF02 | Realizar agendamento (valida RN01, RN02, RN03, RN04 e RN07) |
| `GET` | `/appointments` | RF03 | Consultar agendamentos cadastrados (com filtros opcionais `status` e `date`) |
| `GET` | `/appointments/{id}` | RF03 | Consultar um agendamento específico |
| `PATCH` | `/appointments/{id}/cancel` | RF04 | Cancelar agendamento existente e liberar horário (RN05 e RN06) |
| `GET` | `/appointments/availability` | RF05 | Verificar disponibilidade de horários considerando duração dos serviços |

Documentação detalhada de requisitos, regras e decisões técnicas: [`docs/requisitos_e_regras.md`](docs/requisitos_e_regras.md).

---

## Estrutura do Repositório

```text
TrabFinalTesteSoftware/
├── app/
│   ├── config.py                # Configurações e horário de funcionamento (08:00–18:00)
│   ├── database.py              # SQLAlchemy + SQLite + carga inicial de serviços (seed)
│   ├── exceptions.py            # Exceções de domínio e infraestrutura (400/404/409/503/504)
│   ├── main.py                  # Aplicação FastAPI, rotas REST, Swagger e handlers globais
│   ├── models.py                # Modelos ORM (ServiceModel, AppointmentModel)
│   ├── repositories.py          # Camada de persistência com rollback seguro (ponto de FI)
│   ├── schemas.py               # Schemas Pydantic v2 com validações (RN01)
│   └── services.py              # Regras de negócio (RF01–RF05, RN01–RN07)
├── tests/
│   ├── conftest.py              # Fixtures Pytest com banco SQLite isolado
│   ├── unit/
│   │   └── test_api.py          # Testes funcionais e de regras de negócio (8 testes)
│   ├── bdd/
│   │   └── features/
│   │       ├── agendamento.feature      # 6 cenários BDD em português (Dado/Quando/Então)
│   │       ├── environment.py           # Hooks Behave com banco limpo por cenário
│   │       └── steps/agendamento_steps.py
│   ├── fault_injection/
│   │   └── test_fault_injection.py      # 4 cenários automatizados de Fault Injection
│   └── performance/
│       ├── locustfile.py                # Script de carga Locust
│       └── run_experiments.py           # Executor dos Experimentos A (10u/1m) e B (30u/1m)
├── docs/
│   ├── requisitos_e_regras.md           # Documentação de RFs, RNs e arquitetura
│   ├── desafio1_bdd.md                  # Especificação e análise do Desafio 1
│   ├── desafio2_fault_injection.md      # Pontos de falha, resultados e melhorias (Desafio 2)
│   ├── desafio3_desempenho.md           # Comparação 10 vs 30 usuários e melhorias (Desafio 3)
│   └── roteiro_video.md                 # Roteiro passo a passo para o vídeo demonstrativo
├── evidences/
│   ├── bdd/                             # Saída formatada e relatório JSON do Behave
│   ├── fault_injection/                 # Log completo da execução do Pytest (FI)
│   └── performance/                     # Relatórios HTML, CSVs e summary.json do Locust
├── Dockerfile
├── docker-compose.yml
├── pytest.ini
└── requirements.txt
```

---

## Instalação e Configuração

### Pré-requisitos
- Python 3.11+ (testado em Python 3.14)
- *(Opcional)* Docker / Docker Compose

### Passo a passo (Windows PowerShell)

```powershell
# 1. Criar e ativar ambiente virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Instalar dependências
pip install -r requirements.txt
```

*(Em Linux/macOS, ative com `source .venv/bin/activate`.)*

---

## Executando a API (e Swagger UI)

### Execução local

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

### Execução com Docker (opcional)

```powershell
docker compose up --build
```

Após iniciar, acesse:
- **Swagger UI (interativo)**: `http://127.0.0.1:8000/docs`
- **ReDoc**: `http://127.0.0.1:8000/redoc`
- **Health check**: `http://127.0.0.1:8000/health`

---

## Executando os Testes

### 1. Testes Unitários / API (Regras de Negócio)
```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit -v
```

### 2. Desafio 1 – Testes BDD (Behave)
```powershell
.\.venv\Scripts\python.exe -m behave tests/bdd/features
```
- Documentação: [`docs/desafio1_bdd.md`](docs/desafio1_bdd.md)
- Evidências: [`evidences/bdd/behave_execution.txt`](evidences/bdd/behave_execution.txt) e [`evidences/bdd/behave_report.json`](evidences/bdd/behave_report.json)

### 3. Desafio 2 – Fault Injection (Pytest + Mocks)
```powershell
.\.venv\Scripts\python.exe -m pytest tests/fault_injection -vv
```
- Documentação: [`docs/desafio2_fault_injection.md`](docs/desafio2_fault_injection.md)
- Evidências: [`evidences/fault_injection/pytest_fault_injection.txt`](evidences/fault_injection/pytest_fault_injection.txt)

### 4. Desafio 3 – Testes de Desempenho (Locust)

Para reproduzir automaticamente os **Experimentos A (10 usuários, 1 min)** e **B (30 usuários, 1 min)** com banco isolado e geração de relatórios:

```powershell
.\.venv\Scripts\python.exe tests/performance/run_experiments.py
```

Ou manualmente com a API já em execução em `http://127.0.0.1:8000`:

```powershell
# Experimento A: 10 usuários simultâneos por 1 minuto
.\.venv\Scripts\python.exe -m locust -f tests/performance/locustfile.py --headless -u 10 -r 10 -t 1m --host http://127.0.0.1:8000 --csv evidences/performance/exp_a_10u --html evidences/performance/exp_a_10u.html

# Experimento B: 30 usuários simultâneos por 1 minuto
.\.venv\Scripts\python.exe -m locust -f tests/performance/locustfile.py --headless -u 30 -r 30 -t 1m --host http://127.0.0.1:8000 --csv evidences/performance/exp_b_30u --html evidences/performance/exp_b_30u.html
```

- Documentação e análise comparativa: [`docs/desafio3_desempenho.md`](docs/desafio3_desempenho.md)
- Evidências: [`evidences/performance/summary.json`](evidences/performance/summary.json), [`exp_a_10u.html`](evidences/performance/exp_a_10u.html) e [`exp_b_30u.html`](evidences/performance/exp_b_30u.html)

---

## Resumo dos Resultados Obtidos

| Suíte / Desafio | Resultado |
| :--- | :--- |
| **Testes Unitários / API** | 8/8 aprovados (`100%`) |
| **Desafio 1 – BDD (Behave)** | 6/6 cenários aprovados, 29/29 passos aprovados (`100%`) |
| **Desafio 2 – Fault Injection** | 4/4 cenários aprovados com verificação de rollback e consistência (`100%`) |
| **Desafio 3 – Desempenho (10 u / 1 min)** | 4.659 reqs \| Média: **19,86 ms** \| p95: **47,0 ms** \| **80,28 RPS** \| Erros: **0,00%** |
| **Desafio 3 – Desempenho (30 u / 1 min)** | 9.272 reqs \| Média: **88,27 ms** \| p95: **160,0 ms** \| **156,77 RPS** \| Erros: **0,00%** |

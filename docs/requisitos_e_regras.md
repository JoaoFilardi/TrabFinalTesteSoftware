# Documentação de Requisitos e Regras de Negócio — AgendaFácil

## 1. Contextualização do Sistema

O **AgendaFácil** é uma API REST para gerenciamento simplificado de agendamentos de serviços, desenvolvida em **Python** com **FastAPI**, **SQLAlchemy** e persistência relacional em **SQLite** (com documentação interativa OpenAPI/Swagger em `/docs`).

Para garantir máxima aderência ao enunciado e permitir explorar cenários completos nos três desafios (BDD, Fault Injection e Teste de Desempenho), foram implementados **todos os 5 requisitos funcionais (RF01–RF05)** e **todas as 7 regras de negócio sugeridas (RN01–RN07)**, acrescidas de decisões técnicas documentadas.

---

## 2. Requisitos Funcionais Implementados

| Identificador | Requisito Funcional | Endpoint(s) | Status |
| :--- | :--- | :--- | :--- |
| **RF01** | Consultar serviços disponíveis, apresentando nome, descrição, preço e duração. | `GET /services`, `GET /services/{id}` | Implementado |
| **RF02** | Realizar agendamento, informando dados do cliente, serviço desejado, data e horário. | `POST /appointments` | Implementado |
| **RF03** | Consultar os agendamentos cadastrados (todos, filtrados por status/data ou por ID). | `GET /appointments`, `GET /appointments/{id}` | Implementado |
| **RF04** | Cancelar um agendamento existente. | `PATCH /appointments/{id}/cancel` | Implementado |
| **RF05** | Verificar a disponibilidade de horários, impedindo conflitos entre agendamentos ativos. | `GET /appointments/availability` | Implementado |

Adicionalmente, foi disponibilizado o endpoint utilitário `GET /health` para verificação da disponibilidade da API.

---

## 3. Regras de Negócio Consideradas e Decisões Técnicas

| Regra | Descrição | Como foi implementada | Resposta em caso de violação |
| :--- | :--- | :--- | :--- |
| **RN01** | Todo agendamento deve possuir o nome e o contato do cliente. | Validação via Pydantic (`AppointmentCreateRequest`), rejeitando campos ausentes, vazios ou compostos apenas por espaços. | `HTTP 422 Unprocessable Entity` |
| **RN02** | Somente serviços previamente cadastrados podem ser agendados. | Consulta prévia ao `ServiceRepository.get_by_id(service_id)` antes da criação ou verificação de disponibilidade. | `HTTP 404 Not Found` (`SERVICE_NOT_FOUND`) |
| **RN03** | Não devem ser permitidos agendamentos para datas passadas. | Comparação de `datetime.combine(appointment_date, start_time) < datetime.now()`. | `HTTP 400 Bad Request` (`PAST_DATE_NOT_ALLOWED`) |
| **RN04** | Não devem existir dois agendamentos ativos no mesmo horário, considerando a duração dos serviços. | Cálculo de `end_time = start_time + duration_minutes` e verificação de sobreposição de intervalos `[start_a, end_a)` e `[start_b, end_b)` contra todos os agendamentos com status `CONFIRMED` naquela data. | `HTTP 409 Conflict` (`TIME_SLOT_CONFLICT`) |
| **RN05** | Somente agendamentos existentes e ainda não cancelados podem ser cancelados. | Verifica existência (`404`) e verifica se `status == CANCELLED` (`409`). | `HTTP 404` (`APPOINTMENT_NOT_FOUND`) ou `HTTP 409` (`APPOINTMENT_ALREADY_CANCELLED`) |
| **RN06** | O cancelamento de um agendamento deve liberar o horário correspondente. | Atualiza `status = CANCELLED` e `cancelled_at`. Como a checagem de conflitos considera apenas agendamentos `CONFIRMED`, o intervalo volta automaticamente a constar como disponível. | N/A (comportamento garantido) |
| **RN07** | Um agendamento somente deve ser confirmado após a conclusão das validações necessárias. | Todas as validações (RN01–RN04 e expediente) são executadas antes da persistência; em caso de falha na consulta de conflitos ou no `commit`, o sistema opera em modo *fail-closed* com `rollback` explícito. | `HTTP 503` (`PERSISTENCE_FAILURE`) ou erro de validação correspondente |

### Decisões Técnicas Complementares

1. **Horário de funcionamento (08:00 às 18:00, grade de 30 em 30 minutos)**: Complemento documentado para viabilizar o cálculo determinístico de horários livres em `GET /appointments/availability` (RF05). Agendamentos cujo início ou término ultrapassem o expediente retornam `HTTP 400` (`OUTSIDE_BUSINESS_HOURS`).
2. **Carga inicial automática (*seed*)**: Na inicialização da API (`lifespan`), cinco serviços padrão são populados automaticamente caso o banco esteja vazio (*Corte de Cabelo*, *Barba Completa*, *Corte + Barba*, *Hidratação Capilar* e *Massagem Relaxante*), permitindo uso imediato no Swagger e nos testes.
3. **Separação em camadas (`main` -> `services` -> `repositories` -> `database`)**: Facilita a testabilidade, isola regras de negócio da infraestrutura e fornece pontos explícitos e realistas para injeção de falhas no Desafio 2.
4. **Tratamento seguro de falhas de infraestrutura**: Erros de persistência (`SQLAlchemyError`) disparam `db.rollback()` e retornam `HTTP 503` (`PERSISTENCE_FAILURE`); erros de tempo limite (`TimeoutError`) retornam `HTTP 504` (`SERVICE_TIMEOUT`), sem expor *stack traces* ou comandos SQL ao cliente.

---

## 4. Arquitetura e Tecnologias

| Camada | Tecnologia Adotada | Justificativa |
| :--- | :--- | :--- |
| Backend / API REST | **Python 3 + FastAPI + Uvicorn** | Alta produtividade, tipagem forte, validação automática com Pydantic e geração nativa de OpenAPI/Swagger. |
| Persistência | **SQLite + SQLAlchemy 2** | Persistência real em arquivo sem necessidade de servidor externo; facilita reprodução local e isolamento de bancos de teste. |
| Testes Unitários / API | **Pytest + FastAPI TestClient** | Execução rápida, fixtures isoladas por teste e integração direta com mocks para Fault Injection. |
| BDD (Desafio 1) | **Behave (Gherkin em Português)** | Permite especificar cenários diretamente em `Dado / Quando / Então` (`# language: pt`) e vinculá-los a passos Python automatizados. |
| Fault Injection (Desafio 2) | **Pytest + `unittest.mock.patch`** | Permite injetar falhas cirúrgicas em pontos reais (`Session.commit`, `ServiceRepository`, `AppointmentRepository`) validando resposta HTTP e consistência no SQLite. |
| Teste de Desempenho (Desafio 3) | **Locust** | Ferramenta amplamente adotada para simulação de usuários virtuais concorrentes, coleta de tempo médio, p95, RPS e taxa de erros, além de gerar relatórios CSV e HTML. |
| Documentação Interativa | **Swagger UI (`/docs`) e ReDoc (`/redoc`)** | Permite demonstrar e testar todos os endpoints visualmente no navegador. |
| Empacotamento (opcional) | **Dockerfile + docker-compose.yml** | Reprodutibilidade em ambiente containerizado conforme recomendação do enunciado. |

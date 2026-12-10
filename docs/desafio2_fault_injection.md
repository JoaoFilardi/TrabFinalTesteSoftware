# Desafio 2 – Fault Injection (Injeção de Falhas)

## 1. Objetivo

Avaliar como a API **AgendaFácil** se comporta quando falhas reais de infraestrutura e processamento são introduzidas intencionalmente em pontos críticos da execução — verificando não apenas o código HTTP retornado, mas também a **preservação das regras de negócio**, o **não vazamento de detalhes internos** (como *stack traces* ou SQL) e a **consistência dos dados no banco SQLite**.

Foram implementados e executados **4 cenários automatizados** (o mínimo exigido são 2), explorando condições distintas de falha (erro de escrita/bloqueio no commit, erro de I/O na atualização de status, timeout de consulta e falha na verificação de conflitos).

---

## 2. Cenários de Fault Injection Implementados

### Cenário FI-01 – Falha de persistência durante criação de agendamento
1. **Funcionalidade e ponto de processamento**: `RF02 – Realizar agendamento` (`POST /appointments`), especificamente no ponto de confirmação transacional (`Session.commit` chamado por `AppointmentRepository.create`).
2. **Falha introduzida**: Exceção `sqlalchemy.exc.OperationalError` simulando bloqueio/falha de escrita no banco de dados (`database is locked`).
3. **Comportamento esperado**:
   - Retornar `HTTP 503 Service Unavailable` com código estruturado `PERSISTENCE_FAILURE` e sem expor SQL ou *stack trace*.
   - Executar `rollback` da transação para que **nenhum registro parcial ou corrompido** seja gravado no banco (preservando **RN07**).
   - Manter o horário solicitado livre na consulta de disponibilidade.
4. **Teste automatizado**: `test_fi01_database_failure_during_appointment_persistence` em [`tests/fault_injection/test_fault_injection.py`](../tests/fault_injection/test_fault_injection.py).
5. **Verificação da resposta e consistência**:
   - Status retornado: `503` com `error_code = "PERSISTENCE_FAILURE"`.
   - Verificação direta na tabela `appointments` no SQLite: `count == 0`.
   - Consulta `GET /appointments/availability` confirmou o horário `11:00` ainda livre.
6. **Análise e melhorias propostas**: A aplicação respondeu de forma controlada e preservou atomicidade. Como melhoria, recomenda-se implementar **retry com backoff exponencial** para erros transitórios de lock (`SQLITE_BUSY` / deadlocks) e uso de **chaves de idempotência (*Idempotency-Key*)** para que retentativas do cliente não gerem agendamentos duplicados.

---

### Cenário FI-02 – Falha de banco durante atualização de status no cancelamento
1. **Funcionalidade e ponto de processamento**: `RF04 – Cancelar agendamento` (`PATCH /appointments/{id}/cancel`), especificamente no `Session.commit` dentro de `AppointmentRepository.cancel`.
2. **Falha introduzida**: Exceção `sqlalchemy.exc.SQLAlchemyError` simulando erro de I/O durante o `UPDATE` do status para `CANCELLED`.
3. **Comportamento esperado**:
   - Retornar `HTTP 503` (`PERSISTENCE_FAILURE`).
   - Executar `rollback`, mantendo o registro intacto com `status = CONFIRMED` e `cancelled_at = None`.
   - Impedir que outro cliente agende o mesmo horário (`409 TIME_SLOT_CONFLICT`), preservando **RN04** e **RN05**.
4. **Teste automatizado**: `test_fi02_database_failure_during_cancellation_update` em [`tests/fault_injection/test_fault_injection.py`](../tests/fault_injection/test_fault_injection.py).
5. **Verificação da resposta e consistência**:
   - Status retornado: `503` (`PERSISTENCE_FAILURE`).
   - Consulta direta no SQLite confirmou `status == "CONFIRMED"` e `cancelled_at is None`.
   - Nova tentativa de agendamento no horário `13:00` foi corretamente rejeitada com `HTTP 409`.
6. **Análise e melhorias propostas**: O rollback evitou estado inconsistente (nem meio-cancelado nem horário liberado indevidamente). Como melhoria, recomenda-se adicionar **registro de auditoria de falhas** e **controle de concorrência otimista** (coluna `version`) para prevenir *race conditions* em cancelamentos simultâneos.

---

### Cenário FI-03 – Timeout na consulta de serviços
1. **Funcionalidade e ponto de processamento**: `RF01 – Consultar serviços` (`GET /services`), no método `ServiceRepository.list_all`.
2. **Falha introduzida**: Exceção `TimeoutError` simulando lentidão extrema / expiração de prazo na leitura do banco de dados.
3. **Comportamento esperado**:
   - Capturar o timeout de forma controlada e retornar `HTTP 504 Gateway Timeout` com `error_code = "SERVICE_TIMEOUT"` e mensagem amigável.
   - Recuperar operação normal (`HTTP 200`) em requisições subsequentes após cessar a falha transiente.
4. **Teste automatizado**: `test_fi03_timeout_during_service_listing` em [`tests/fault_injection/test_fault_injection.py`](../tests/fault_injection/test_fault_injection.py).
5. **Verificação da resposta e consistência**:
   - Requisição sob falha retornou `504` com `error_code = "SERVICE_TIMEOUT"`.
   - Requisição seguinte retornou `200` com todos os 5 serviços intactos.
6. **Análise e melhorias propostas**: O catálogo de serviços muda raramente; portanto, além de configurar **timeouts explícitos de consulta** no driver de banco, uma melhoria de alto impacto é introduzir **cache em memória ou Redis com estratégia *stale-while-revalidate*** e padrão **Circuit Breaker**, garantindo disponibilidade parcial mesmo diante de lentidão no banco.

---

### Cenário FI-04 – Falha na verificação de conflitos de horário (Comportamento *Fail-Closed*)
1. **Funcionalidade e ponto de processamento**: `RF05 – Verificar disponibilidade` e `RF02 – Realizar agendamento`, no método `AppointmentRepository.find_active_by_date`.
2. **Falha introduzida**: Exceção `SQLAlchemyError` simulando queda de conexão durante a consulta de agendamentos ativos da data.
3. **Comportamento esperado (*Fail-Closed*)**:
   - `GET /appointments/availability` deve retornar `HTTP 503` (jamais assumir lista vazia e exibir horários ocupados como livres).
   - `POST /appointments` deve **recusar a confirmação** com `HTTP 503` e não inserir nenhum registro no banco, preservando **RN04** e **RN07**.
4. **Teste automatizado**: `test_fi04_failure_during_conflict_verification_fails_closed` em [`tests/fault_injection/test_fault_injection.py`](../tests/fault_injection/test_fault_injection.py).
5. **Verificação da resposta e consistência**:
   - Ambas as rotas retornaram `HTTP 503` (`PERSISTENCE_FAILURE`).
   - Inspeção direta do SQLite confirmou apenas o 1 agendamento original persistido — zero agendamentos conflitantes criados.
6. **Análise e melhorias propostas**: O desenho *fail-closed* impediu *double booking* silencioso sob falha parcial. Como melhoria adicional em nível de banco de dados, em uma migração para PostgreSQL pode-se adicionar uma **Exclusion Constraint (`EXCLUDE USING gist`)** sobre o intervalo `[start_time, end_time)` para garantir unicidade de horário também no SGBD (defesa em profundidade).

---

## 3. Evidências de Execução

Comando executado:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/fault_injection -vv
```

Resultado obtido: **4 passed, 0 failed** (100% de aprovação).
Evidência completa salva em: [`evidences/fault_injection/pytest_fault_injection.txt`](../evidences/fault_injection/pytest_fault_injection.txt).

# Desafio 1 – BDD: Especificação e Automação de Cenários

## 1. Objetivo

Aplicar **BDD (*Behavior-Driven Development*)** para especificar e automatizar testes a partir do comportamento esperado da API **AgendaFácil**, utilizando a sintaxe Gherkin em português (`# language: pt`, com estrutura `Dado / Quando / Então`) e automação via **Behave** executada diretamente contra a aplicação FastAPI com banco SQLite isolado por cenário.

---

## 2. Cenários BDD Implementados

Foram especificados e automatizados **6 cenários** (o mínimo exigido pelo enunciado são 3), contemplando cenários de **sucesso**, cenários de **falha** e cenários voltados às **regras de negócio (RN01–RN07)**:

| # | Cenário | Tipo | Requisitos / Regras | Resultado Esperado |
| :--- | :--- | :--- | :--- | :--- |
| **1** | Agendamento realizado com sucesso em horário disponível | Sucesso | RF01, RF02, RN01, RN07 | HTTP `201`, status `CONFIRMED`, horário deixa de aparecer como disponível. |
| **2** | Impedir agendamento em horário conflitante considerando a duração do serviço | Falha / Regra de Negócio | RF02, RF05, RN04 | Serviço de 60 min às 10:00 bloqueia tentativa às 10:30: HTTP `409` (`TIME_SLOT_CONFLICT`) informando indisponibilidade. |
| **3** | Cancelar agendamento ativo e liberar o horário correspondente | Sucesso / Regra de Negócio | RF04, RN05, RN06 | HTTP `200`, status `CANCELLED`, horário 14:00 volta a ficar disponível e permite novo agendamento. |
| **4** | Impedir agendamento para data passada | Falha / Regra de Negócio | RF02, RN03 | HTTP `400` (`PAST_DATE_NOT_ALLOWED`). |
| **5** | Impedir agendamento para serviço inexistente | Falha / Regra de Negócio | RF02, RN02 | HTTP `404` (`SERVICE_NOT_FOUND`). |
| **6** | Impedir cancelamento de um agendamento já cancelado | Falha / Regra de Negócio | RF04, RN05 | HTTP `409` (`APPOINTMENT_ALREADY_CANCELLED`). |

---

## 3. Arquivos do Desafio 1

- **Especificação Gherkin**: [`tests/bdd/features/agendamento.feature`](../tests/bdd/features/agendamento.feature)
- **Implementação dos passos (*steps*)**: [`tests/bdd/features/steps/agendamento_steps.py`](../tests/bdd/features/steps/agendamento_steps.py)
- **Isolamento do banco por cenário (*hooks*)**: [`tests/bdd/features/environment.py`](../tests/bdd/features/environment.py)

---

## 4. Evidências de Execução

Comando executado:

```powershell
.\.venv\Scripts\python.exe -m behave tests/bdd/features --no-color --format pretty
```

Resultado obtido:

- **1 funcionalidade aprovada** (`1 feature passed, 0 failed, 0 skipped`)
- **6 cenários aprovados** (`6 scenarios passed, 0 failed, 0 skipped`)
- **29 passos aprovados** (`29 steps passed, 0 failed, 0 skipped`)
- **Evidências salvas em**:
  - [`evidences/bdd/behave_execution.txt`](../evidences/bdd/behave_execution.txt) (saída formatada em Gherkin)
  - [`evidences/bdd/behave_report.json`](../evidences/bdd/behave_report.json) (relatório estruturado em JSON com durações por passo)

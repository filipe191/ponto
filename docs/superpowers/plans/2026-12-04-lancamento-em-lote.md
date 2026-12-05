# Lançar vários dias de uma vez — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** colar várias linhas `DD/MM HH:MM HH:MM ...` no Espelho e lançar todas as batidas numa transação.

**Architecture:** o navegador lê o texto e manda a lista de horários; o backend decide entrada/saída com a mesma regra do relógio e grava cada batida pelo `add_manual` que já existe, tudo ou nada.

**Tech Stack:** FastAPI + SQLAlchemy (backend), módulos ES sem build (painel), pytest com Postgres descartável, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-04-lancamento-em-lote-design.md`

## Global Constraints

- Textos, erros, comentários e commits em português.
- Rota do painel usa `CompanyAdmin`; toda busca confere a empresa (o `add_manual` já confere o funcionário).
- CSP `script-src 'self'`: nada de script inline no HTML.
- Até 500 horários por lote; motivo obrigatório.

## Review Focus

1. O mesmo lote colado duas vezes: o segundo é recusado inteiro, nada duplica (teste na Task 1).
2. Linha que só completa um dia aberto (`27/11 17:40` depois de uma entrada às 13:16): vira saída (teste na Task 1).
3. Um horário inválido no meio do lote (mês fechado, futuro): nada do lote fica gravado (teste na Task 1).
4. Data impossível (`31/11`) ou hora `25:00`: o navegador recusa e diz o número da linha, sem chamar a API (Task 2).
5. Admin de consulta não vê o quadro (classe `write`, teste na Task 2).

---

### Task 1: rota de lote no backend

**Files:**
- Modify: `web/backend/app/schemas/punch.py` (novo `ManualPunchBatch`)
- Modify: `web/backend/app/services/punch_service.py` (extrair `_next_type`, novo `add_batch`)
- Modify: `web/backend/app/api/routes/admin.py` (rota `POST /punches/lote`)
- Test: `web/backend/tests/integration/test_lote.py`

**Interfaces:**
- Produces: `POST /api/admin/punches/lote`, corpo `{"employee_id": int, "ts": [datetime, ...], "note": str}` → 201 `{"ok": true, "count": N}`; erro 400/409 com `detail` citando `DD/MM/AAAA HH:MM`.
- `ManualPunchBatch(employee_id: int, ts: list[datetime] (1..500), note: str)`.
- `PunchService._next_type(employee_id: int, ts: datetime) -> PunchType` — a regra hoje embutida em `register` (saída se a última batida em `[ts - longest_shift, ts)` for entrada e estiver dentro de `max_shift_at`); `register` passa a usá-la.
- `PunchService.add_batch(data: ManualPunchBatch, user: str) -> int`.

- [ ] **Step 1: testes que falham** em `test_lote.py` (fixtures `superadmin`, `new_company`, `login`, `add_employee`, `ORIGIN` do conftest):
  - `test_lote_alterna_e_completa_dia_aberto`: lote com 07:11, 11:59, 13:19, 17:31 de 23/11/2026 e 07:00, 11:50, 13:16 de 27/11 → 201, `count == 7`; o espelho de 2026-11 mostra os tipos E,S,E,S e E,S,E. Segundo lote só com 27/11 17:40 → aquela batida é `saida`.
  - `test_lote_repetido_nao_grava_nada`: o mesmo lote de novo → 409 e o espelho continua com 7 batidas.
  - `test_lote_tudo_ou_nada`: lote com um horário válido de 02/12 e um horário amanhã (futuro) → 400, `detail` contém o horário futuro, e 02/12 continua sem batida. Mês 2026-10 fechado (`POST /api/admin/closures`) + lote com 01/10 → 400.
- [ ] **Step 2:** `cd web/backend && PGHOST=... PGDATABASE=ponto_test pytest tests/integration/test_lote.py -v` → falham com 404/405.
- [ ] **Step 3:** implementar schema, `_next_type`, `add_batch` e a rota. `add_batch`: ordena os horários; para cada um, recusa com `Conflict` se `punches.near(..., MIN_PUNCH_INTERVAL)` e com `BadRequest` se estiver no futuro; chama `add_manual(ManualPunchCreate(..., type=_next_type(...)))` num `PunchService` com `autocommit=False`; `commit` só no fim.
- [ ] **Step 4:** os testes da Step 2 e a suíte inteira (`pytest`) passam.
- [ ] **Step 5:** sem commit aqui; o commit da funcionalidade é um só, na Task 3.

### Task 2: quadro "Lançar vários" no Espelho

**Files:**
- Modify: `web/frontend/public/admin.html` (depois do `#manError`/`#history`)
- Modify: `web/frontend/public/js/admin/espelho.js`
- Test: `web/e2e/testes/painel.spec.js`

**Interfaces:**
- Consumes: a rota da Task 1.
- Elementos: `form#lote.write` com `textarea#loteTexto`, `input#loteNote` (obrigatório), botão `Lançar`, `p#loteError`.

- [ ] **Step 1: teste e2e que falha** `lança vários dias de uma vez` (só no projeto `computador`): funcionário `d.FUNCIONARIO`, mês `2026-03`, texto `02/03 08:00 12:00\n03/03 08:05 12:10`, motivo `Comprovantes`; espera o toast `4 batidas lançadas` e `#report` contendo `08:05`. Depois, texto `31/02 08:00` → `#loteError` contém `Linha 1`. No teste do admin de consulta: `#lote` escondido.
- [ ] **Step 2:** `web/e2e/rodar.sh` → o teste novo falha.
- [ ] **Step 3:** `parseLote(texto: string, ano: number) -> string[]` (ISO) em `espelho.js`: linha `^(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\s+(.+)$`, horários `^\d{1,2}:\d{2}$`; data conferida pelo `Date` (31/02 rola e é recusada); linhas vazias ignoradas; erro `Linha N: ...`. Ano padrão de `$('repMonth').value`. Envio para `/punches/lote`, toast `N batidas lançadas`, limpa o texto e chama `loadReport()`.
- [ ] **Step 4:** `web/e2e/rodar.sh` passa; olhar `e2e/resultados/*espelho.png` (claro, escuro, celular).

### Task 3: documentação, deploy e commit

- [ ] **Step 1:** `web/README.md`, item **Correções com histórico**: uma frase sobre o "Lançar vários".
- [ ] **Step 2:** `cd web && scripts/deploy.sh` passa.
- [ ] **Step 3:** `/graphify . --update` na raiz.
- [ ] **Step 4:** um commit com spec, plano, backend, painel, testes e README (`Lançamento de vários dias de uma vez` + lista), `git push`.

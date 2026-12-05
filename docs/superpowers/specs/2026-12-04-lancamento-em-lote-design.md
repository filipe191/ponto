# Lançar vários dias de uma vez no Espelho

## Por quê

O sistema é usado por uma pessoa só, para guardar o próprio registro das horas batidas no relógio da empresa. Todas as batidas entram à mão, a partir dos comprovantes impressos, e o painel lança uma por vez (data, hora, tipo e motivo em cada uma). Os 39 comprovantes de 23/11 a 04/12/2026 seriam 39 lançamentos.

## Objetivo

Colar vários dias num quadro do Espelho e lançar tudo de uma vez:

```
23/11 07:11 11:59 13:19 17:31
24/11 07:05 11:59 13:15 17:37
27/11 17:40
```

com um motivo só para todas as batidas.

## Fora do escopo

- Ler a foto dos comprovantes no sistema (OCR): muito trabalho e erra nos borrados; mandar a foto ao Claude resolve.
- Bater pelo app do iPhone: registraria a hora do celular, não a do relógio da empresa.
- Reclassificar batidas que já existem depois de um horário lançado (mesmo limite das batidas sem conexão: o espelho mostra o dia incompleto).

## Abordagens

1. **Rota de lote no backend (escolhida):** uma requisição, uma transação; tudo ou nada, com a conferência de horário repetido no servidor.
2. Só no navegador, chamando a rota de uma batida para cada horário: menos código, mas um erro no meio deixa metade gravada e não há conferência de repetidos.

## Como funciona

- **Formato:** uma linha por dia, `DD/MM` (ou `DD/MM/AAAA`) seguido dos horários `HH:MM`. Sem ano, vale o ano do mês escolhido no espelho. A data e os horários são lidos no navegador; linha inválida para tudo e o erro diz o número da linha.
- **Entrada ou saída:** decidida no servidor pela mesma regra do relógio (é saída se houver uma entrada aberta há menos que a jornada máxima), olhando as batidas que já existem e as lançadas antes no mesmo lote. Assim `27/11 17:40` fecha o dia que ficou aberto. *Decisão do Claude: reaproveitar a regra do relógio em vez de alternar por dia, para valer também em jornada que passa da meia-noite.*
- **Tudo ou nada:** horário a menos de 1 minuto de outra batida, horário no futuro ou mês fechado recusam o lote inteiro; o erro cita a data e a hora. *Decisão do Claude: recusar horário no futuro pega o ano errado inferido (ex.: "28/12" com janeiro escolhido).*
- **Histórico:** cada batida passa pelo lançamento manual que já existe (marcada com `*`, motivo obrigatório, registro em `punch_changes`).
- **Limite:** até 500 horários por lote.

## Onde mexe

- `PunchService`: regra de entrada/saída extraída de `register` para um método usado também pelo lote; método novo `add_batch`.
- `POST /api/admin/punches/lote` (`CompanyAdmin`), schema `ManualPunchBatch`.
- Espelho (`admin.html`, `js/admin/espelho.js`): quadro "Lançar vários" abaixo do lançamento manual.
- Testes: integração da rota (tipos, tudo ou nada) e o teste das páginas no navegador.

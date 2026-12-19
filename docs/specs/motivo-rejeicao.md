# Motivo da rejeição em lista

Dezembro de 2026. Decisão do Alexandre em 19/12/2026: fazer agora, no ambiente de teste;
produção em janeiro, junto com o funil A e a etiqueta do meio de transporte.

## O que é

Ao **rejeitar** um alerta, o operador pode marcar o motivo numa lista curta, de escolha
única e **opcional**:

| Na tela | `rejection_reason` | Quando usar |
|---|---|---|
| Descarte no contêiner | `conteiner` | Houve descarte, mas dentro do contêiner ou da lixeira |
| Catador ou manuseio | `catador` | Alguém mexeu ou levou material, sem deixar nada |
| Não houve descarte | `sem_descarte` | Pessoa ou veículo passando, parado, ou engano da IA |
| Coleta oficial | `coleta_oficial` | Caminhão de coleta, gari ou equipe de limpeza |
| Outro | `outro` | Nenhum dos anteriores; o comentário explica |
| (não marcou) | `NULL` | Rejeição sem motivo, como era antes |

O comentário livre continua igual. Nada muda em confirmar ou marcar indeterminado.

## Por quê

A assertividade que a plataforma mede é confirmadas ÷ avaliadas, e toda rejeição conta
como erro da IA. No histórico da pi-cam-001 isso não é verdade: das 27 rejeições da fila
principal no conjunto de conferência, 19 são descarte dentro do contêiner, 6 são descarte
fora do contêiner que o operador não considerou infração e só 2 são catador. Para saber
disso foi preciso auditar 219 rejeições uma a uma (duas auditorias manuais) ou ler o
comentário livre, que depende do hábito de quem escreve ("regular", "no contêiner").

Com o motivo marcado, a medição de janeiro separa sozinha o que é engano da IA
(`sem_descarte`), o que é cena real sem infração (`catador`, `coleta_oficial`) e o que é
descarte no lugar certo (`conteiner`), em qualquer câmera, sem auditoria e sem chamada de
IA. A lista é geral: nenhum valor depende de um ponto específico.

## Regras

- O motivo só existe com `Rejeitado`. `POST /detections/{id}/classify` com
  `rejection_reason` e outro status, ou com valor fora da lista, responde 422 e não grava.
- Reclassificar vale a última decisão: rejeitar de novo sem marcar apaga o motivo
  anterior; confirmar ou marcar indeterminado apaga; o `PATCH` de administrador que tira
  o status de `Rejeitado` também apaga.
- Catador que também descartou continua sendo descarte: é para confirmar, não rejeitar
  (o texto de ajuda de "Catador ou manuseio" diz "sem deixar nada").

## Onde mora

- Banco: `detections.rejection_reason` (`varchar(24)`, nullable, sem backfill), migração
  `x5y6z7a8b9c0` (depois de `w4x5y6z7a8b9`). O backend aplica ao subir.
- API: campo opcional `rejection_reason` no pedido de `/classify`; o campo vem em toda
  detecção (`None` quando não há). Cliente antigo, que não manda o campo, segue igual.
- Tela: lista no diálogo "Rejeitar ocorrência" (lista de ocorrências e painel) e a linha
  "Motivo: …" abaixo do status no detalhe da ocorrência rejeitada.

A ordem de implantação não importa: o campo é opcional nos dois lados.

## Como medir

```sql
SELECT alert_queue, coalesce(rejection_reason, '(sem motivo)') AS motivo, count(*)
  FROM detections
 WHERE camera_id = :camera AND created_at >= :inicio AND status = 'REJEITADO'
 GROUP BY 1, 2 ORDER BY 1, 3 DESC;
```

O que olhar: a parte das rejeições com motivo marcado (se ficar baixa, o campo opcional
não está sendo usado e vale conversar com os operadores antes de torná-lo obrigatório) e,
na fila principal, quanto das rejeições é `conteiner`.

## Decisões em aberto

1. Tornar o motivo obrigatório ao rejeitar? Hoje não: obrigar no primeiro dia arrisca
   marcação no automático. Decidir com a taxa de uso de janeiro.
2. "Descarte no contêiner" deve deixar de contar como rejeição nas métricas oficiais (um
   desfecho próprio)? Este campo dá o número para decidir; a métrica não mudou.
3. Filtro por motivo na lista e coluna no CSV exportado.

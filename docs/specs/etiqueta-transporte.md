# Etiqueta do meio de transporte e duas filas de alerta

Dezembro de 2026. Decisão do Alexandre em 04/12/2026: aprovado em **modo etiqueta**.

## O que é

O detail do funil A (prompt g3) passa a responder, **na mesma chamada do veredito**, como
chegou quem interage com a pilha. Com isso cada alerta ganha uma fila:

| `transport` (resposta do modelo) | `alert_queue` |
|---|---|
| `motor_vehicle` (carro, van, caminhão, moto, triciclo) | `principal` |
| `cart` (carrinho de mão, carroça, reboque, carrinho de mercado) | `principal` |
| `bicycle`, `on_foot`, `none` | `secundaria` |
| sem etiqueta (legado, etiqueta desligada, resposta inválida) | `NULL` |

A fila **só ordena**. Nenhum alerta é escondido, barrado ou deixa de notificar. A etiqueta
não entra na regra do veredito.

## Por quê

O maior problema da pi-cam são os alertas que o operador rejeita (assertividade de 33% a
37%). No histórico da pi-cam-001 (campanha 54, 2.007 eventos de desenho e 2.964 de
conferência), os alertas com veículo motorizado ou carrinho concentram o descarte de
verdade: assertividade projetada de 53% a 82% na fila principal, contra ~37% do funil A
inteiro. A fila secundária fica com catador e manuseio a pé, mas também com cerca de um
terço do descarte real (descarte a pé), por isso ela não pode ser escondida.

O campo é estável entre leituras (37 de 39 iguais; grupo principal contra o resto, 39 de
39) e custa +US$ 0,00005 por evento, porque o detail já roda nesses eventos. O texto da
instrução é o da rodada medida (variante "só transporte"). As perguntas de rastreio do
material ("chegou carregando", "levou", "ficou") ficaram de fora: junto com elas o
veredito fica mais rigoroso e somem confirmadas.

## Risco conhecido: a instrução a mais pode mexer um pouco no veredito

A etiqueta não decide nada, mas o pedido ao modelo ganha uma frase e um campo. Na rodada
medida, 15% dos alertas do conjunto de desenho (18 de 117; IC95% 10% a 23%) e 13% do de
conferência (10 de 77; 7% a 22%) viraram "não" com o campo, contra cerca de 10% quando o
mesmo pedido é só repetido. A diferença cabe na margem, mas pode existir: até uns 5% de
alertas a menos. Os eventos que o detail negou não foram relidos com este texto (com o
texto de quatro perguntas, 2% viraram "sim"). Ao ligar, comparar os alertas por 1.000
eventos com os do funil A sem a etiqueta.

## Como ligar

1. Aplicar a migração `w4x5y6z7a8b9` do backend (colunas `detections.transport` e
   `detections.alert_queue`, as duas nullable, sem backfill).
2. No ambiente do worker: `GEMINI_DETAIL_TRANSPORT_LABEL=true` (no teste,
   `TEST_GEMINI_DETAIL_TRANSPORT_LABEL=true`). Só tem efeito com
   `GEMINI_DETAIL_PROMPT_VERSION=g3`.

A ordem não é crítica: o worker grava a etiqueta por um UPDATE separado, depois do INSERT
do alerta. Sem a migração, o UPDATE falha, o erro vai para o log e o alerta segue sem
etiqueta. Com a variável desligada (padrão), a chamada ao modelo e o banco ficam
exatamente como antes.

Detecção coalescida (várias janelas do mesmo evento): vale a primeira etiqueta; uma
janela seguinte só troca a fila para promover a `principal`.

## O que o operador vê

- Coluna **Fila** na lista de ocorrências (Principal, Secundária ou traço). A coluna só
  aparece quando chega pelo menos um alerta etiquetado; com a etiqueta desligada a tela
  não muda.
- Clicar no cabeçalho **Fila** ordena: principal em cima e, dentro de cada fila, do mais
  recente para o mais antigo. A ordem padrão da lista continua sendo por data.
- API: `GET /detections/search?sort_by=alert_queue` e o filtro opcional
  `alert_queue=principal,secundaria,sem_fila`. Os campos `transport` e `alert_queue` vêm
  em toda detecção.

## Tipo de descarte coerente com a fila

No teste de 18/12/2026, alertas de caminhonete, carro e caminhão saíram com tipo de descarte só
"Pessoa": o modelo respondeu `motor_vehicle` ou `motorist`, palavras fora do mapa do worker. Agora:

- token genérico de veículo vira Carro, Caminhão ou Moto conforme o modelo do veículo e, na falta
  dele, o resumo da evidência da mesma resposta; sem pista, Carro;
- com a etiqueta ligada e descarte confirmado, `cart` acrescenta Carroça e `motor_vehicle`
  acrescenta o veículo quando ele não veio nos tipos. Nenhum tipo é retirado;
- o volume do alerta fica só na primeira linha de infrator, porque o painel soma as linhas.

O pedido ao modelo não mudou. Alertas já gravados não são corrigidos.

## Como medir (produção de janeiro)

Com 3 a 4 semanas de alertas avaliados (~90 por fila), por câmera:

```sql
SELECT alert_queue,
       count(*) FILTER (WHERE status = 'CONFIRMADO') AS confirmadas,
       count(*) FILTER (WHERE status = 'REJEITADO')  AS rejeitadas,
       count(*) FILTER (WHERE status = 'PENDENTE')   AS pendentes
  FROM detections
 WHERE camera_id = :camera AND created_at >= :inicio
 GROUP BY alert_queue;
```

O que olhar: assertividade de cada fila (confirmadas ÷ avaliadas), quantas confirmadas
caem na secundária e alertas por 1.000 eventos. Esperado pelo histórico: principal entre
53% e 82%, secundária perto de 25%.

## Decisões de interface em aberto

1. A ordem **padrão** da lista deve passar a ser pela fila? Hoje não: ordenar tudo pela
   fila põe um alerta principal de três semanas atrás acima de um secundário de hoje. Uma
   opção é "por dia, e dentro do dia pela fila".
2. A notificação (e-mail, WhatsApp, sino) deve dizer a fila?
3. O CSV exportado deve ganhar a coluna Fila?
4. "Descarte no latão" continua sendo rejeitado pelo operador e é a maior rejeição da fila
   principal (18 de 27 no histórico). Vale um desfecho próprio na classificação?
   Desde 19/12/2026 o operador pode marcar o motivo ao rejeitar (`motivo-rejeicao.md`),
   o que dá o número para decidir.

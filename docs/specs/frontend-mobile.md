# SAÍRA no celular

## Decisão de escopo

Alexandre aprovou o pacote A em 06/12/2026. A implementação mantém as URLs existentes, com navegação inferior no celular e consulta de mídia sob demanda. A paginação mantém a URL do filtro e oferece acesso à página anterior e à próxima.

| Pacote | Entrega | Estimativa após a base |
|---|---|---|
| A — Consulta de campo **(recomendado)** | Ocorrências recentes e filtros, detalhe com evidência e mapa externo, link autenticado e lista de câmeras com status e última imagem sob demanda | 2–3 turnos de implementação e 1 de verificação e PR |
| B — Campo + apresentação | Pacote A e uma tela para mostrar resultados do mês e um caso com mídia fictícia identificada como demonstração | 3–4 turnos de implementação e 1 de verificação e PR |

O pacote A permite demonstrar o fluxo a quem já tem acesso. Quando a pessoa ao lado não pode ver evidência real, mantenha a demonstração no conteúdo seguro do pacote B. O QR público, a publicação de imagens e a apresentação com caso real ficam fora dos dois pacotes.

## Quem usa e o que precisa fazer

| Pessoa e contexto | Em até 30 segundos, com sessão ativa |
|---|---|
| Fiscal da EMLURB ou SECAF chegando ao ponto | Filtrar por data, status e câmera ou RPA, conferir local e hora, abrir uma foto e iniciar a rota no mapa do aparelho |
| Gestor em reunião ou visita | Consultar o ponto de interesse rapidamente. Se escolher B, mostrar o mês de referência e um exemplo identificado, sem expor moradores ou placas |
| Alexandre em demonstração ou atendimento | Conferir se um ponto se comunica, identificar o horário da última imagem registrada e enviar o link interno de uma ocorrência para a equipe |

As jornadas são hipóteses para validar com operador. O alvo de 30 segundos começa com a sessão ativa e termina na primeira informação útil. Meça o tempo de reautenticação separadamente e confira que o link volta para a mesma ocorrência.

## Evidência do estado atual

- Leitura de produção em 06/12/2026: 2.969 ocorrências em 133 dias com registros, mediana de 23 e máximo de 52 por dia com registro. Há 79 pendentes e 549 confirmadas. Zero registros nos últimos 30 dias, com a última ocorrência em 28/09. Das 6 câmeras cadastradas, 0 estavam ativas e nenhuma teve checagem de conectividade gravada nas últimas 24 horas.
- Medição de metadados de 60 JPGs locais, sem baixar fotos: mediana de 52.442 bytes, faixa de 52.257 a 52.599 bytes. Amostra de conveniência do volume de uploads. Das 2.969 referências a fotos, 2.958 apontam para S3. O peso das evidências no S3 continua sem medição, então o dado local serve apenas para estimar o custo inicial de snapshots. Se seis fotos tivessem o tamanho da mediana local, seriam cerca de 315 kB.
- O painel de teste abriu a 390 × 844 e a proteção levou ao login. A revisão do código encontrou escala global de 80%, barra lateral fixa, tabela de ocorrências com rolagem horizontal interna e uma ação de câmera que pode pedir uma captura ao equipamento. A lista mobile separa status de câmera do horário da foto.
- As capturas locais a 390 × 844 com dados fictícios confirmaram que os rótulos de filtro da tabela se sobrepõem e que a lista de câmeras fica abaixo de um formulário alto. O MVP precisa resolver as duas telas além do layout comum.
- O build local gerou um JavaScript inicial de 546 kB gzip e uma imagem de exemplo de 8,9 MB, usada no detalhe quando falta foto. Medir os bytes transferidos na primeira consulta e fazer carregamento por rota antes de acrescentar miniaturas. Quando falta evidência em campo, mostrar o estado sem foto.
- Fotos e metadados do vídeo já têm rotas próprias. Histórico baixa dados para gráficos e serve a uma jornada analítica. A navegação principal em campo precisa de dois destinos.

## Telas

### Ocorrências

```text
Ocorrências                        [Conta]
[Recentes]  [Hoje]  [Pendentes]  [Filtros]
Última ocorrência em 28 set
┌─────────────────────────────────────┐
│ Rua Exemplo · Bairro Modelo         │
│ 28 set · 08:42          Confirmada  │
│ Câmera 03 · RPA 6                   │
└─────────────────────────────────────┘
[Carregar mais]
[ Ocorrências ]              [ Câmeras ]
```

Ordem da mais recente para a mais antiga, em grupos paginados de 10. Card inteiro abre o detalhe. Hoje usa o fuso de Recife. Os filtros adicionais são período, status, câmera e RPA. Na primeira abertura, mostrar registros recentes mesmo se forem antigos. Com filtro vazio, mostrar o filtro aplicado e permitir limpar. Em falha, indicar erro e oferecer nova tentativa preservando os filtros. Mostrar texto antes da mídia. Miniaturas entram após medir peso e ganho na identificação, com carregamento restrito ao que estiver visível.

### Evidência

```text
[Voltar]                      [Copiar link]
Confirmada
28 set · 08:42 (Recife)
Rua Exemplo · Bairro Modelo
Câmera 03 · RPA 6
[Carregar foto]   [Abrir mapa]
[Ver vídeo]       (quando disponível)
```

O detalhe usa a URL atual com `detection_id`. Voltar restaura posição e filtros. Foto inicial sob demanda, com abertura em tela cheia. Vídeo sob toque, sem reprodução automática e com estados de indisponibilidade. O link inclui apenas o endereço autenticado da ocorrência. Mapa abre no aplicativo do aparelho, usando coordenadas válidas e sem enviar evidência ou identificador. Se faltarem coordenadas, mostra o endereço em texto.

### Câmeras

```text
Câmeras                         [Atualizar]
1 no ar · 1 sem comunicação · 4 pausadas
Câmera 03 · Bairro Modelo
No ar · comunicação verificada às 08:30
Última foto ontem, às 15:10
[Abrir última imagem]
[ Ocorrências ]              [ Câmeras ]
```

Traga os estados textuais no primeiro carregamento e mostre a hora da checagem. Câmera desativada fica **Pausada**. Checagem recente do monitor informa **No ar** ou **Sem comunicação**. Checagem ausente ou velha vira **Sem leitura recente**. O relógio e a cadência do monitor são do servidor. Ao abrir a última imagem, mostre a hora de captura e o estado sem foto ou falha de carregamento. Atualizar a lista consulta metadados, sem acionar o hardware. A Pi pode comunicar mesmo com imagem antiga.

### Apresentação (pacote B)

```text
Apresentação
[ Mês de referência                   ▾ ]
Ocorrências confirmadas no mês       24
Câmeras com checagem recente          2
[Ver exemplo fictício]
[ Ocorrências ]   [ Câmeras ]   [ Mostrar ]
```

Exiba o período e a hora da última atualização junto dos números. Exemplo fictício, visivelmente identificado e sem endereço exato. Se o mês não tiver casos, mostrar zero e permitir escolher outro mês. Evitar gráficos densos, controles de classificação e pedidos de mídia real nessa tela.

## Depois e só no desktop

| Quando | Função e motivo |
|---|---|
| Depois | Avaliar miniaturas, lista por proximidade e atalho instalável após medir uso e transferência. Localização só mediante pedido e com alternativa por RPA. PWA e notificações precisam de decisão sobre sessão e exposição em aparelho compartilhado. |
| Depois | Validação e descarte precisam de autorização de produto e validação do papel, confirmação de ação e trilha de auditoria. A consulta vem primeiro. |
| Desktop | Histórico analítico, mapas e gráficos completos, exportação, gestão de usuários, rotulagem, zoom e operação de câmera ao vivo. Essas jornadas exigem mais área e têm maior consequência operacional ou consumo de dados. |

## Abordagem técnica

- Mesma aplicação e URLs. Em telas estreitas, navegação inferior com rótulos, conta em menu e retorno nativo do navegador. Use 44 px reais de toque, área segura e altura dinâmica do viewport. Escopo do layout mobile no shell comum e nas rotas aprovadas. Preserve a navegação e o layout desktop.
- Reuse `GET /detections/search`, `GET /detections/{id}`, `GET /detections/{id}/video` e `GET /cameras/{id}/latest-image`. Deixe mapa, galeria, PDF e vídeo fora do carregamento inicial da consulta. Preserve a indicação de mídia indisponível. Verifique a autorização do recurso de mídia antes de lançá-lo no mobile.
- Para status confiável, acrescente um resumo autenticado de câmeras com leitura em lote da última checagem do monitor e sem `rtsp_url`. Preferência por `GET /cameras/status` registrado antes de `/{camera_id}`. Retorne estado, horário da checagem, nome, localização resumida e identificador. Reuse o monitor que já distingue imagem e keepalive. Teste câmera pausada, checagem velha/ausente e Pi conectada sem imagem recente. Se houver B, comece com agregados das rotas de indicadores e só crie um resumo mensal sob medida se a transferência justificar.
- Mantenha guardas de sessão, senha provisória e papéis. Aproveite `next` para voltar à URL interna após o login e cubra também o 401 durante a consulta. Rede intermitente deve oferecer nova tentativa sem perder a tela. Na primeira versão, mídia no cache normal sujeito às regras do servidor, sem armazenamento offline persistente de evidências.
- Meta de verificação em Chrome headless para 360, 390 e 430 px, com controle desktop a 1440 × 900. Checar geometria real dos alvos, elementos cortados, teclado, estado de erro, abrir detalhe pelo link, perda de rede e preservar o desktop. Simular conexão lenta e registrar bytes e tempo até a primeira informação útil com cache frio. Primeira consulta sem foto/vídeo automático e ações de campo em até três toques da tela de entrada. Confirmar os 30 segundos e a legibilidade ao sol com pessoas em campo quando a frota voltar.

## Risco e recomendação

Com a frota pausada, o teste local verifica geometria e comportamento, e a aceitação em campo depende de uma janela com câmera ativa. Usar dados fictícios nas capturas antes/depois e cenários de teste que separem câmera pausada, câmera sem comunicação e status desconhecido. Sem fotos e vídeos automáticos, a pessoa consegue confirmar o local, a hora e o estado antes de pagar o custo da mídia no 4G. O fiscal ganha mais com dois destinos e filtros curtos. Minha recomendação é A e medir uso antes de incluir a apresentação.

## Validação do pacote A

- Chromium verificou ocorrências e câmeras em 360, 390, 430 e 1.440 px. A 390 px, WebKit também passou nas duas telas. Conteúdo e evidências dos testes são fictícios.
- No build final, o JavaScript inicial passou de 546 kB para 139 kB gzip, com carregamento separado das páginas. Com dados fictícios, cache frio, 1 Mb/s de download e 250 ms de latência simulados, a primeira informação apareceu em mediana de 2,73 s em ocorrências e 2,70 s em câmeras, com três execuções por tela. A medida começa com sessão ativa e não inclui tempo de uso humano, servidor real ou download da evidência.
- O resumo de câmera é autenticado, busca em lote a última checagem e usa duas janelas do monitor para distinguir um resultado recente de uma leitura desatualizada. O horário da imagem aparece quando ela é aberta. A interface de campo não solicita novas capturas ao equipamento.

# SAÍRA — Achados do inventário de telas e proposta de correção

Inventário realizado em 11/12/2026 em cópia local isolada (build `VITE_ENABLE_LABELING=true` + API simulada sem dados pessoais reais), cobrindo **94 estados** em **9 jornadas** (computador `1440×900` e consulta de campo real no celular `390×844`) e **111 variantes de componentes** (sendo **55 variantes só de botão**). Cobertura de `esperado.json`: **26/27 (96,3%)** — a única lacuna é `/login/callback`, tela de transição instantânea do Conecta Recife (não ativado pela Prefeitura), que redireciona para `/?error=…` (capturado em `004`).

Placar dos críticos independentes contra o `DESIGN.md`: **11 refazer · 76 ajustar · 7 ok**.
O mobile da direção B (PR #123) concentrou a maioria dos **ok** (`061`, `065`, `067`, `093`), sem rolagem lateral nem erros de console. Os problemas graves concentram-se no **desktop**, na **tela de login** e na **gaveta de notificações**.

---

## Causas que mais pesam (agrupadas por raiz)

### 1. Telas quebradas ou sem saída no desktop (prioridade máxima — 11 estados "refazer")
- **Indicadores (`/indicadores`, `029`):** perdeu a `Sidebar` no desktop (tela órfã sem navegação), exibe chaves em inglês (`reliability`, `speed`), duplica números nos cartões (`94.2% 94,2%`) e deixa 1 cartão órfão na segunda linha.
- **Histórico (`/history`, `027`):** gráficos de pizza/rosca desenham só ~1/6 quando o valor é 100%, e eixo Y mostra decimais (`0.25`) para contagem de ocorrências.
- **Modal "Nova Câmera" (`/settings/cameras`, `092`):** sem rodapé fixo nem scroll interno adequado, corta os botões **Salvar/Cancelar** abaixo da dobra em `1440×900`.
- **Login no celular e desktop (`001`–`004`, `019`):** no celular, o painel esquerdo `w-24` empurra o formulário para a direita e corta o rodapé; no desktop, ao surgir alerta de erro o título "Bem vindo ao SAIRA" some por `overflow-hidden`, e a ilustração usa nome de arquivo com acento NFD (`Versão icone 1.png`) que quebra em servidores sensíveis a codificação. Dois botões principais com glow competem (`Entrar` + `Conecta Recife`).
- **Gaveta de notificações em conflito de camadas (`046`, `053`, `054`, `036`, `049`–`052`):** a `NotificationDrawer` não fecha ao navegar nem bloqueia cliques no fundo, ficando empilhada sobre `/trocar-senha`, `OccurrenceModal`, `CameraImageLightbox` e `CameraDetailsModal`. Além disso, usa **azul fora da paleta** do `DESIGN.md` em todas as telas (bolinha e link "Marcar todas como lidas").
- **Modais de Ocorrências quebrados (`037`, `038`, `049`, `050`):**
  - "Escolher foto" (`037`/`049`): área vazia gigante sem ícone e botão "Aplicar foto" com **texto branco sobre verde-limão** (ilegível; §3 exige texto `ink`).
  - "Adicionar/Cadastrar Infrator" (`038`/`050`/`060`): vários rótulos sem acento (`veiculo`, `residuo`, `Descricao`, `Observacoes`), botão "Cancelar" com borda vermelha e ação principal lavada sem contraste.

### 2. Divergência de identidade e acessibilidade no desktop (explica as 55 variantes de botão)
- **Avatar externo quebrado na `Sidebar` (`pravatar.cc`):** falha em rede isolada e gera imagem quebrada em todas as telas do desktop; trocar por iniciais do usuário no estilo do `FieldMenu` (`ink` + `lime-soft`).
- **Botões principais sem rótulo nem `aria-label`:** em `/users` (`+` usuário) e `/settings/cameras` (`+` câmera), o botão principal verde-limão tem só ícone (o robô só os alcançou por seletor CSS, e leitores de tela não os anunciam).
- **Status fora da tabela 3 do `DESIGN.md`:** "Indeterminado" usa amarelo com texto branco de baixo contraste (a regra é cinza); tabela de Ocorrências (`025`) prioriza UUID em 4 linhas sem miniatura da foto; status de câmeras no desktop usa "Ativa" sem bolinha (a regra é bolinha + "No ar" / "Pausada" / "Sem sinal").
- **Verde-limão como texto sobre branco (proibido na §3):** aparece na legenda "Pessoa" na aba Infratores (`033`).
- **Erros de português recorrentes:** `"ocorrencias"`, `"Reincidencia"`, `"1 novas ocorrências"`, `"veiculo"`, `"Descricao"`, `"Observacoes"`.
- **Checkbox HTML cru em senhas (`006`, `031`, `066`, `090`):** `/definir-senha` e `/trocar-senha` usam `<input type="checkbox">` nativo minúsculo em vez do ícone de olho do login.

### 3. Ajustes pontuais no celular (consulta de campo — direção B)
A base do celular é o ponto mais forte do produto, mas 4 ajustes elevam todas as telas de campo a **ok**:
1. **Detalhe da ocorrência (`062`, `075`, `078`…):** mover a pílula de status para fora do canto da foto (hoje tapa o selo/timestamp da câmera), adicionar ícone de ampliar e exibir o nome da câmera nos dados.
2. **Lightbox da foto (`070`, `081`, `083`…):** adicionar legenda discreta (endereço/hora) e mover "Fechar foto" para a base (alcance do polegar).
3. **Filtros (`068`, `069`, `073`–`079`):** incluir botão **Limpar** visível na faixa de filtros ativos, mostrar o nome real da câmera (não "Câmera selecionada") e contador no chip "Filtros".
4. **Estados de erro/vazio e Câmeras (`063`, `064`, `071`, `088`, `089`, `094`):** adicionar ícone e botão `lime` nos erros de rede, ícone/ação no vazio de câmeras, 2 linhas para nomes de câmera na grade e bolinhas coloridas na legenda de saúde do Resumo.

---

## Proposta de frente de correção (`saira-correcoes-inventario`)

Criar uma frente dedicada em branch nova a partir de `origin/develop` (sem mexer em produção sem aprovação), executando em 4 ondas na ordem de maior impacto visual/funcional:

1. **Onda 1 — Bugs estruturais e camadas (~4% da semana):** recolocar `Sidebar` e corrigir cards/tradução em `/indicadores`; corrigir gráficos de `/history`; fixar rodapé do `CameraModal`; fechar `NotificationDrawer` ao navegar/abrir modal e trocar o azul pela paleta do `DESIGN.md`; corrigir layout mobile e asset do `/login`.
2. **Onda 2 — Modais e tabela de Ocorrências no desktop (~4% da semana):** corrigir contraste do botão "Aplicar foto" e vazio do modal de frames; padronizar `Indeterminado` (cinza) e identificar a ocorrência no `ClassifyConfirmationModal`; corrigir acentos e botões nos modais de Infrator; substituir UUID por miniatura/ID curto na tabela `/detections`.
3. **Onda 3 — Padronização de componentes e acessibilidade no desktop (~3% da semana):** trocar avatar externo da `Sidebar` por iniciais locais; pôr rótulo + `aria-label` nos botões `+` de Usuários e Câmeras; padronizar status de câmera (bolinha + "No ar") e remover verde-limão sobre branco em Infratores; trocar checkbox cru por ícone de olho em `/definir-senha` e `/trocar-senha`; consolidar botões para reduzir as 55 variantes.
4. **Onda 4 — Polimento da consulta de campo no celular + re-inventário de validação (~3% da semana):** ajustes de detalhe, lightbox, botão Limpar nos filtros e estados de erro/vazio; rodar `mobile_viewports.py` + `inventario_telas.py` novamente para comprovar queda dos "refazer" a zero.

**Estimativa total:** ~14% da cota semanal (1 a 2 turnos noturnos em Codex ou Gemini, com validação final por crítico independente).

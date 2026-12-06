# DESIGN.md: SAÍRA

Padrão visual do painel do SAÍRA (`services/frontend`). **Todo agente que criar ou mudar uma tela lê este arquivo antes** e confere a tela pronta contra a lista do fim ("Crítica visual").

Origem: levantado em 06/12/2026 a partir do código (desktop, tela de login e versão mobile do PR #121). O que já existe no código está como **regra**. O que ainda não existe está marcado como **(proposta)** e só vira regra depois que o Alexandre escolher a direção visual do mobile.

## 1. Produto e quem usa

O SAÍRA detecta descarte irregular de lixo por câmeras no Recife e mostra as ocorrências para a Prefeitura (EMLURB, SECAF, SEOPS).

| Quem | Onde | O que precisa em segundos |
|---|---|---|
| Operador | Na mesa, no computador, o dia todo | Triar ocorrências: ver a evidência, confirmar ou rejeitar |
| Fiscal | Na rua, no celular, 4G fraco, sol, uma mão | Achar a ocorrência, ver a foto, chegar no local |
| Gestor da secretaria | Em reunião ou visita, no celular ou no projetor | Mostrar que o sistema funciona: números, um caso real |

A **evidência (foto ou vídeo) é o centro de tudo**. Uma ocorrência sem a imagem na frente é só um endereço.

## 2. Personalidade

- **Tecnologia urbana, confiável, sem burocracia.** Não é sistema de repartição pública cinza nem app de startup colorido.
- Escuro com verde-limão é a assinatura: o pássaro do logo, o menu lateral e o login. O verde-limão é **destaque**, não fundo de tudo.
- Calmo e direto: a informação importante (status, foto, local) salta; o resto fica em segundo plano.

## 3. Cores

### Base (regra)

| Token | Valor | Uso |
|---|---|---|
| `ink` | `#1a1a1a` | Menu lateral, barra de navegação do celular, texto principal |
| `ink-login` | `#1e1e1d` | Fundo da tela de login (com os gradientes sutis) |
| `surface` | `#ffffff` | Cartões, tabelas, modais |
| `canvas` | `#f8f9fa` | Fundo da área de conteúdo |
| `muted` | `#f3f4f6` | Campos de filtro, fundos secundários |
| `line` | `#e5e5e5` / `#e5e7eb` | Bordas finas de cartão e divisórias |
| `text-2` | `#6b7280` | Texto de apoio (data, bairro) |

### Destaque (regra)

| Token | Valor | Uso |
|---|---|---|
| `lime` | `#ccff33` | Ação principal (botão de exportar, página ativa), item ativo da navegação |
| `lime-hover` | `#b8e62e` | Passar o mouse ou tocar na ação principal |
| `lime-soft` | `#d9f99d` | Texto de destaque sobre o escuro ("SAIRA" no login, ícone ativo) |
| `lime-tint` | `#e9fbc0` | Fundo de seleção leve sobre o claro |

Verde-limão **nunca** como cor de texto sobre fundo claro: não tem contraste. Sobre o claro, ele é fundo de botão, com texto `ink`.

### Status da ocorrência (regra; mesmas cores em todas as telas)

| Status | Fundo | Texto | Barra lateral do cartão (proposta) |
|---|---|---|---|
| Pendente | `orange-100` | `orange-500`, melhor `orange-700` no celular | `#f97316` |
| Confirmado | `green-100` | `green-500`, melhor `green-700` no celular | `#22c55e` |
| Rejeitado | `red-100` | `red-500`, melhor `red-700` no celular | `#ef4444` |
| Indeterminado | `gray-100` | `gray-600` | `#9ca3af` |

Status da câmera: **no ar** = verde, **pausada** = cinza, **sem sinal** = vermelho, sempre com bolinha de cor **e** palavra (cor sozinha não basta).

## 4. Tipografia

- Hoje é a fonte do sistema (sem fonte própria). **(proposta)** Inter ou Geist via `@fontsource`, só os pesos 400, 500, 600 e 700, se o ganho visual compensar ~30 kB no 4G.
- Escala usada: `text-xs` (12) apoio, `text-sm` (14) corpo do painel, `text-base` (16) corpo no celular, `text-xl`/`text-2xl` títulos de tela, `text-3xl` números de destaque.
- Pesos: `font-semibold` para títulos e nomes, `font-medium` para rótulos, `font-bold` só em número de destaque e no título da tela.
- Números (contagem, horário) com `tabular-nums`.
- No celular, texto de corpo nunca abaixo de 14 px; o que se lê na rua (endereço, status) em 16 px.

## 5. Forma, espaço e profundidade

- Raios: `rounded-xl` (12 px) em cartões e campos, `rounded-2xl` (16 px) em cartões grandes e tabelas, `rounded-full` em chips, status e botões de ícone. Botão retangular com `rounded-lg` está fora do padrão: usar `rounded-xl` ou `rounded-full`.
- Espaço em múltiplos de 4: `gap-2`/`gap-3` dentro de um componente, `gap-4`/`p-4` entre cartões no celular, `p-6` no desktop.
- Sombras: `shadow-sm` em cartão sobre `canvas`; `shadow-lg`/`shadow-2xl` só em modal e toast. Borda fina `line` **ou** sombra leve, não as duas fortes.
- Ícones: `lucide-react`, traço 2, 20 px no celular e 16–18 px em tabela.

## 6. Componentes

- **Botão principal:** fundo `lime`, texto `ink`, `rounded-xl` ou `rounded-full`, altura de 44 px ou mais no celular. Um só por tela.
- **Botão secundário:** fundo `surface` com borda `line` **ou** fundo `muted` sem borda; texto `ink`. O botão de contorno cinza escuro do mobile do PR #121 está fora do padrão.
- **Botão de ícone:** círculo de 32 px (desktop) ou 44 px (celular), borda `line`, ícone `text-2` que ganha a cor da ação no hover.
- **Chip de filtro:** `rounded-full`, `muted` quando inativo, `ink` com texto `lime-soft` quando ativo, rolagem lateral se não couber.
- **Cartão de ocorrência no celular (proposta):** miniatura da evidência à esquerda (64–80 px, `rounded-lg`) ou em cima (16:9); endereço em 16 px semibold; bairro, RPA e horário em `text-2`; status como pílula colorida; o cartão inteiro é o alvo de toque.
- **Navegação do celular:** barra inferior `ink`, ícone e rótulo `lime-soft` no item ativo, área segura do iPhone respeitada (já existe em `index.css`).
- **Estados:** todo bloco que carrega tem esqueleto cinza (não só o texto "Carregando…"); vazio tem ícone, uma frase e a ação que resolve; erro diz o que houve e tem "Tentar de novo".

## 7. Padrões para o celular

- **Imagem primeiro:** na lista e no detalhe, a evidência aparece sem precisar tocar em "Abrir foto".
- Cabeçalho da tela fixo e enxuto: título, contagem ("12 hoje") e no máximo uma ação.
- Ações do detalhe (mapa, foto, vídeo, link) agrupadas numa barra ou grade de ícones com rótulo, não em botões soltos empilhados.
- Abrir no mapa do celular ("Como chegar") é ação de destaque no detalhe para o fiscal.
- Feedback de toque (`active:scale-[0.98]` ou mudança de fundo) em tudo que é tocável.
- Sem rolagem lateral; alvo de toque de 44 px ou mais; texto legível ao sol (contraste AA no mínimo, AAA em status e endereço).

## 8. Não fazer

- Tela de HTML cru: botão com contorno cinza, texto preto solto e nada de cor de status.
- Verde-limão em área grande no fundo claro, ou como texto no claro.
- Mais de um botão principal por tela.
- Dado pessoal (placa, rosto, nome de infrator) em captura commitada: usar dados fictícios.
- Biblioteca de componentes nova sem motivo escrito no PR (o peso no 4G conta).

## 9. Crítica visual (conferir antes de dizer "pronto")

Tirar print em **390×844** e **1440×900** e responder, olhando o print, não o código:

1. Em 3 segundos dá para saber o que é a tela e qual é a ação principal?
2. A evidência (foto) aparece sem toque extra onde ela importa?
3. Status tem cor **e** palavra, nas cores da tabela 3?
4. As cores, os raios e os botões seguem as seções 3, 5 e 6? Algum elemento parece HTML sem estilo?
5. Hierarquia: título > informação principal > apoio, com tamanhos e pesos diferentes?
6. Estados de carregando, vazio e erro estão desenhados?
7. Alvos de toque de 44 px ou mais, sem rolagem lateral e com contraste AA?
8. A tela parece da mesma família do login e do desktop?

Qualquer "não" volta para ajuste antes do PR.

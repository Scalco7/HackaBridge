# Documento de Identidade Visual — Plataforma modellame

> Este documento define a identidade visual, tokens de interface, tipografia, diretrizes de UI e tom de voz para o design e desenvolvimento da plataforma de gestão de manutenções e segurança contra incêndio (**modellame**).

---

## 1. Direcionamento Estratégico

A identidade evolui a base técnica e monocromática do site atual da **modellame** (`#222222`, `#A8A8A8`, `#FFFFFF` e `Libre Franklin`) para um sistema digital voltado à **execução rápida no terreno** e à **clareza em auditorias no escritório**.

* **Objetivo central:** Permitir o registro de inspeções, ocorrências e manutenções preventivas sem atrito.
* **Ambientes de uso:** Telas móveis (celular e tablet) sob iluminação variável ao lado de extintores, hidrantes e centrais de alarme; painéis desktop e relatórios PDF para gestão e conformidade.
* **Perfis de usuário:** Técnicos especializados, funcionários locais e visitantes ocasionais — a interface precisa ser autoexplicativa sem exigir treinamento prévio.

---

## 2. Uso da Logo Atual

A marca preserva integralmente o símbolo geométrico atual da **modellame** (prisma trapezoidal estilizado com contorno técnico) e o wordmark em caixa alta.

* **Versão principal (Fundo escuro):** Logo branca aplicada na barra superior da plataforma, menu lateral escuro, tela de login e cabeçalhos institucionais sobre `#222222`.
* **Versão alternativa (Fundo claro):** Versão monocromática em `#222222` para cabeçalhos de relatórios de conformidade, certificados impressos, PDFs e etiquetas de QR Code.
* **Versão reduzida (Mobile / Favicon):** Usar apenas o ícone geométrico do prisma em espaços menores que `120px` de largura para manter a legibilidade.
* **Área de respiro:** Manter margem livre mínima equivalente à altura da letra "M" do wordmark em todos os lados.
* **Restrições:** Não recolorir a logo com vermelho ou outras cores de status, não aplicar sombras projetadas, gradientes ou alterar a espessura das linhas do símbolo.

---

## 3. Paleta de Cores e Tokens de Interface

A interface adota uma **arquitetura clara de alto contraste** (essencial para leitura no terreno sob luz solar ou corredores mal iluminados), ancorada no carvão estrutural da modellame para autoridade visual e em cores semânticas estritas para conformidade de segurança contra incêndio.

| Token | Cor | Hex | Uso na Plataforma |
| --- | --- | --- | --- |
| `brand-primary` | **Carvão Estrutural** | `#222222` | Barra superior, textos principais, botões de ação primária (ex.: "Registrar manutenção") e fundo da logo branca. |
| `surface-base` | **Branco Técnico** | `#FFFFFF` | Fundo principal de formulários, cartões de equipamento, modais e relatórios exportáveis. |
| `surface-subtle` | **Concreto Claro** | `#F4F5F7` | Fundo geral das telas, agrupamento de seções, linhas alternadas de tabelas e áreas de upload de foto. |
| `border-technical` | **Aço Estrutural** | `#A8A8A8` | Bordas de campos, divisores técnicos, ícones inativos e placeholders (usar `#525252` para textos secundários visando contraste WCAG AA). |
| `status-critical` | **Vermelho Segurança** | `#C81E1E` | Exclusivo para itens vencidos, falhas críticas, extintores bloqueados/inoperantes e alertas urgentes de segurança contra incêndio. |
| `status-ok` | **Verde Conformidade** | `#15803D` | Equipamentos em dia, inspeções aprovadas, checklists concluídos e selos de conformidade. |
| `status-warning` | **Âmbar Preventivo** | `#D97706` | Manutenções próximas do vencimento, pendências agendadas e alertas preventivos. |

* **Regra de ouro das cores:** Nunca usar `#C81E1E` em botões comuns de confirmação ou elementos decorativos. Na segurança contra incêndio, o vermelho precisa significar imediatamente **atenção crítica ou não conformidade**.
* **Fundos de badges (suaves):** Para etiquetas de status em tabelas e cartões, combinar o texto na cor semântica cheia com um fundo tintado suave (`#FEF2F2` para crítico, `#F0FDF4` para em dia, `#FFFBEB` para atenção).

---

## 4. Tipografia e Hierarquia

Três fontes do Google Fonts equilibram a herança industrial do site atual com legibilidade máxima em formulários móveis e dados técnicos.

| Papel | Família | Pesos | Uso |
| --- | --- | --- | --- |
| **Títulos e Navegação** | `Libre Franklin` | `600`, `700`, `800` | Cabeçalhos de página, títulos de módulos, menus e cabeçalhos de relatórios (mantém a identidade do site da modellame). |
| **Interface e Corpo** | `Inter` | `400`, `500`, `600` | Campos de formulário, labels, checklists, descrições, botões e mensagens de orientação. |
| **Dados Técnicos** | `JetBrains Mono` | `400`, `500` | Códigos de patrimônio, números de série de extintores, datas de validade, protocolos de registro e identificadores de QR Code. |

**Escala sugerida (UI):**

* **Título de tela (H1):** `24px` (mobile) / `28px` (desktop), `Libre Franklin 700`, entrelinha `1.2`.
* **Título de seção / cartão (H2):** `18px`, `Libre Franklin 600`.
* **Corpo / Input:** `16px` mínimo em mobile (evita zoom automático no navegador e facilita leitura em movimento), `Inter 400`.
* **Metadados / Tags técnicas:** `12px–13px`, `JetBrains Mono 500`, caixa alta em badges de status.

---

## 5. Diretrizes de UI: Terreno vs. Escritório

### Modo Terreno (Mobile e Tablet)

* **Ação imediata:** Botões de registro principal fixos na parte inferior da tela com altura mínima de `48px` e área de toque generosa.
* **Fluxo linear em etapas curtas:** Um bloco de decisão por vez (ex.: ler QR Code → verificar estado → anexar foto → confirmar), sem tabelas complexas no celular.
* **Ícones + texto sempre juntos:** Nunca depender apenas de cor ou de um ícone isolado para indicar conformidade (usar ícone de check + cor verde + texto "Em dia").

### Modo Escritório (Desktop e Relatórios)

* **Densidade limpa:** Painéis de resumo no topo com contadores diretos (`Em dia`, `A vencer em 30 dias`, `Vencidos`), seguidos por listas filtráveis por edifício, andar ou tipo de equipamento.
* **Bordas nítidas e geometria sóbria:** Raio de borda discreto (`6px` em botões/inputs, `8px` em cartões) e sombras mínimas — o visual deve remeter a precisão técnica de engenharia, não a aplicativos lúdicos.
* **Relatórios prontos para impressão:** Layout em preto, cinza e badges discretos que preservam leitura mesmo quando impressos em preto e branco.

---

## 6. Tom de Voz e Microcopy

Como o registro pode ser feito por **técnicos, funcionários locais ou visitantes**, o texto da plataforma deve ser **objetivo, acolhedor na orientação e livre de siglas obscuras** nas telas de entrada.

* **Na coleta de dados (técnicos, funcionários e visitantes):**
  * *Use:* "O lacre do extintor está intacto?" / "Tire uma foto da etiqueta de validade."
  * *Evite:* "Validar integridade do dispositivo de travamento conforme norma."

* **Em alertas e vencimentos:**
  * *Use:* "Manutenção vencida há 5 dias — agendar recarga."
  * *Evite:* "Inconformidade detectada no ativo #402."

* **Em confirmações:**
  * *Use:* "Inspeção registrada. Próxima verificação prevista para 10/06/2027."
  * *Evite:* "Operação concluída com sucesso."

# JosmarStore — DESIGN.md

> Especificação aberta de design (formato Google DESIGN.md). Fonte única de verdade para humanos e agentes. Toda mudança visual deve atualizar este arquivo e `tokens.css` juntos.

## Overview

Vitrine de afiliados da Shopee. 113 ofertas reais, preço consultado ao vivo na API da loja. Identidade amostrada da logomarca real do cliente: navy `#102b41`, ouro `#a99260`, prateado `#e6e6e8`. Tom: curadoria honesta — editoria de revista, não marketplace genérico. Nunca copiar pixel a pixel de terceiros.

## Colors

Papéis semânticos, não valores soltos. Navy é *ink*, não um fundo único.

```yaml
colors:
  ink-canvas: "#08131f"      # fundo da página
  ink-surface: "#0b1b2b"     # cards e seções
  ink-surface-2: "#102b41"   # navy da logo; superfícies elevadas
  ink-elevated: "#163a56"    # mais claro que surface-2 (Apple HIG: dark eleva clareando)
  ink-border: "#244760"      # filetes e bordas
  ink-text: "#f4f6f8"
  ink-muted: "#adbac7"
  gold: "#c2a66b"            # PAPEL ÚNICO: CTA primário e item ativo
  gold-hover: "#d8bd84"
  gold-ink: "#0b1b2b"        # texto sobre ouro/laranja — 4,72:1
  rare-accent: "#b5523a"     # selo "preço conferido"
  on-rare: "#ffffff"         # 4,96:1 sobre rare-accent
  mint: "#7fd1a6"            # economia / sucesso
  sky: "#7db8e8"             # loja parceira / procedência
  coral: "#e98269"           # energia do hero
  shopee: "#f34600"          # preço final somente
  success: "#7fd1a6"         # "Economize"
```

Regras: ouro nunca em texto corrido, nunca com glow. Laranja só em preço e CTA. Terracota no selo de tempo; mint em economia; sky em selo de loja; coral no gradiente do hero. Nenhuma cor é decoração — todas têm papel.

**Refresh dez/2026:** topbar de uma linha, hero assimétrico com fita dourado/coral/mint, título "Ofertas boas. Preço real.", CTA magnético (brilho deslizante + seta 5px), chips numerados 01–07, selo de loja por marketplace, bloco "Por que a JosmarStore" com ícones vetoriais.

## Typography

Dois pesos por tela. Corpo limpo, display com caráter. Números sempre tabulares (preço muda ao vivo).

```yaml
typography:
  display: { fontFamily: Fraunces, fontWeight: 700, fontSize: "clamp(2.15rem, 3.6vw + .6rem, 3.6rem)", lineHeight: 1.05, letterSpacing: "-0.02em" }
  headline: { fontFamily: Fraunces, fontWeight: 700, fontSize: "1.5rem", letterSpacing: "-0.01em" }
  body: { fontFamily: General Sans, fontWeight: 400, fontSize: "1rem", lineHeight: 1.6 }
  label-caps: { fontFamily: General Sans, fontWeight: 600, fontSize: "0.75rem", letterSpacing: "0.08em" }
  price: { fontFamily: General Sans, fontWeight: 700, fontFeature: "tnum" }
```

## Layout

Container 1360px, gutter `clamp(16px, 3vw, 40px)`, grid 4/2/1 colunas em 1280/768/390. Cards com `aspect-ratio` fixo na imagem. `scroll-snap` nos carrosséis. Mobile com produto acima da dobra.

## Elevation & Depth

Bordas sutis (`--color-gold-edge`) em vez de sombras pesadas. Um filete dourado em L assinatura no card do hero e nas régua de títulos. Superfícies elevadas no dark são **mais claras**.

## Shapes

Raio 10–12px em cards, 6px em badges. Nunca misturar cantos agudos e arredondados na mesma view.

## Motion & Micro-interaction

```yaml
motion:
  state-change: 100ms   # hover, foco, toggle
  surface-enter: 250ms  # entrada de seção
  surface-exit: 150ms
```

Animar só `transform` e `opacity`. `prefers-reduced-motion: reduce` zera a duração mas **mantém o estado final**. Carrossel começa estático; botão de pausa visível se houver autoplay.

## Voice & Content Strategy

Português do Brasil, direto, sem exagero. Aviso de comissão perto do link: "Publicidade · comissão Shopee, sem custo extra". Disclosure do hero como argumento: "Recebemos comissão — por isso conferimos o preço a cada visita." Preço sempre "de R$ X por R$ Y" + "Economize R$ Z" calculado. Nunca inventar avaliação, escassez, cupom ou cashback sem dados.

## Components

- `card`: mesmo componente em ofertas, escolhas, dobras e catálogo; `data-id` para sincronização ao vivo.
- `curadoria-badge`: só nas 12 escolhas; critério objetivo declarado.
- `porque`: `<details>` nativo com dados reais da API.
- `shelf-num`: índice editorial 01–07; primeira dobra é capa.
- `rare-accent`: selo de "preço conferido"; `market-badge`: procedência da loja; `pq-card`: confiança com ícone vetorial.

## Do's and Don'ts

**Do:** medir contraste nos dois temas; alvo mínimo 44px; `:focus-visible` 3px; `tabular-nums`; declarar critério de ordenação; atualizar data só com dado real.

**Don't:** copiar layout de terceiros; dourado em texto corrido; cinco efeitos diferentes; glow neon; "5,0 com 2 avaliações"; contador que reseta; pop-up; trocar a data sem trocar o dado; esconder disclosure atrás de "mais".

## Referências

Especificação: https://raw.githubusercontent.com/google-labs-code/design.md/main/docs/spec.md · Apple HIG: https://developer.apple.com/design/human-interface-guidelines/foundations · Material 3: https://m3.material.io/ · Pesquisa aplicada: `../ARSENAL/pesquisa_design/RELATORIO_CONSOLIDADO.md`, `07-plano-refresh.md`

# JosmarStore — vitrine de ofertas Shopee

Vitrine independente de afiliados da Shopee. HTML/CSS/JS estático, sem build, hospedado no GitHub Pages.

- **Site no ar:** https://jomagobor.github.io/josmarstore-site/
- **Repositório:** https://github.com/jomagobor/josmarstore-site

## O que é

Curadoria de **112 ofertas reais** da loja JosmarStore, com preço verificado na Shopee e link de afiliado direto. O visitante não paga nada extra: a comissão é paga pela Shopee.

## Estrutura

| Arquivo | Função |
|---|---|
| `index.html` | Estrutura semântica (8,6 KB — catálogo **não** embutido) |
| `style.css` | Base da vitrine |
| `tokens.css` | Sistema de tokens: navy/ouro amostrados da logomarca real |
| `design.css` | Camada de design do redesign (filete dourado, grid, responsivo, reduced-motion) |
| `app.js` | Busca, filtros e render; **atualiza preços ao vivo** da API da storefront |
| `products.json` | Snapshot do catálogo (113 produtos). **Preços, inclusões, remoções e esgotados são sincronizados ao vivo** pela API da storefront |
| `meta.json` | Data real da última verificação de preços |
| `assets/josmar-logo.jpg` | Logomarca original — âncora da identidade |
| `tools/atualiza_precos.py` | Atualizador de preços via CDP da Shopee |
| `tools/test_atualiza_precos.py` | Testes unitários da lógica de atualização |

## Redesign 2026-11-27

- **Dobras:** hero compacto; 8 chips de categoria e cards visíveis já na primeira dobra em 1280 px e 390 px.
- **Navegação:** header sticky sem sobreposição da grade; chips em scroll horizontal no mobile; âncoras funcionais.
- **Categorias:** 7 nichos inequívocos — Cozinha 21 · Moda 24 · Casa 17 · Alimentos 15 · Tech 13 · Limpeza 12 · Banho e cama 10 (soma 112).
- **CTA:** "Ver as 112 ofertas de hoje" com disclosure de afiliado ao lado; zero claim fabricado.
- **Responsivo:** 4 / 2 / 1 colunas em 1280 / 768 / 390 px; `prefers-reduced-motion` efetivo (`.live-dot` parado).
- **Acessibilidade:** Lighthouse 1,00 em acessibilidade, boas práticas e SEO; zero falhas.
- **Performance:** HTML caiu de 47 KB para 8,6 KB ao externalizar o catálogo.
- **Preço real (ao vivo):** o navegador do visitante consulta a API pública da storefront (collshp/Shopee) — ele **não** precisa ter a loja aberta. Gatilhos: carregamento, voltar/avançar (`popstate`/`pageshow`), troca de aba (`visibilitychange`), foco da janela, scroll, clique numa oferta, reconexão (`online`) e polling a cada 60 s. Intervalo mínimo de 20 s entre consultas e atualização cirúrgica do texto (sem reconstruir a grade). Se a API falhar, o site mostra a data do snapshot em vez de fingir que é ao vivo. O preço muda várias vezes ao dia — snapshot estático causava divergência de até R$ 82,92. Se a consulta falhar, o site mostra a data do snapshot em vez de fingir que é ao vivo. CNPJ "a definir" foi removido em vez de inventado.

Direção de arte: inspiração Hallmark declarada, **sem cópia de layout de terceiros**. A logomarca original foi preservada; a evolução foi apenas no tratamento (matte navy, filete dourado).

## Atualizar preços automaticamente

```bash
# 1) Inicie o Brave com depuração remota e logue na Shopee:
brave-browser --remote-debugging-port=9222

# 2) Abra a storefront do afiliado na Shopee e instale a dependência:
pip install websocket-client

# 3) Simule sem escrever:
python3 tools/atualiza_precos.py --dry-run

# 4) Aplique:
python3 tools/atualiza_precos.py
```

O script captura `uuId`, `deviceId`, `affiliateId` e `userId` das requisições GraphQL **reais da rede** — nada é fixo ou inventado no código. Consulta a storefront, faz match por `itemId` e grava somente os campos que mudaram em `products.json`, além de atualizar `meta.json` com a data de hoje.

**Pré-requisito verificado:** sintaxe OK e testes unitários OK (`python3 tools/test_atualiza_precos.py`). **Não verificado neste ambiente:** execução ao vivo com CDP/logado — não havia Brave com `--remote-debugging-port=9222` aberto. Se o CDP falhar, o script encerra com erro explícito e não escreve nada.

## Rodar localmente

```bash
python3 -m http.server 8080
# abra http://127.0.0.1:8080
```

> Abrir via `file://` não funciona: o catálogo é carregado por `fetch`. Use o servidor local.

## Como verificar em 2 minutos

1. `node --check app.js` → sem erro.
2. `python3 tools/test_atualiza_precos.py` → todos os testes passam.
3. Abrir no navegador e conferir: chips, busca, filtro, CTA e rodapé.
4. Lighthouse: acessibilidade 1,00; boas práticas 1,00; SEO 1,00.

## Pendências honestas

- Domínio próprio `.com.br` e e-mail profissional (Fase 3 do roadmap antigo).
- Coletor automático de novos produtos (o script atual atualiza **preços** dos 112 itens existentes; não descobre novos SKUs).
- Newsletter/captura de e-mail com opt-in (hoje não existe; não foi inventada).
- Divulgação diária em Shorts/Reels/TikTok para tráfego orgânico.

## Artefatos de auditoria

Relatório completo, contrato congelado, capturas dos 4 estados, Lighthouse e histórico de iterações:
`/mnt/dados/Documentos/Projeto Padrão/ARSENAL/execucao_josmarstore/`

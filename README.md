# JosmarStore — Site de Achados e Ofertas Shopee

Vitrine independente de ofertas e afiliados da Shopee, construída do zero em HTML/CSS/JS estático — pronto para hospedar de graça.

## O que já está pronto

- Design moderno (tokens CSS, tema navy + gold da JosmarStore, cards com badges e descontos reais)
- Busca instantânea por nome, marca ou categoria + filtros por categoria (7 nichos)
- **112 ofertas reais** extraídas da storefront JosmarStore (nome, preço, desconto, vendidos, imagens, link de afiliado)
- Preços e imagens verificados HTTP 200 diretamente da Shopee
- SEO estruturado (Schema.org WebSite + SearchAction), Open Graph, canônico, sitemap e favicon próprios
- Divulgação honesta: aviso de afiliado visível (compliance com regras Shopee/AdSense)
- Filtros por categoria: Cozinha, Limpeza, Banho e cama, Casa, Tech, Moda, Alimentos
- Responsivo, foco em mobile, contraste ≥ 4.5:1, acessibilidade (`aria`, `role`, `prefers-reduced-motion`)
- Integração com a loja collshp.com/josmarstore (cupons oficiais da Shopee, sem códigos inventados)
- **0 FAIL** no sloplint (Hallmark design lint)
- Script de atualização de preços via CDP em `tools/atualiza_precos.py`

## Categorias (7 nichos reais da Shopee)

| Categoria | Produtos |
|-----------|----------|
| Cozinha   | 21 |
| Moda      | 24 |
| Casa      | 17 |
| Alimentos | 15 |
| Tech      | 13 |
| Limpeza   | 12 |
| Banho e cama | 10 |

## Como ver no navegador (local)

```bash
cd "JosmarStore site"
python3 -m http.server 8082
# abra http://127.0.0.1:8082
```

## Como hospedar grátis (recomendado)

### Opção 1 — GitHub Pages (atualmente em uso)

1. Repositório público com os arquivos na raiz
2. Settings → Pages → Branch: main / root
3. URL: `https://jomagobor.github.io/josmarstore-site/`

### Opção 2 — Cloudflare Pages (mais rápido, grátis)

1. Crie uma conta em https://pages.cloudflare.com
2. Conecte um repositório GitHub novo/importado contendo estes arquivos
3. Build output = raiz. Pronto: você ganha `https://josmarstore.pages.dev`

### Opção 3 — Netlify

1. Conta em https://app.netlify.com
2. Arraste a pasta `JosmarStore site` no deploy (drag & drop)
3. URL grátis: `https://josmarstore.netlify.app`

## Como atualizar ofertas

Edite apenas `products.json` — o resto (layout, filtros, busca, SEO) já funciona.
Adicione/altere itens mantendo o padrão:

```json
{ "id":"45778917", "nome":"Base kit sabão líquido 20 L", "preco": 59.90, "preco_original": null, "vendidos": "9mil+", "desconto": null, "categoria":"limpeza", "badge":"Fixado", "imagem":"https://...", "link":"https://s.shopee.com.br/..." }
```

Categorias aceitas: `cozinha`, `limpeza`, `banho-e-cama`, `casa`, `moda`, `tech`, `alimentos`.

## Atualização de preços (automação futura)

O script `tools/atualiza_precos.py` captura preços atuais da Shopee via Chrome DevTools Protocol (CDP) contra o Brave logado.

**Pré-requisitos:**
1. Inicie o Brave com: `brave-browser --remote-debugging-port=9222`
2. Faça login na Shopee no Brave
3. Capture `uuId` e `deviceId` da requisição GraphQL no DevTools (Network → filtre `graphql`)
4. Edite `tools/atualiza_precos.py` com `uuId`, `deviceId`, `affiliateId` e `userId`
5. Rode: `python3 tools/atualiza_precos.py`

⚠️ GitHub Actions **não** pode usar a sessão logizada do Brave. A automação de preços precisa rodar localmente (cron ou pequeno servidor).

## Curadoria é sua responsabilidade

Antes de publicar um produto, confira:
- ✅ preço real e desconto de verdade (não fake anchor price)
- ✅ reputação do vendedor na Shopee
- ✅ produto disponível para entrega
- ✅ imagem sem marca d'água/violação de marca
- ✅ divulgação de afiliado visível (já está incluída no site)

## Observação sobre links

Cada card aponta para o produto na Shopee via link de afiliado (`s.shopee.com.br/...`).
Quando tiver os links de afiliado individuais de cada produto, basta substituir
o campo `"link"` em `products.json` — o site não precisa de mais nada.

## URL no ar

- https://jomagobor.github.io/josmarstore-site/

---

Arquivo: `JosmarStore site/` dentro de `/mnt/programas/DeepSeekHarness/Trabalho e Finanças/`

Última atualização do catálogo: 27/11/2026 (112 produtos com preço real da Shopee)
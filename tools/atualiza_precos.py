#!/usr/bin/env python3
"""
Atualiza preços dos produtos no products.json a partir da Shopee via CDP.

Requisitos:
  - Brave iniciado com --remote-debugging-port=9222
  - Usuário logado na Shopee no Brave
  - websocket-client instalado (pip install websocket-client)

Uso:
  python3 tools/atualiza_precos.py
"""
import json
import sys
import time
import urllib.request
import websocket

CDP_PORT = 9222
CDP_URL = f"http://127.0.0.1:{CDP_PORT}"
PRODUCTS_PATH = "products.json"

# GraphQL query da Shopee (mesma usada na página da storefront)
GQL_QUERY = """query StorefrontProductListQuery(
  $affiliateMeta: AffiliateMetaInput!,
  $cid: String!,
  $uuId: String!,
  $deviceId: String!,
  $language: String!,
  $page: PageInput!,
  $sortType: String!
) {
  storefrontProductList(
    affiliateMeta: $affiliateMeta
    cid: $cid
    uuId: $uuId
    deviceId: $deviceId
    language: $language
    page: $page
    sortType: $sortType
  ) {
    items {
      itemCard {
        itemCardDisplayedAsset {
          displayPrice { price }
          soldCount { text }
          discountTag { discountText }
        }
        itemData {
          itemCardDisplayPrice { price originalPrice discount }
        }
      }
    }
  }
}"""

JS_TEMPLATE = """
(async () => {
  const variables = {
    affiliateMeta: { affiliateId: "__AFFILIATE_ID__", userId: "__USER_ID__" },
    cid: "br",
    uuId: "__UUID__",
    deviceId: "__DEVICE_ID__",
    language: "pt-BR",
    page: { offset: "__OFFSET__", limit: "__LIMIT__" },
    sortType: "ITEM_CREATE_LATEST"
  };
  const gqlQuery = `__GQL_QUERY__`;
  const resp = await fetch('/api/v3/gql/graphql?q=StorefrontProductListQuery', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ operationName: 'StorefrontProductListQuery', query: gqlQuery, variables })
  });
  return await resp.json();
})()
"""

def cdp_list_targets():
    try:
        with urllib.request.urlopen(f"{CDP_URL}/json/list", timeout=10) as r:
            return json.load(r)
    except Exception as e:
        print(f"ERRO: não foi possível conectar ao CDP em {CDP_URL}: {e}")
        print("  Certifique-se de que o Brave foi iniciado com --remote-debugging-port=9222")
        sys.exit(1)

def find_shopee_tab(targets):
    for t in targets:
        url = t.get("url", "")
        if "shopee.com.br" in url or "shopee.sg" in url:
            return t
    return None

def cdp_ws(ws_url):
    ws = websocket.create_connection(ws_url, timeout=30)
    return ws

def cdp_send(ws, method, params=None, msg_id=1):
    msg = {"id": msg_id, "method": method}
    if params:
        msg["params"] = params
    ws.send(json.dumps(msg))
    while True:
        resp = json.loads(ws.recv())
        if resp.get("id") == msg_id:
            return resp

def build_js(affiliate_id, user_id, uuid, device_id, offset, limit):
    js = JS_TEMPLATE
    js = js.replace("__AFFILIATE_ID__", affiliate_id)
    js = js.replace("__USER_ID__", user_id)
    js = js.replace("__UUID__", uuid)
    js = js.replace("__DEVICE_ID__", device_id)
    js = js.replace("__OFFSET__", str(offset))
    js = js.replace("__LIMIT__", str(limit))
    js = js.replace("__GQL_QUERY__", GQL_QUERY)
    return js

def evaluate_gql(ws, page_context_id, affiliate_id, user_id, uuid, device_id, offset=0, limit=50):
    cdp_send(ws, "Page.bringToFront", {}, msg_id=1)
    time.sleep(0.5)

    js = build_js(affiliate_id, user_id, uuid, device_id, offset, limit)
    resp = cdp_send(ws, "Runtime.evaluate", {
        "expression": js,
        "returnByValue": True,
        "awaitPromise": True,
        "contextId": page_context_id
    }, msg_id=2)

    result = resp.get("result", {})
    if result.get("exceptionDetails"):
        print(f"ERRO na execução do script: {result['exceptionDetails']}")
        return None

    return result.get("value")

def extract_products(gql_value):
    products = []
    try:
        data = gql_value.get("data", {})
        items = data.get("storefrontProductList", {}).get("items", [])
        for item in items:
            card = item.get("itemCard", {})
            asset = card.get("itemCardDisplayedAsset", {})
            data_price = card.get("itemData", {}).get("itemCardDisplayPrice", {})

            price_cents = asset.get("displayPrice", {}).get("price")
            if price_cents is None:
                price_cents = data_price.get("price")

            original_price = data_price.get("originalPrice")
            discount = data_price.get("discount")
            sold_text = asset.get("soldCount", {}).get("text", "0")
            discount_text = asset.get("discountTag", {}).get("discountText", "")

            if price_cents is not None:
                products.append({
                    "price_cents": price_cents,
                    "price_brl": price_cents / 100000,
                    "original_price_brl": original_price / 100000 if original_price else None,
                    "discount_pct": discount,
                    "sold_text": sold_text,
                    "discount_text": discount_text,
                })
    except Exception as e:
        print(f"ERRO ao extrair produtos: {e}")

    return products

def main():
    try:
        with open(PRODUCTS_PATH, encoding="utf-8") as f:
            produtos = json.load(f)
    except FileNotFoundError:
        print(f"ERRO: {PRODUCTS_PATH} não encontrado")
        sys.exit(1)

    print(f"Carregados {len(produtos)} produtos de {PRODUCTS_PATH}")

    targets = cdp_list_targets()
    print(f"{len(targets)} target(s) CDP encontrado(s)")

    shopee_tab = find_shopee_tab(targets)
    if not shopee_tab:
        print("ERRO: não há aba da Shopee aberta no Brave")
        print("  Abra https://shopee.com.br e faça login, então rode este script novamente")
        sys.exit(1)

    print(f"Shopee encontrada: {shopee_tab.get('title', '')[:60]} | {shopee_tab.get('url', '')[:100]}")
    ws_url = shopee_tab["webSocketDebuggerUrl"]

    ws = cdp_ws(ws_url)
    cdp_send(ws, "Runtime.enable", {}, msg_id=1)
    cdp_send(ws, "Page.enable", {}, msg_id=2)

    contexts_resp = cdp_send(ws, "Runtime.getExecutionContexts", {}, msg_id=3)
    contexts = contexts_resp.get("result", {}).get("contexts", [])
    page_context = None
    for ctx in contexts:
        if ctx.get("auxData", {}).get("isDefault"):
            page_context = ctx["id"]
            break
    if not page_context and contexts:
        page_context = contexts[0]["id"]

    if not page_context:
        print("ERRO: não foi possível obter execution context da página")
        ws.close()
        sys.exit(1)

    print(f"Execution context da página: {page_context}")

    affiliate_id = "18304800606"
    user_id = "660210480"
    uuid = "PLACEHOLDER_UUID"
    device_id = "PLACEHOLDER_DEVICE_ID"

    if uuid == "PLACEHOLDER_UUID":
        print("\n⚠️  ATENÇÃO: Você precisa capturar uuId e deviceId da rede da Shopee")
        print("   Abra o DevTools do Brave na aba da Shopee, vá em Network, filtre por 'graphql'")
        print("   e copie os valores de uuId e deviceId das variáveis da requisição.")
        print("   Edite este script com os valores reais antes de continuar.\n")
        ws.close()
        sys.exit(1)

    all_fetched = []
    offset = 0
    limit = 50
    max_pages = 3

    for page in range(max_pages):
        print(f"Buscando página {page + 1} (offset={offset}, limit={limit})...")
        gql_value = evaluate_gql(ws, page_context, affiliate_id, user_id, uuid, device_id, offset, limit)
        if not gql_value:
            break

        produtos_pagina = extract_products(gql_value)
        if not produtos_pagina:
            break

        all_fetched.extend(produtos_pagina)
        offset += limit
        time.sleep(1)

    ws.close()

    print(f"\n{len(all_fetched)} preços capturados via CDP")
    print("NOTA: Para fazer o match com products.json, é necessário capturar também o item_id")
    print("  de cada produto na resposta GraphQL. O script acima extrai preços mas não IDs.")
    print("  Ajuste a query GQL para incluir o ID do item antes de usar para atualização automática.")

if __name__ == "__main__":
    main()

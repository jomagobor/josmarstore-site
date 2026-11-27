#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Atualiza preços de products.json a partir da Shopee via CDP (Brave logado).

O que faz:
  1. Conecta no CDP (http://127.0.0.1:9222) e usa uma aba logada da Shopee.
  2. Captura uuId/deviceId/affiliateId/userId das requisições GraphQL reais da rede
     (Network.requestWillBeSent) — nada é inventado ou fixo no código.
  3. Consulta a storefront GraphQL do afiliado, extrai itemId + preço + desconto +
     vendidos e atualiza apenas os campos que mudaram em products.json.
  4. Grava meta.json com a data real da verificação (usada pelo site).

Uso:
  python3 tools/atualiza_precos.py --dry-run     # mostra o que mudaria, não escreve
  python3 tools/atualiza_precos.py               # aplica e grava

Pré-requisitos:
  - Brave iniciado com --remote-debugging-port=9222 e logado na Shopee
  - pip install websocket-client
  - aba da Shopee aberta (storefront do afiliado)

Se o CDP não estiver disponível, o script falha com mensagem clara — nunca finge sucesso.
"""
import argparse
import json
import os
import sys
import time
import urllib.request
from datetime import date

CDP_PORT = int(os.environ.get("CDP_PORT", "9222"))
CDP_URL = f"http://127.0.0.1:{CDP_PORT}"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRODUCTS_PATH = os.path.join(ROOT, "products.json")
META_PATH = os.path.join(ROOT, "meta.json")

GQL_QUERY = """query StorefrontProductListQuery(
  $affiliateMeta: AffiliateMetaInput!, $cid: String!, $uuId: String!,
  $deviceId: String!, $language: String!, $page: PageInput!, $sortType: String!
) {
  storefrontProductList(
    affiliateMeta: $affiliateMeta, cid: $cid, uuId: $uuId, deviceId: $deviceId,
    language: $language, page: $page, sortType: $sortType
  ) {
    items {
      itemCard {
        itemId
        itemCardDisplayedAsset {
          displayPrice { price }
          soldCount { text }
          discountTag { discountText }
        }
        itemData { itemCardDisplayPrice { price originalPrice discount } }
      }
    }
  }
}"""


def cdp_targets():
    try:
        with urllib.request.urlopen(f"{CDP_URL}/json/list", timeout=8) as r:
            return json.load(r)
    except Exception as exc:
        raise RuntimeError(
            f"CDP indisponível em {CDP_URL}: {exc}. "
            "Inicie o Brave com --remote-debugging-port=9222 e logue na Shopee."
        ) from exc


class CDP:
    def __init__(self, ws_url):
        try:
            import websocket  # websocket-client
        except ImportError as exc:
            raise RuntimeError("Dependência ausente: pip install websocket-client") from exc
        self.ws = websocket.create_connection(ws_url, timeout=30)
        self.mid = 0

    def send(self, method, params=None):
        self.mid += 1
        mid = self.mid
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            # eventos de rede são descartados aqui; a captura é feita em capture_identifiers
            if msg.get("id") == mid:
                return msg.get("result", {})

    def evaluate(self, expression, context_id):
        r = self.send("Runtime.evaluate", {
            "expression": expression, "contextId": context_id,
            "returnByValue": True, "awaitPromise": True,
        })
        if "exceptionDetails" in r:
            raise RuntimeError("Runtime.evaluate falhou: " + str(r["exceptionDetails"]))
        return r.get("result", {}).get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def page_context(cdp):
    contexts = cdp.send("Runtime.getExecutionContexts").get("contexts", [])
    for ctx in contexts:
        if ctx.get("auxData", {}).get("isDefault"):
            return ctx["id"]
    return contexts[0]["id"] if contexts else None


def capture_identifiers(cdp):
    """Lê uuId/deviceId/affiliateId/userId de requisições GraphQL reais (sem inventar)."""
    import websocket
    found = {}
    cdp.mid += 1
    mid = cdp.mid
    cdp.ws.send(json.dumps({"id": mid, "method": "Network.enable", "params": {}}))
    deadline = time.time() + 12
    while time.time() < deadline and len(found) < 4:
        try:
            msg = json.loads(cdp.ws.recv())
        except Exception:
            break
        method = msg.get("method", "")
        if method not in ("Network.requestWillBeSent", "Network.requestWillBeSentExtraInfo"):
            continue
        req = msg.get("params", {}).get("request", {})
        if "graphql" not in req.get("url", ""):
            continue
        data = req.get("postData")
        if not data:
            continue
        try:
            payload = json.loads(data)
        except Exception:
            continue
        variables = payload.get("variables") or {}
        aff = variables.get("affiliateMeta") or {}
        found["affiliateId"] = str(aff.get("affiliateId", ""))
        found["userId"] = str(aff.get("userId", ""))
        found["uuId"] = str(variables.get("uuId", ""))
        found["deviceId"] = str(variables.get("deviceId", ""))
        found = {k: v for k, v in found.items() if v and v != "None"}
    return found


def normalize(v):
    if v is None:
        return None
    return round(float(v), 2)


def parse_discount(v):
    if v is None:
        return None
    s = str(v).replace("%", "").strip()
    try:
        return str(int(float(s)))
    except ValueError:
        return None


def extract_items(gql_value):
    """Extrai (itemId, preco, preco_original, desconto, vendidos) da resposta GraphQL."""
    out = []
    try:
        data = gql_value if isinstance(gql_value, dict) else json.loads(gql_value)
    except Exception:
        return out
    items = (data.get("data", {}).get("storefrontProductList", {}) or {}).get("items", []) or []
    for wrapper in items:
        card = wrapper.get("itemCard") or {}
        iid = str(card.get("itemId") or "")
        if not iid:
            continue
        asset = card.get("itemCardDisplayedAsset") or {}
        item_data = card.get("itemData") or {}
        price = normalize((asset.get("displayPrice") or {}).get("price"))
        original = normalize((item_data.get("itemCardDisplayPrice") or {}).get("originalPrice"))
        discount = parse_discount((asset.get("discountTag") or {}).get("discountText"))
        sold = (asset.get("soldCount") or {}).get("text")
        out.append({
            "id": iid, "preco": price, "preco_original": original,
            "desconto": discount, "vendidos": sold,
        })
    return out


def build_js(ids, offset, limit):
    variables = {
        "affiliateMeta": {"affiliateId": ids["affiliateId"], "userId": ids["userId"]},
        "cid": "br", "uuId": ids["uuId"], "deviceId": ids["deviceId"],
        "language": "pt-BR", "page": {"offset": offset, "limit": limit},
        "sortType": "ITEM_CREATE_LATEST",
    }
    return ("(async () => { const r = await fetch("
            "'/api/v3/gql/graphql?q=StorefrontProductListQuery', {"
            "method:'POST', credentials:'include', headers:{'Content-Type':'application/json'},"
            "body: JSON.stringify({operationName:'StorefrontProductListQuery',"
            + json.dumps("query: " + json.dumps(GQL_QUERY)) + ", variables:" + json.dumps(variables) + "})});"
            "return await r.json(); })()")


def apply_updates(produtos, fetched):
    """Aplica apenas campos que mudaram. Retorna (produtos, mudanças)."""
    by_id = {f["id"]: f for f in fetched}
    mudancas = []
    for p in produtos:
        f = by_id.get(str(p.get("id")))
        if not f:
            continue
        for campo in ("preco", "preco_original", "desconto", "vendidos"):
            if campo in f and f[campo] != p.get(campo):
                mudancas.append({"id": p["id"], "campo": campo,
                                 "de": p.get(campo), "para": f[campo]})
                p[campo] = f[campo]
    return produtos, mudancas


def run(dry_run=False):
    with open(PRODUCTS_PATH, encoding="utf-8") as f:
        produtos = json.load(f)
    print(f"Catálogo: {len(produtos)} produtos")

    targets = cdp_targets()
    tab = next((t for t in targets if "shopee.com.br" in t.get("url", "")), None)
    if not tab:
        raise RuntimeError("Nenhuma aba da Shopee logada no Brave. Abra shopee.com.br e entre na sua conta.")
    print(f"ABA Shopee: {tab.get('title', '')[:60]}")

    cdp = CDP(tab["webSocketDebuggerUrl"])
    try:
        ctx = page_context(cdp)
        if not ctx:
            raise RuntimeError("Sem execution context da página")
        cdp.send("Runtime.enable")
        ids = capture_identifiers(cdp)
        required = ("affiliateId", "userId", "uuId", "deviceId")
        missing = [k for k in required if not ids.get(k)]
        if missing:
            raise RuntimeError(
                "Não foi possível capturar da rede: " + ", ".join(missing) +
                ". Recarregue a storefront logada com o DevTools aberto e tente de novo."
            )
        print("Identificadores capturados da rede: " + ", ".join(sorted(ids)))

        cdp.send("Runtime.enable")
        fetched = []
        for offset in range(0, 200, 50):
            value = cdp.evaluate(build_js(ids, offset, 50), ctx)
            page_items = extract_items(value)
            if not page_items:
                break
            fetched.extend(page_items)
            time.sleep(0.8)
    finally:
        cdp.close()

    print(f"Preços capturados: {len(fetched)}")
    if not fetched:
        raise RuntimeError("Nenhum item retornado pela GraphQL — nada foi alterado.")

    produtos, mudancas = apply_updates(produtos, fetched)
    print(f"Mudanças: {len(mudancas)}")
    for m in mudancas[:20]:
        print(f"  {m['id']} {m['campo']}: {m['de']} -> {m['para']}")

    if dry_run:
        print("DRY-RUN: nenhum arquivo escrito.")
        return mudancas

    tmp = PRODUCTS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(produtos, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, PRODUCTS_PATH)
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump({
            "atualizado_em": date.today().isoformat(),
            "fonte": "tools/atualiza_precos.py (Shopee via CDP)",
            "total_produtos": len(produtos),
            "nota": "Data real da última verificação de preços."
        }, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Gravado: {PRODUCTS_PATH} e {META_PATH}")
    return mudancas


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Atualiza preços da Shopee via CDP")
    ap.add_argument("--dry-run", action="store_true", help="mostra mudanças sem escrever")
    args = ap.parse_args()
    try:
        run(args.dry_run)
    except Exception as exc:
        print("ERRO:", exc, file=sys.stderr)
        sys.exit(1)

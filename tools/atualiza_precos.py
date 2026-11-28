#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Atualiza products.json com os preços REAIS da storefront oficial do afiliado.

Fonte de verdade: API GraphQL pública da loja collshp.com/josmarstore
(a mesma que o site consulta ao vivo). Motivo da troca: a captura via sessão
logada da Shopee (CDP) produziu 29 preços divergentes da loja oficial em
2026-11-27, além de fallback com preço repetido (R$ 132,91 em 3 itens).

Uso:
  python3 tools/atualiza_precos.py --dry-run
  python3 tools/atualiza_precos.py

Sem dependências externas (urllib da stdlib). Nunca finge sucesso: se a API
falhar, encerra com erro e não escreve nada.
"""
import argparse
import json
import os
import sys
import urllib.request
import uuid
from datetime import date, datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRODUCTS = os.path.join(ROOT, "products.json")
META = os.path.join(ROOT, "meta.json")
URL = "https://collshp.com/api/v3/gql/graphql?q=StorefrontProductListQuery"

# itemCard é um campo Object (JSON opaco) — NÃO aceita seleção de subcampos.
QUERY = """query StorefrontProductListQuery($urlSuffix:String,$page:LinktreelandingpagePaginationInput,$affiliateMeta:AffiliateMetaInput,$uuId:String,$deviceId:String,$cid:String,$language:String,$sortType:SortType){storefrontProductList(urlSuffix:$urlSuffix,page:$page,affiliateMeta:$affiliateMeta,uuId:$uuId,deviceId:$deviceId,cid:$cid,language:$language,sortType:$sortType){itemList{linkId link itemCard} pagination{hasMore totalCount}}}"""


def money(v):
    try:
        return round(int(v) / 100000, 2)
    except (TypeError, ValueError):
        return None


def buscar_pagina(offset, uuId, deviceId, timeout=25):
    variables = {
        "urlSuffix": "josmarstore",
        "affiliateMeta": {"affiliateId": "18304800606", "userId": "660210480"},
        "uuId": uuId, "deviceId": deviceId, "cid": "br", "language": "pt-BR",
        "sortType": "ITEM_CREATE_LATEST",
        "page": {"offset": str(offset), "limit": "50", "hasMore": False, "totalCount": "0"},
    }
    body = json.dumps({"operationName": "StorefrontProductListQuery", "query": QUERY, "variables": variables}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    if data.get("errors"):
        raise RuntimeError("GraphQL: " + str(data["errors"][0].get("message")))
    return (data.get("data", {}).get("storefrontProductList", {}) or {})


def buscar_todos():
    u = str(uuid.uuid4())
    device = u.replace("-", "")[:16].upper()
    mapa = {}
    offset = 0
    for _ in range(5):
        sl = buscar_pagina(offset, u, device)
        itens = sl.get("itemList") or []
        for x in itens:
            card = x.get("itemCard") or {}
            asset = card.get("itemCardDisplayedAsset") or {}
            ip = (card.get("itemData") or {}).get("itemCardDisplayPrice") or {}
            preco = money((asset.get("displayPrice") or {}).get("price"))
            if preco is None:
                continue
            desc = ip.get("discount")
            desconto = str(desc) if desc not in (None, 0, "0") else None
            mapa[str(x["linkId"])] = {
                "preco": preco,
                "preco_original": money(ip.get("originalPrice")) if desconto else None,
                "desconto": desconto,
                "vendidos": (asset.get("soldCount") or {}).get("text"),
                "link": x.get("link"),
            }
        if not sl.get("pagination", {}).get("hasMore"):
            break
        offset += 50
    return mapa


def aplicar(produtos, mapa):
    mudancas = []
    for p in produtos:
        v = mapa.get(str(p.get("id")))
        if not v:
            continue
        for campo, novo in v.items():
            if novo is not None and p.get(campo) != novo:
                mudancas.append({"id": p["id"], "campo": campo, "de": p.get(campo), "para": novo})
                p[campo] = novo
    return mudancas


def run(dry=False):
    with open(PRODUCTS, encoding="utf-8") as f:
        produtos = json.load(f)
    print(f"Catálogo local: {len(produtos)} produtos")
    mapa = buscar_todos()
    print(f"Itens na storefront oficial: {len(mapa)}")
    if not mapa:
        raise RuntimeError("API retornou zero itens — nada foi alterado")
    mudancas = aplicar(produtos, mapa)
    print(f"Mudanças: {len(mudancas)}")
    for m in mudancas[:15]:
        print(f"  {m['id']} {m['campo']}: {m['de']!r} -> {m['para']!r}")
    if dry:
        print("DRY-RUN: nada escrito")
        return
    tmp = PRODUCTS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(produtos, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, PRODUCTS)
    with open(META, "w", encoding="utf-8") as f:
        json.dump({
            "atualizado_em": date.today().isoformat(),
            "verificado_em": datetime.now(timezone.utc).isoformat(),
            "fonte": "API GraphQL pública da storefront collshp.com/josmarstore",
            "total_produtos": len(produtos),
            "nota": "Data real da última verificação de preços."
        }, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Gravado: {PRODUCTS} e {META}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Atualiza preços a partir da storefront oficial")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    try:
        run(args.dry_run)
    except Exception as exc:
        print("ERRO:", exc, file=sys.stderr)
        sys.exit(1)

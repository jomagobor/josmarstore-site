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
import re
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


def imagem_absoluta(v):
    if not v:
        return ""
    s = str(v).split("/")[-1]
    if not s.lower().endswith((".avif", ".jpg", ".jpeg", ".png", ".webp")):
        s += ".avif"
    return "https://down-br.img.susercontent.com/" + s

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
            card_obj = x.get("itemCard") or {}
            asset = card_obj.get("itemCardDisplayedAsset") or {}
            esgotado = (asset.get("itemCardMask") or {}).get("maskText") == "Esgotado" or card_obj.get("isSoldOut") is True
            mapa[str(x["linkId"])] = {
                "nome": (asset.get("name") or x.get("linkName") or "").strip(),
                "imagem": imagem_absoluta(x.get("image") or asset.get("image")),
                "esgotado": esgotado,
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


REGRAS_CATEGORIA = [
    ("cozinha", r"panel|panela|faca|descasc|liquidific|air.?fryer|tigela|prato|talher|garrafa|copo|filtro de barro|chaleira|organizador de cabos"),
    ("limpeza", r"sab[aã]o|detergente|limp|escova|balde|pano|lixívia|sanitária|cloro"),
    ("alimentos", r"farinha|castanha|leite de coco|óleo de coco|chia|quinoa|gergelim|aveia|gelatina|chá |açúcar|café|tempero|alimento|triturador|processador"),
    ("tech", r"fone|bluetooth|cabo|carregador|power.?bank|smart|celular|monitor|teclado|mouse|led|luminária|sensor|bateria"),
    ("moda", r"sandália|tamanco|calça|camisa|vestido|botina|coturno|bota|blusa|chinelo|meia|bian|top |calcinha|boxer|sapatilha|tênis"),
    ("banho-e-cama", r"lençol|almofada|toalha|colchão|manta|coberta|cama|travesseiro|banho|shampoo|condicionador"),
    ("casa", r"casa|decora|vaso|tapete|ventilador|guarda.?chuva|móvel|mesa|cadeira|estante|capa"),
]

def inferir_categoria(nome):
    for cat, padrao in REGRAS_CATEGORIA:
        if re.search(padrao, nome or "", re.I):
            return cat
    return "casa"

def aplicar(produtos, mapa):
    """Espelha a loja: atualiza, acrescenta, remove e marca esgotados."""
    anterior = {str(p["id"]): p for p in produtos}
    mudancas = []
    saida = []
    for lid, antigo in anterior.items():
        v = mapa.get(lid)
        if v is None:
            mudancas.append({"id": lid, "campo": "removido", "de": antigo.get("nome"), "para": None})
            continue
        p = dict(antigo)
        for campo, novo in v.items():
            if novo is None or campo == "nome":
                continue
            if campo in ("imagem", "esgotado") and p.get(campo) == novo:
                continue
            if p.get(campo) != novo:
                mudancas.append({"id": lid, "campo": campo, "de": p.get(campo), "para": novo})
                p[campo] = novo
        if v.get("nome") and v["nome"] != p.get("nome"):
            mudancas.append({"id": lid, "campo": "nome", "de": p.get("nome"), "para": v["nome"]})
            p["nome"] = v["nome"]
        saida.append(p)
    for lid, v in mapa.items():
        if lid in anterior:
            continue
        novo = {
            "id": lid,
            "nome": v.get("nome") or "Produto da loja",
            "categoria": inferir_categoria(v.get("nome", "")),
            "preco": v.get("preco"),
            "preco_original": v.get("preco_original"),
            "desconto": v.get("desconto"),
            "vendidos": v.get("vendidos"),
            "badge": "Esgotado" if v.get("esgotado") else None,
            "imagem": v.get("imagem", ""),
            "link": v.get("link", ""),
            "esgotado": v.get("esgotado", False),
        }
        saida.append(novo)
        mudancas.append({"id": lid, "campo": "novo_produto", "de": None, "para": novo["nome"][:60]})
    return saida, mudancas


def run(dry=False):
    with open(PRODUCTS, encoding="utf-8") as f:
        produtos = json.load(f)
    print(f"Catálogo local: {len(produtos)} produtos")
    mapa = buscar_todos()
    print(f"Itens na storefront oficial: {len(mapa)}")
    if not mapa:
        raise RuntimeError("API retornou zero itens — nada foi alterado")
    produtos, mudancas = aplicar(produtos, mapa)
    print(f"Catálogo final: {len(produtos)} produtos | Mudanças: {len(mudancas)}")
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

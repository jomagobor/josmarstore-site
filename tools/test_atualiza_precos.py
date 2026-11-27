#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testes unitários da lógica de atualização de preços (sem CDP)."""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("atualiza", os.path.join(HERE, "atualiza_precos.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

FIXTURE = {
    "data": {"storefrontProductList": {"items": [
        {"itemCard": {
            "itemId": "45778917",
            "itemCardDisplayedAsset": {
                "displayPrice": {"price": 61.5},
                "soldCount": {"text": "10mil+ Vendido(s)"},
                "discountTag": {"discountText": "12%"},
            },
            "itemData": {"itemCardDisplayPrice": {"price": 61.5, "originalPrice": 70.0, "discount": 12}},
        }},
        {"itemCard": {
            "itemId": "46717633",
            "itemCardDisplayedAsset": {
                "displayPrice": {"price": 9.49},
                "soldCount": {"text": "70mil+ Vendido(s)"},
                "discountTag": {"discountText": "53%"},
            },
            "itemData": {"itemCardDisplayPrice": {"price": 9.49, "originalPrice": 20.0, "discount": 53}},
        }},
    ]}}
}

produtos = [
    {"id": "45778917", "preco": 59.9, "preco_original": None, "desconto": None, "vendidos": "9mil+ Vendido(s)"},
    {"id": "46717633", "preco": 9.49, "preco_original": 20.0, "desconto": "53", "vendidos": "70mil+ Vendido(s)"},
]

itens = mod.extract_items(FIXTURE)
assert len(itens) == 2, itens
assert itens[0]["preco"] == 61.5 and itens[0]["desconto"] == "12", itens[0]

atualizados, mudancas = mod.apply_updates([dict(p) for p in produtos], itens)
assert len(mudancas) == 4, mudancas  # preco, preco_original, desconto, vendidos do item 1
assert atualizados[0]["preco"] == 61.5
assert atualizados[1]["preco"] == 9.49  # inalterado (regressão)
print("extract_items: OK (2 itens, desconto normalizado)")
print("apply_updates: OK (4 mudanças, 1 produto inalterado)")
print("parse_discount:", mod.parse_discount("53%"), mod.parse_discount(None))
print("normalize:", mod.normalize(61.505), mod.normalize(None))
print("TODOS OS TESTES PASSARAM")

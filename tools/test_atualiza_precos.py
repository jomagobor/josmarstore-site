#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testes da sincronização completa (sem rede)."""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("atualiza", os.path.join(HERE, "atualiza_precos.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

assert mod.money("5990000") == 59.9
assert mod.money("949000") == 9.49
assert mod.money(None) is None

locais = [
    {"id": "1", "nome": "Sabão", "categoria": "limpeza", "preco": 59.9, "esgotado": None},
    {"id": "2", "nome": "Tampas", "categoria": "cozinha", "preco": 9.49, "esgotado": None},
    {"id": "3", "nome": "Item que saiu da loja", "categoria": "casa", "preco": 10.0},
]
mapa = {
    "1": {"nome": "Sabão", "imagem": "", "esgotado": True, "preco": 59.9, "preco_original": None, "desconto": None, "vendidos": "9mil+", "link": "u"},
    "2": {"nome": "Tampas", "imagem": "", "esgotado": False, "preco": 21.99, "preco_original": 60.0, "desconto": "63", "vendidos": "80mil+", "link": "u"},
    "4": {"nome": "Processador Manual de Alimentos 900 ml", "imagem": "img", "esgotado": False, "preco": 19.79, "preco_original": None, "desconto": None, "vendidos": "5", "link": "u"},
}
saida, mudancas = mod.aplicar([dict(x) for x in locais], mapa)
ids = [x["id"] for x in saida]
assert ids == ["1", "2", "4"], ids  # 3 removido, 4 acrescentado
assert saida[0]["esgotado"] is True
assert saida[1]["preco"] == 21.99
assert saida[2]["categoria"] == "alimentos", saida[2]["categoria"]
assert any(m["campo"] == "removido" and m["id"] == "3" for m in mudancas)
assert any(m["campo"] == "novo_produto" and m["id"] == "4" for m in mudancas)
print("money(): OK")
print("aplicar(): OK — 1 removido, 1 novo (categoria inferida), esgotado marcado, preço atualizado")
print("TODOS OS TESTES PASSARAM")

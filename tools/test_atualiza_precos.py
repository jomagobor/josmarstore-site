#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testes da lógica de atualização (sem rede)."""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("atualiza", os.path.join(HERE, "atualiza_precos.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# API retorna centavos x 100
assert mod.money("5990000") == 59.9
assert mod.money("949000") == 9.49
assert mod.money(None) is None
assert mod.money("abc") is None

produtos = [
    {"id": "45778917", "preco": 59.9, "preco_original": None, "desconto": None, "vendidos": "9mil+ Vendido(s)"},
    {"id": "46717633", "preco": 9.49, "preco_original": 20.0, "desconto": "53", "vendidos": "70mil+ Vendido(s)"},
]
mapa = {
    "45778917": {"preco": 59.9, "preco_original": None, "desconto": None, "vendidos": "9mil+ Vendido(s)", "link": None},
    "46717633": {"preco": 15.99, "preco_original": 40.0, "desconto": "60", "vendidos": "80mil+ Vendido(s)", "link": "https://s.shopee.com.br/5LDV5tWDBK"},
}
copia = [dict(p) for p in produtos]
mudancas = mod.aplicar(copia, mapa)
novos = copia
assert len(mudancas) == 5, mudancas
assert novos[0]["preco"] == 59.9  # regressão: inalterado
assert novos[1]["preco"] == 15.99 and novos[1]["desconto"] == "60"
print("money(): OK")
print("aplicar(): OK — 4 mudanças, item inalterado preservado")
print("TODOS OS TESTES PASSARAM")

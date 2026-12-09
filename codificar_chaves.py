#!/usr/bin/env python3
"""Gera o chaves.js com as chaves ofuscadas.
Uso: python codificar_chaves.py  (as chaves são pedidas no terminal)
Atenção: ofuscar NÃO protege de verdade; quem abrir o site consegue recuperar a chave."""
import base64, getpass
K = "fj#2026"
def enc(v):
    x = bytes(ord(c) ^ ord(K[i % len(K)]) for i, c in enumerate(v))
    return base64.b64encode(x).decode()[::-1]
g = getpass.getpass("Chave Groq (vazio = nenhuma): ").strip()
m = getpass.getpass("Chave Gemini (vazio = nenhuma): ").strip()
d = {}
if g: d["g"] = enc(g)
if m: d["m"] = enc(m)
import json
open("chaves.js", "w", encoding="utf-8").write("// Chaves ofuscadas (g = Groq, m = Gemini). Gerado por codificar_chaves.py\nwindow.__CH = " + json.dumps(d) + ";\n")
print("chaves.js gerado.")

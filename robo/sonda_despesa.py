"""Confere na fonte (DCA I-E) as linhas de uma cidade: python -m robo.sonda_despesa COD ANO [filtro]."""
import sys

from . import siconfi
from .bases2 import DIAG

cod, ano = sys.argv[1], int(sys.argv[2])
filtro = sys.argv[3] if len(sys.argv) > 3 else ""
itens = siconfi._get("dca", an_exercicio=ano, no_anexo="DCA-Anexo I-E", id_ente=cod)
cols = sorted({i.get("coluna") for i in itens})
linhas = [f"# DCA I-E {cod} {ano}: {len(itens)} itens; colunas: {cols}", ""]
for i in itens:
    c = i.get("conta") or ""
    if (i.get("cod_conta") or "").startswith("Total") or (filtro and filtro.lower() in c.lower()) or \
            (len(c) > 3 and c[:2].isdigit() and c[2:5] == " - "):
        linhas.append(f"- {i.get('cod_conta')} | {c[:70]} | {i.get('coluna')} | {float(i.get('valor') or 0):,.0f}")
(DIAG / f"sonda_despesa_{cod}_{ano}.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
print("\n".join(linhas[:5]))

"""Cota parlamentar do ano (valores já reembolsados = pagos): Câmara (arquivo anual) e Senado (CEAPS).

Devolve por parlamentar: total do ano, quantidade de notas e a maior nota (com link do documento, quando houver).
"""
import csv
import io
import zipfile
from collections import defaultdict

import requests

from .emendas import norm

CAMARA = "https://www.camara.leg.br/cotas/Ano-{ano}.csv.zip"
SENADO = "https://www.senado.leg.br/transparencia/LAI/verba/despesa_ceaps_{ano}.csv"
LINK_CAMARA = "https://www.camara.leg.br/deputados/{id}"
LINK_SENADO = "https://www6g.senado.leg.br/transparencia/sen/"


def _num(t):
    t = str(t or "").strip()
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return 0.0


def _nova():
    return {"total": 0.0, "notas": 0, "maior": None}


def _somar(g, chave, valor, nota):
    s = g[chave]
    s["total"] += valor
    s["notas"] += 1
    if not s["maior"] or valor > s["maior"]["valor"]:
        s["maior"] = dict(nota, valor=valor)


def camara(ano):
    r = requests.get(CAMARA.format(ano=ano), timeout=600)
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    txt = z.read(nome).decode("utf-8-sig", errors="replace")
    g, meta = defaultdict(_nova), {}
    for ln in csv.DictReader(io.StringIO(txt), delimiter=";"):
        nome_p = ln.get("txNomeParlamentar") or ""
        if not ln.get("nuDeputadoId") or not nome_p:
            continue  # despesa de liderança, sem deputado
        k = norm(nome_p)
        meta[k] = {"nome": nome_p.title(), "partido": ln.get("sgPartido", ""), "uf": ln.get("sgUF", ""),
                   "cargo": "Dep.", "link": LINK_CAMARA.format(id=ln["nuDeputadoId"])}
        _somar(g, k, _num(ln.get("vlrLiquido")),
               {"tipo": (ln.get("txtDescricao") or "").capitalize(), "fornecedor": ln.get("txtFornecedor", ""),
                "data": (ln.get("datEmissao") or "")[:10], "link": ln.get("urlDocumento") or ""})
    return {k: dict(meta[k], **v) for k, v in g.items()}


def _parecido(k, sens):
    """Nome do CEAPS x nome parlamentar ("WEVERTON ROCHA" x "WEVERTON"): um contido no outro, sem ambiguidade."""
    t = set(k.split())
    achados = [c for kk, c in sens.items() if set(kk.split()) <= t or t <= set(kk.split())]
    return achados[0] if len(achados) == 1 else {}


def senado(ano, cadastro):
    r = requests.get(SENADO.format(ano=ano), timeout=300)
    r.raise_for_status()
    linhas = r.content.decode("latin-1").splitlines()
    if linhas and "ULTIMA" in linhas[0].upper():
        linhas = linhas[1:]
    g = defaultdict(_nova)
    for ln in csv.DictReader(linhas, delimiter=";"):
        k = norm(ln.get("SENADOR"))
        if not k:
            continue
        _somar(g, k, _num(ln.get("VALOR_REEMBOLSADO")),
               {"tipo": (ln.get("TIPO_DESPESA") or "")[:80], "fornecedor": ln.get("FORNECEDOR", ""),
                "data": ln.get("DATA", ""), "link": ""})
    sens = {kk: c for kk, c in cadastro.items() if c.get("cargo") == "Sen."}
    out = {}
    for k, v in g.items():
        c = cadastro.get(k) or _parecido(k, sens)
        out[k] = dict(v, nome=c.get("nome") or k.title(), partido=c.get("partido", ""), uf=c.get("uf", ""),
                      cargo="Sen.", link=LINK_SENADO)
    return out

"""Diagnóstico do zip de emendas do Portal da Transparência (sob demanda, não publica nada).

Grava em dados/diag/portal.md: arquivos do zip, colunas, contagens por ano, natureza jurídica e tipo do
favorecido, funções, e o detalhe de um município (para conferir casos estranhos antes de postar).
Uso: python -m robo.diag_portal "VILA MARIA;RS"
"""
import csv
import io
import sys
import unicodedata
import zipfile
from collections import Counter, defaultdict

import requests

from .emendas_portal import URL


def _n(t):
    return " ".join(unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().upper().split())


def _v(t):
    try:
        return float((t or "0").replace(".", "").replace(",", "."))
    except ValueError:
        return 0.0


def _ler(z, nome):
    bruto = z.read(nome)
    try:
        texto = bruto.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = bruto.decode("latin-1")
    return csv.DictReader(io.StringIO(texto), delimiter=";")


def _col(cab, *trechos, evitar=()):
    for c in cab:
        nc = _n(c)
        if all(t in nc for t in trechos) and not any(e in nc for e in evitar):
            return c
    return None


def mi(v):
    return f"R$ {v / 1e6:,.2f} mi".replace(",", "X").replace(".", ",").replace("X", ".")


def diag(alvo=""):
    # vários alvos separados por "|": MUNICIPIO;UF[;AUTOR]
    alvos = [[_n(x) for x in (a.split(";") + ["", ""])[:3]] for a in alvo.split("|") if a.strip()]
    z = zipfile.ZipFile(io.BytesIO(requests.get(URL, timeout=900).content))
    out = ["# Diagnóstico do arquivo de emendas (Portal da Transparência)", ""]
    for info in z.infolist():
        out.append(f"- {info.filename}: {info.file_size / 1e6:.0f} MB")
    for nome in [i.filename for i in z.infolist() if i.filename.lower().endswith(".csv")]:
        leitor = _ler(z, nome)
        cab = leitor.fieldnames or []
        out += ["", f"## {nome}", "", "Colunas: " + " | ".join(cab), ""]
        c_ano = _col(cab, "ANO")
        c_pago = _col(cab, "VALOR", "RECEBIDO") or _col(cab, "VALOR", "PAGO", evitar=("RESTOS",))
        c_rap = _col(cab, "RESTOS", "PAGOS")
        c_nat = _col(cab, "NATUREZA")
        c_tfav = _col(cab, "TIPO", "FAVORECIDO")
        c_fav = _col(cab, "FAVORECIDO", evitar=("CODIGO", "TIPO", "UF", "MUNICIPIO"))
        c_fun = _col(cab, "FUNCAO", evitar=("SUB", "CODIGO"))
        c_mun = _col(cab, "MUNICIPIO", evitar=("CODIGO",))
        c_uf = _col(cab, "UF", evitar=("CODIGO",))
        c_loc = _col(cab, "LOCALIDADE")
        c_tipo = _col(cab, "TIPO", "EMENDA")
        n = 0
        por_ano, nat, tfav, fun, tipo = Counter(), Counter(), Counter(), defaultdict(Counter), Counter()
        estatal, alvo_fav = Counter(), defaultdict(Counter)
        c_autor = _col(cab, "NOME", "AUTOR")
        exemplos = []
        for ln in leitor:
            n += 1
            if len(exemplos) < 2:
                exemplos.append({k: v for k, v in ln.items() if k and v})
            ano = "".join(ch for ch in (ln.get(c_ano) or "") if ch.isdigit())[:4] if c_ano else "?"
            v = (_v(ln.get(c_pago)) if c_pago else 0) + (_v(ln.get(c_rap)) if c_rap else 0)
            por_ano[ano] += v
            if ano != "2026":
                continue
            if c_nat:
                nat[ln.get(c_nat) or "?"] += v
            if c_tfav:
                tfav[ln.get(c_tfav) or "?"] += v
            if c_tipo:
                tipo[ln.get(c_tipo) or "?"] += v
            if c_fun:
                fun[ln.get(c_fun) or "?"]["2026"] += v
            if c_nat and any(t in _n(ln.get(c_nat)) for t in ("EMPRESA PUBLICA", "ECONOMIA MISTA")):
                estatal[f"{ln.get(c_fav, '')} [{ln.get(c_nat)}] – {ln.get(c_mun, '')} ({ln.get(c_uf, '')})"] += v
            onde = _n(ln.get(c_mun) or ln.get(c_loc) or "")
            for m_a, uf_a, aut_a in alvos:
                if m_a and m_a in onde and (not uf_a or uf_a in _n(ln.get(c_uf) or ln.get(c_loc) or "")) and \
                        (not aut_a or aut_a in _n(ln.get(c_autor) or "")):
                    alvo_fav[";".join((m_a, uf_a, aut_a))][" | ".join(
                        f"{k}: {ln.get(k, '')}" for k in (c_autor, c_fav, c_nat, c_tipo, c_fun, c_loc) if k)] += v
        out.append(f"Linhas: {n}")
        out.append("Exemplos: " + str(exemplos)[:1500])
        out.append("Pago por ano (pago + restos pagos, quando houver): " +
                   ", ".join(f"{a}: {mi(v)}" for a, v in sorted(por_ano.items())))
        for titulo, cnt in (("Tipo de emenda (2026)", tipo), ("Natureza jurídica (2026)", nat),
                            ("Tipo de favorecido (2026)", tfav)):
            if cnt:
                out += ["", f"### {titulo}"] + [f"- {k}: {mi(v)}" for k, v in cnt.most_common(25)]
        if fun:
            out += ["", "### Função (2026)"] + [f"- {k}: {mi(c['2026'])}" for k, c in
                                                  sorted(fun.items(), key=lambda kv: -kv[1]['2026'])[:30]]
        if estatal:
            out += ["", "### Empresas públicas e de economia mista (2026)"] + \
                   [f"- {k}: {mi(v)}" for k, v in estatal.most_common(30)]
        for chave, cnt in alvo_fav.items():
            out += ["", f"### Detalhe {chave} (2026)"] + [f"- {k}: {mi(v)}" for k, v in cnt.most_common(30)]
    return "\n".join(out)


if __name__ == "__main__":
    print(diag(sys.argv[1] if len(sys.argv) > 1 else ""))

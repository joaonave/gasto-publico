"""Sonda das bases seguintes (estrutura real antes de usar). Saída: dados/diag/fontes.md. Não publica.
- Siconfi DCA I-D (despesa por natureza: pessoal) e I-E (despesa por função), BH e uma cidade pequena, 2024.
- CGU: CEIS e CNEP (empresas punidas), arquivo do Portal.
- PNCP: termos aditivos de contratos (endpoint e campos).
"""
import csv
import io
import json
import zipfile
from collections import Counter
from datetime import date, timedelta

import requests

SICONFI = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca"


def despesa(out):
    for cod in ("3106200", "3162500"):
        for anexo in ("DCA-Anexo I-D", "DCA-Anexo I-E"):
            it = requests.get(SICONFI, params={"an_exercicio": 2024, "no_anexo": anexo, "id_ente": cod}, timeout=120).json()["items"]
            out.append(f"### {cod} 2024 {anexo}: {len(it)} linhas")
            if it:
                out.append(f"Campos: {list(it[0])}")
                out.append("Colunas: " + "; ".join(f"{k} ({n})" for k, n in Counter(i['coluna'] for i in it).most_common()))
                vistos = set()
                for i in it:
                    cc = i.get("cod_conta") or ""
                    if (anexo.endswith("I-E") and cc.count(".") <= 0) or (anexo.endswith("I-D") and cc.count(".") <= 2) \
                            or "Total" in cc:
                        k = (cc, i.get("coluna"))
                        if k not in vistos:
                            vistos.add(k)
                            out.append(f"  - {cc} | {i.get('conta')} | {i.get('coluna')} | {i.get('valor')}")
            out.append("")


def sancoes(out):
    for base in ("ceis", "cnep"):
        for k in range(0, 6):
            dia = (date.today() - timedelta(days=k)).strftime("%Y%m%d")
            r = requests.get(f"https://portaldatransparencia.gov.br/download-de-dados/{base}/{dia}", timeout=300)
            if r.status_code == 200 and r.content[:2] == b"PK":
                z = zipfile.ZipFile(io.BytesIO(r.content))
                nome = z.namelist()[0]
                leitor = csv.reader(io.TextIOWrapper(z.open(nome), encoding="latin-1"), delimiter=";")
                cab = next(leitor)
                linhas = list(leitor)
                out += [f"### {base.upper()} {dia}: {nome}, {len(linhas)} linhas", f"Colunas: {cab}",
                        f"Exemplo: {linhas[0] if linhas else ''}"]
                i_tipo = next((i for i, c in enumerate(cab) if "CATEGORIA" in c.upper()), None)
                if i_tipo is not None:
                    out.append(f"Categorias: {Counter(l[i_tipo] for l in linhas).most_common(12)}")
                i_ab = next((i for i, c in enumerate(cab) if "ABRANG" in c.upper()), None)
                if i_ab is not None:
                    out.append(f"Abrangência: {Counter(l[i_ab] for l in linhas).most_common(8)}")
                out.append("")
                break
            out.append(f"- {base} {dia}: HTTP {r.status_code}")


def aditivos(out):
    # contratos reais do acervo (show e publicidade)
    for cnpj, ano, seq in (("11097359000145", 2026, 79), ("18675983000121", 2026, 5), ("46523015000135", 2025, 300)):
        for url in (f"https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/contratos/{ano}/{seq}/termos",
                    f"https://pncp.gov.br/api/consulta/v1/orgaos/{cnpj}/contratos/{ano}/{seq}/termos"):
            r = requests.get(url, timeout=60)
            out.append(f"- {url}: HTTP {r.status_code} {r.text[:600]}")
    r = requests.get("https://pncp.gov.br/api/consulta/v1/contratos/atualizacao", timeout=60,
                     params={"dataInicial": "20261101", "dataFinal": "20261102", "pagina": 1})
    out.append(f"- atualizacao: HTTP {r.status_code} {r.text[:400]}")


if __name__ == "__main__":
    out = ["# Sonda 2: despesa, sanções, aditivos", ""]
    for f in (despesa, sancoes, aditivos):
        try:
            f(out)
        except Exception as e:  # noqa: BLE001
            out.append(f"{f.__name__}: ERRO {e}")
    print("\n".join(out))

"""Sonda as fontes novas antes de usar (estrutura real, não suposição). Saída: dados/diag/fontes.md. Não publica.

- Siconfi (Tesouro): DCA Anexo I-C (receitas) e I-E (despesa por função) de alguns municípios; lista de entes.
- TSE: votação por candidato × município × zona (2022), arquivos, colunas e amostra de deputado federal.
"""
import csv
import io
import zipfile
from collections import Counter

import requests

SICONFI = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/"
TSE = "https://cdn.tse.jus.br/estatistica/sead/odsele/votacao_candidato_munzona/votacao_candidato_munzona_2022.zip"
AMOSTRA = {"3106200": "Belo Horizonte-MG", "3162500": "São João del-Rei-MG", "1600303": "Macapá-AP"}


def _get(url, **params):
    r = requests.get(url, params=params, timeout=120)
    r.raise_for_status()
    return r.json()


def siconfi(out):
    out += ["## Siconfi", ""]
    try:
        entes = _get(SICONFI + "entes").get("items", [])
        out.append(f"Entes: {len(entes)} | exemplo: {entes[:2]}")
    except Exception as e:  # noqa: BLE001
        out.append(f"entes: ERRO {e}")
    for cod, nome in AMOSTRA.items():
        for ano in (2019, 2024):
            for anexo in ("DCA-Anexo I-C", "DCA-Anexo I-E"):
                try:
                    itens = _get(SICONFI + "dca", an_exercicio=ano, no_anexo=anexo, id_ente=cod).get("items", [])
                except Exception as e:  # noqa: BLE001
                    out.append(f"- {nome} {ano} {anexo}: ERRO {str(e)[:120]}")
                    continue
                out.append(f"### {nome} {ano} {anexo}: {len(itens)} linhas")
                if itens:
                    out.append(f"Campos: {list(itens[0].keys())}")
                    out.append("Colunas: " + "; ".join(f"{k} ({n})" for k, n in Counter(i.get('coluna') for i in itens).most_common()))
                    for i in itens:
                        cc = i.get("cod_conta") or ""
                        # só contas de 1º/2º nível (o resto é detalhe)
                        if anexo.endswith("I-C") and (cc.count(".") and cc.split(".")[2:] == ["0", "0", "00", "0", "0"] or
                                                      "Total" in cc or cc.startswith("RO1.1.1.") and cc.endswith(".0.0.00.0.0")):
                            out.append(f"  - {cc} | {i.get('conta')} | {i.get('coluna')} | {i.get('valor')}")
                        if "detalhe" in __import__("sys").argv and anexo.endswith("I-C") and cc.startswith("RO1.1.") \
                                and i.get("coluna") == "Receitas Brutas Realizadas":
                            out.append(f"  * {cc} | {i.get('conta')} | {i.get('valor')}")
                        if anexo.endswith("I-E") and len(cc) <= 6:
                            out.append(f"  - {cc} | {i.get('conta')} | {i.get('coluna')} | {i.get('valor')}")
                out.append("")


def tse(out):
    out += ["## TSE – votação por município e zona (2022)", ""]
    try:
        r = requests.get(TSE, timeout=900)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        out.append(f"download: ERRO {e}")
        return
    z = zipfile.ZipFile(io.BytesIO(r.content))
    out.append(f"Zip: {len(r.content) / 1e6:.0f} MB")
    for i in z.infolist()[:40]:
        out.append(f"- {i.filename}: {i.file_size / 1e6:.0f} MB")
    nome = next((i.filename for i in z.infolist() if i.filename.endswith("_AP.csv")), None)
    if not nome:
        return
    leitor = csv.DictReader(io.TextIOWrapper(z.open(nome), encoding="latin-1"), delimiter=";")
    out += ["", f"Colunas ({nome}): {leitor.fieldnames}"]
    cargos, n, amostra, turnos = Counter(), 0, [], Counter()
    for ln in leitor:
        n += 1
        cargos[ln.get("DS_CARGO")] += 1
        turnos[ln.get("NR_TURNO")] += 1
        if ln.get("DS_CARGO", "").upper().startswith("DEPUTADO FEDERAL") and len(amostra) < 3:
            amostra.append(ln)
    out += [f"Linhas: {n} | cargos: {dict(cargos)} | turnos: {dict(turnos)}", "Amostra deputado federal:"]
    out += [f"  {a}" for a in amostra]


if __name__ == "__main__":
    import sys
    out = ["# Sonda de fontes novas", ""]
    if "tse" not in sys.argv:
        siconfi(out)
    if "detalhe" not in sys.argv:
        tse(out)
    print("\n".join(out))

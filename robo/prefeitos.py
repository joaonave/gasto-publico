"""Partido do prefeito eleito em 2024 (TSE, candidatos), por código IBGE do município.

Gera dados/prefeitos.json uma vez: {"fonte": ..., "por_cod": {"3106200": {"nome": ..., "partido": ...}}}.
Partido = o da eleição de 2024 (troca de partido depois disso não aparece aqui).
Rodar: python -m robo.prefeitos
"""
import csv
import io
import json
import re
import unicodedata
import zipfile
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
ARQ = RAIZ / "dados" / "prefeitos.json"
URL = "https://cdn.tse.jus.br/estatistica/sead/odsele/consulta_cand/consulta_cand_2024.zip"
FONTE = "TSE, candidatos eleitos em 2024"


def _n(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().upper()
    return " ".join(re.sub(r"[^A-Z ]", " ", t).split())


def construir():
    pop = json.loads((RAIZ / "dados" / "populacao.json").read_text(encoding="utf-8"))["por_nome"]
    por_nome = {f"{_n(k.split('|')[0])}|{k.split('|')[1]}": c for k, c in pop.items()}
    r = requests.get(URL, timeout=900)
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    nomes = [n for n in z.namelist() if n.lower().endswith(".csv")]
    brasil = [n for n in nomes if "BRASIL" in n.upper()]
    por_cod, sem_par = {}, []
    for nome in brasil or nomes:
        txt = z.read(nome).decode("latin-1")
        for ln in csv.DictReader(io.StringIO(txt), delimiter=";"):
            if ln.get("DS_CARGO", "").upper() != "PREFEITO" or not ln.get("DS_SIT_TOT_TURNO", "").upper().startswith("ELEITO"):
                continue
            chave = f"{_n(ln['NM_UE'])}|{ln['SG_UF']}"
            cod = por_nome.get(chave)
            if not cod:
                sem_par.append(chave)
                continue
            por_cod[cod] = {"nome": ln.get("NM_URNA_CANDIDATO", "").title(), "partido": ln.get("SG_PARTIDO", "")}
    d = {"fonte": FONTE, "por_cod": por_cod}
    ARQ.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    print(f"prefeitos: {len(por_cod)} municípios | sem correspondência IBGE: {len(sem_par)} {sem_par[:15]}")


def carregar():
    if ARQ.exists():
        return json.loads(ARQ.read_text(encoding="utf-8")).get("por_cod", {})
    return {}


if __name__ == "__main__":
    construir()

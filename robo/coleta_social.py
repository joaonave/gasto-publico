"""IDHM (PNUD 2010, via IBGE Cidades) e Novo Bolsa Família (Portal da Transparência) por município, para
confrontar com "quanto da receita da prefeitura é repasse".

Cuidados:
- IDHM é de 2010 (último municipal do PNUD): o post diz o ano.
- Bolsa Família: mês de referência mais recente disponível, igual para todas as cidades; famílias e valor do mês.
  Sem resposta para a cidade = sem dado (nunca zero).
Uso: python -m robo.coleta_social   (precisa de PORTAL_KEY)
"""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import requests

from .municipio import CIDADES, IDHM_IND

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "dados" / "indicadores"
BF = "https://api.portaldatransparencia.gov.br/api-de-dados/novo-bolsa-familia-por-municipio"


def _cods():
    return sorted(set(json.loads((RAIZ / "dados" / "populacao.json").read_text(encoding="utf-8"))["por_nome"].values()))


def idhm():
    def um(cod):
        for t in range(4):
            try:
                r = requests.get(CIDADES.format(cod=cod), timeout=60)
                r.raise_for_status()
                for ind in r.json():
                    if ind.get("id") == IDHM_IND and ind.get("res"):
                        v = ind["res"][0]["res"].get("2010")
                        return cod, float(v) if v not in (None, "", "-") else None
                return cod, None
            except Exception:  # noqa: BLE001
                time.sleep(3 * (t + 1))
        return cod, "erro"
    with ThreadPoolExecutor(8) as ex:
        d = dict(ex.map(um, _cods()))
    PASTA.mkdir(parents=True, exist_ok=True)
    (PASTA / "idhm.json").write_text(json.dumps({"fonte": "PNUD/IBGE Cidades, IDHM 2010", "idhm": d}), encoding="utf-8")
    print(f"IDHM: {sum(1 for v in d.values() if isinstance(v, float))} com valor, "
          f"{sum(1 for v in d.values() if v == 'erro')} erro, {sum(1 for v in d.values() if v is None)} sem dado", flush=True)


def bolsa_familia():
    key = os.environ.get("PORTAL_KEY")
    if not key:
        print("Bolsa Família: sem PORTAL_KEY")
        return
    s = requests.Session()
    s.headers.update({"chave-api-dados": key, "Accept": "application/json"})

    def get(mes, cod):
        for t in range(5):
            r = s.get(BF, params={"mesAno": mes, "codigoIbge": cod, "pagina": 1}, timeout=60)
            if r.status_code == 429:
                time.sleep(20 * (t + 1))
                continue
            r.raise_for_status()
            return r.json()
        raise RuntimeError("429 persistente")

    # mês mais recente com dado (testa em São Paulo)
    hoje = date.today()
    mes = None
    for k in range(1, 8):
        m = (hoje.year * 12 + hoje.month - 1 - k)
        cand = f"{m // 12}{m % 12 + 1:02d}"
        resp = get(cand, "3550308")
        if resp:
            mes = cand
            print(f"Bolsa Família: mês {mes}; exemplo SP: {str(resp)[:300]}", flush=True)
            break
    if not mes:
        print("Bolsa Família: nenhum mês com dado nos últimos 7")
        return
    d = {}
    for i, cod in enumerate(_cods()):
        try:
            resp = get(mes, cod)
            if resp:
                x = resp[0]
                d[cod] = {"familias": x.get("quantidadeBeneficiados"), "valor": x.get("valor")}
            else:
                d[cod] = None
        except Exception as e:  # noqa: BLE001
            d[cod] = {"erro": str(e)[:60]}
        time.sleep(0.16)  # limite do Portal: 400 por minuto
        if i % 500 == 0:
            print(f"  {i} cidades", flush=True)
    PASTA.mkdir(parents=True, exist_ok=True)
    (PASTA / "bolsa_familia.json").write_text(json.dumps({"fonte": "Portal da Transparência, Novo Bolsa Família",
                                                           "mes": mes, "dados": d}), encoding="utf-8")
    print(f"Bolsa Família {mes}: {sum(1 for v in d.values() if v and 'erro' not in v)} com dado", flush=True)


BF_ZIP = "https://portaldatransparencia.gov.br/download-de-dados/novo-bolsa-familia/{mes}"


def bolsa_familia_arquivo():
    """Sem chave da API: arquivo mensal do Portal (uma linha por família paga). Só a soma por município é
    guardada — nada de nome, CPF ou NIS. Código do município no arquivo é do SIAFI: casa por nome + UF (IBGE)."""
    import csv
    import io
    import re
    import tempfile
    import unicodedata
    import zipfile

    def n(t):
        t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
        return " ".join(re.sub(r"[-']", " ", t.upper()).split())
    por_nome = json.loads((RAIZ / "dados" / "populacao.json").read_text(encoding="utf-8"))["por_nome"]
    ibge = {(n(k.split("|")[0]), k.split("|")[1]): c for k, c in por_nome.items()}
    from .tse import ALIAS
    hoje = date.today()
    for k in range(1, 6):
        m = hoje.year * 12 + hoje.month - 1 - k
        mes = f"{m // 12}{m % 12 + 1:02d}"
        with tempfile.NamedTemporaryFile(suffix=".zip") as tmp:
            r = requests.get(BF_ZIP.format(mes=mes), stream=True, timeout=600)
            if r.status_code != 200:
                print(f"Bolsa Família {mes}: HTTP {r.status_code}", flush=True)
                continue
            for bloco in r.iter_content(1 << 20):
                tmp.write(bloco)
            tmp.flush()
            z = zipfile.ZipFile(tmp.name)
            nome = next(i.filename for i in z.infolist() if i.filename.lower().endswith(".csv"))
            leitor = csv.reader(io.TextIOWrapper(z.open(nome), encoding="latin-1"), delimiter=";")
            cab = [n(c) for c in next(leitor)]
            print(f"Bolsa Família {mes}: colunas {cab}", flush=True)
            iu, im, iv = cab.index("UF"), cab.index("NOME MUNICIPIO"), cab.index("VALOR PARCELA")
            d, sem = {}, {}
            for ln in leitor:
                nm, uf = n(ln[im]), ln[iu]
                cod = ibge.get((ALIAS.get((nm, uf), nm), uf))
                if not cod:
                    sem[f"{nm}-{uf}"] = sem.get(f"{nm}-{uf}", 0) + 1
                    continue
                x = d.setdefault(cod, {"familias": 0, "valor": 0.0})
                x["familias"] += 1
                x["valor"] += float(ln[iv].replace(".", "").replace(",", ".") or 0)
            PASTA.mkdir(parents=True, exist_ok=True)
            (PASTA / "bolsa_familia.json").write_text(json.dumps(
                {"fonte": f"Portal da Transparência, Novo Bolsa Família, arquivo {mes}", "mes": mes, "dados": d,
                 "qa": {"municipios_sem_ibge": sem}}), encoding="utf-8")
            print(f"Bolsa Família {mes}: {len(d)} municípios, {sum(x['familias'] for x in d.values())} famílias, "
                  f"R$ {sum(x['valor'] for x in d.values()) / 1e9:.2f} bi; sem IBGE: {len(sem)} {list(sem)[:8]}", flush=True)
            return


if __name__ == "__main__":
    import sys
    if "bf" not in sys.argv:
        idhm()
    if "idhm" not in sys.argv:
        if os.environ.get("PORTAL_KEY"):
            bolsa_familia()
        else:
            bolsa_familia_arquivo()

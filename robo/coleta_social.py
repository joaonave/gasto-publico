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


if __name__ == "__main__":
    import sys
    if "bf" not in sys.argv:
        idhm()
    if "idhm" not in sys.argv:
        bolsa_familia()

"""Séries anuais de indicadores por município, para "recebeu X × o indicador mudou?".

Homicídios (SIM/DataSUS, causa básica X85–Y09, município de RESIDÊNCIA), por ano, só anos FINAIS (os
preliminares mudam: ficam fora). População por ano: estimativas IBGE (SIDRA 6579) + Censo 2022 (SIDRA 4709).
Cuidados para não errar:
- cidade pequena: 1 ou 2 mortes mudam muito a taxa → só usar taxa com população ≥ 20 mil ou média de 3 anos;
- ano sem arquivo final no DataSUS = sem dado (nunca zero);
- correlação com emenda não é causa: o post mostra as duas séries lado a lado, sem "por causa de".
Uso: python -m robo.indicadores 2015 2024
"""
import ftplib
import io
import json
import re
import sys
import tempfile
import time
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
ARQ = RAIZ / "dados" / "indicadores" / "homicidios_serie.json"
UFS = ("AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO").split()
_AGRESSAO = re.compile(r"^(X8[5-9]|X9\d|Y0\d)")
SIDRA_EST = "https://apisidra.ibge.gov.br/values/t/6579/n6/all/v/9324/p/{anos}"
SIDRA_CENSO = "https://apisidra.ibge.gov.br/values/t/4709/n6/all/v/93/p/2022"


def populacao(anos):
    pop = {}
    for url in (SIDRA_EST.format(anos=",".join(str(a) for a in anos if a != 2022)), SIDRA_CENSO):
        try:
            for r in requests.get(url, timeout=300).json()[1:]:
                if r.get("V") not in (None, "", "-", "..."):
                    pop.setdefault(r["D3C"], {})[r["D1C"][:6]] = int(r["V"])
        except Exception as e:  # noqa: BLE001
            print(f"  população {url[:60]}: indisponível ({e})")
    return pop


def _salvar_parcial(serie, faltou):
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    ant = json.loads(ARQ.read_text(encoding="utf-8")) if ARQ.exists() else {}
    h = dict(ant.get("homicidios", {}), **serie)
    ARQ.write_text(json.dumps(dict(ant, homicidios=h, anos_sem_dado_final=sorted(set(faltou)))), encoding="utf-8")


def homicidios(anos):
    from dbfread import DBF
    from pyreaddbc import dbc2dbf
    serie, faltou = {}, []
    ftp = ftplib.FTP("ftp.datasus.gov.br", timeout=120)
    ftp.login()
    ftp.cwd("/dissemin/publicos/SIM/CID10/DORES")
    with tempfile.TemporaryDirectory() as tmp:
        for ano in anos:
            nomes = [f"DO{uf}{ano}.dbc" for uf in UFS]
            por_mun, incompleto = {}, False
            for nome in nomes:
                dbc, dbf = Path(tmp) / nome, Path(tmp) / (nome[:-4] + ".dbf")
                buf = io.BytesIO()
                try:
                    ftp.retrbinary(f"RETR {nome}", buf.write)
                except ftplib.error_perm:
                    incompleto = True  # ano sem arquivo final de alguma UF: fica de fora inteiro
                    print(f"  {nome}: não existe (ano não fechado)", flush=True)
                    break
                except Exception as e:  # noqa: BLE001  FTP do DataSUS é instável: reconecta com espera crescente
                    print(f"  {nome}: {type(e).__name__} {e}; reconectando", flush=True)
                    for t in range(5):
                        time.sleep(60 * (t + 1))
                        try:
                            ftp = ftplib.FTP("ftp.datasus.gov.br", timeout=180)
                            ftp.login()
                            ftp.cwd("/dissemin/publicos/SIM/CID10/DORES")
                            buf = io.BytesIO()
                            ftp.retrbinary(f"RETR {nome}", buf.write)
                            break
                        except Exception as e2:  # noqa: BLE001
                            print(f"    tentativa {t + 1}: {type(e2).__name__}", flush=True)
                    else:
                        raise RuntimeError(f"DataSUS fora do ar em {nome}; os anos já baixados ficam salvos")
                dbc.write_bytes(buf.getvalue())
                dbc2dbf(str(dbc), str(dbf))
                for r in DBF(str(dbf), encoding="latin-1", load=False):
                    if _AGRESSAO.match(str(r.get("CAUSABAS") or "")):
                        m = str(r.get("CODMUNRES") or "")[:6]
                        por_mun[m] = por_mun.get(m, 0) + 1
                dbc.unlink()
                dbf.unlink()
            if incompleto:
                faltou.append(ano)
                continue
            serie[str(ano)] = por_mun
            print(f"  homicídios {ano}: {sum(por_mun.values())}", flush=True)
            _salvar_parcial(serie, faltou)
    ftp.quit()
    return serie, faltou


if __name__ == "__main__":
    import traceback
    sys.excepthook = lambda *e: traceback.print_exception(*e, file=sys.stdout)
    a, b = (int(x) for x in (sys.argv[1:3] if len(sys.argv) > 2 else (2015, 2024)))
    anos = list(range(a, b + 1))
    if ARQ.exists():  # retoma: anos já baixados não são baixados de novo
        feitos = set(json.loads(ARQ.read_text(encoding="utf-8")).get("homicidios", {}))
        anos = [a_ for a_ in anos if str(a_) not in feitos]
    serie, faltou = homicidios(anos)
    serie = dict(json.loads(ARQ.read_text(encoding="utf-8")).get("homicidios", {}), **serie) if ARQ.exists() else serie
    pop = populacao([int(x) for x in serie])
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    ARQ.write_text(json.dumps({"fonte": "SIM/DataSUS (DORES, anos finais) e IBGE (SIDRA 6579, 4709)",
                               "anos_sem_dado_final": faltou, "homicidios": serie, "populacao": pop}),
                   encoding="utf-8")
    print(f"anos com dado final: {sorted(serie)} | sem: {faltou}")

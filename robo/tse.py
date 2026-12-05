"""Votos de 2022 por município (TSE) dos deputados federais e senadores: base para cruzar "onde o parlamentar
teve voto" com "para onde mandou emenda".

Método (conferido na sonda de 05/12/2026, dados/diag/fontes.md):
- Arquivo por UF, uma linha por candidato × município × ZONA: somar as zonas.
- Código de município do TSE NÃO é o do IBGE: casar por nome + UF (lista do IBGE); o que não casar fica de fora
  e é contado no relatório (nunca vira outro município).
- Só 1º turno, cargos Deputado Federal e Senador; votos nominais válidos.
- Parlamentar atual ↔ candidato de 2022: nome de urna + UF iguais ao cadastro (Câmara/Senado). Ambíguo = fora.
- Correlação não é causa: o dado mostra coincidência entre voto e emenda, nunca "comprou voto".
Uso: python -m robo.tse
"""
import csv
import io
import json
import unicodedata
import zipfile
from collections import defaultdict
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
ARQ = RAIZ / "dados" / "tse" / "votos_2022.json"
URL = "https://cdn.tse.jus.br/estatistica/sead/odsele/votacao_candidato_munzona/votacao_candidato_munzona_2022.zip"
CARGOS = {"DEPUTADO FEDERAL": "Dep.", "SENADOR": "Sen."}
# grafia do TSE ≠ IBGE (cada par conferido contra a lista do IBGE em 05/12/2026; Gov. Edison Lobão-MA não está
# na lista de população usada e fica de fora, registrado no QA)
ALIAS = {("CAMACA", "BA"): "CAMACAN", ("DONA EUSEBIA", "MG"): "DONA EUZEBIA",
         ("SAO THOME DAS LETRAS", "MG"): "SAO TOME DAS LETRAS", ("BARAO DE MONTE ALTO", "MG"): "BARAO DO MONTE ALTO",
         ("ELDORADO DOS CARAJAS", "PA"): "ELDORADO DO CARAJAS", ("SANTA ISABEL DO PARA", "PA"): "SANTA IZABEL DO PARA",
         ("SANTO ANTONIO DO LEVERGER", "MT"): "SANTO ANTONIO DE LEVERGER", ("BOA SAUDE", "RN"): "JANUARIO CICCO",
         ("ALVORADA DO OESTE", "RO"): "ALVORADA D OESTE", ("ESPIGAO DO OESTE", "RO"): "ESPIGAO D OESTE",
         ("SAO LUIZ", "RR"): "SAO LUIZ DO ANAUA", ("AMPARO DE SAO FRANCISCO", "SE"): "AMPARO DO SAO FRANCISCO",
         ("SAO LUIS DO PARAITINGA", "SP"): "SAO LUIZ DO PARAITINGA"}


def _n(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return " ".join(t.upper().replace("'", " ").replace("-", " ").split())


def construir():
    from . import emendas, pontos
    pop = pontos.Populacao(RAIZ / "dados" / "populacao.json")
    ibge = {}
    for chave, cod in pop.por_nome.items():
        nome, uf = chave.split("|")
        ibge[(_n(nome), uf)] = cod
    cadastro = emendas.parlamentares()
    por_urna = defaultdict(list)
    for k, c in cadastro.items():
        por_urna[(_n(c["nome"]), c["uf"], c["cargo"])].append(k)

    z = zipfile.ZipFile(io.BytesIO(requests.get(URL, timeout=1200).content))
    votos = defaultdict(lambda: defaultdict(int))        # SQ -> cod_ibge -> votos
    total = defaultdict(lambda: defaultdict(int))        # (cargo, cod_ibge) -> votos válidos do cargo
    info, sem_mun = {}, defaultdict(int)
    for item in z.infolist():
        if not item.filename.endswith(".csv") or item.filename.endswith(("_BR.csv", "_BRASIL.csv", "_ZZ.csv")):
            continue
        for ln in csv.DictReader(io.TextIOWrapper(z.open(item), encoding="latin-1"), delimiter=";"):
            cargo = CARGOS.get(_n(ln["DS_CARGO"]))
            if not cargo or ln["NR_TURNO"] != "1":
                continue
            nm = _n(ln["NM_MUNICIPIO"])
            cod = ibge.get((ALIAS.get((nm, ln["SG_UF"]), nm), ln["SG_UF"]))
            if not cod:
                sem_mun[f"{ln['NM_MUNICIPIO']}-{ln['SG_UF']}"] += 1
                continue
            v = int(ln["QT_VOTOS_NOMINAIS_VALIDOS"] or 0)
            sq = ln["SQ_CANDIDATO"]
            votos[sq][cod] += v
            total[cargo][cod] += v
            info[sq] = {"urna": ln["NM_URNA_CANDIDATO"], "civil": ln["NM_CANDIDATO"], "uf": ln["SG_UF"],
                        "partido_2022": ln["SG_PARTIDO"], "cargo": cargo, "situacao": ln["DS_SIT_TOT_TURNO"]}
    candidatos, casados, ambiguos = {}, 0, []
    for sq, i in info.items():
        chaves = por_urna.get((_n(i["urna"]), i["uf"], i["cargo"]), [])
        if len(chaves) != 1:
            if len(chaves) > 1:
                ambiguos.append(i["urna"])
            continue
        casados += 1
        candidatos[chaves[0]] = dict(i, sq=sq, total=sum(votos[sq].values()), municipios=dict(votos[sq]))
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    ARQ.write_text(json.dumps({"fonte": URL, "parlamentares": candidatos,
                               "total_cargo": {c: dict(t) for c, t in total.items()},
                               "qa": {"parlamentares_no_cadastro": len(cadastro), "casados": casados,
                                      "ambiguos": ambiguos, "municipios_sem_ibge": dict(sem_mun)}},
                              ensure_ascii=False), encoding="utf-8")
    print(f"TSE 2022: {casados} parlamentares casados de {len(cadastro)} no cadastro | ambíguos: {len(ambiguos)} | "
          f"municípios TSE sem IBGE: {len(sem_mun)} {list(sem_mun)[:10]}")


if __name__ == "__main__":
    construir()

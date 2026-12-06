"""Receitas das prefeituras por ano (Siconfi/Tesouro, DCA Anexo I-C): quanto vem de tributo próprio e quanto de
repasse. Base para "a prefeitura vive de repasse?" e para cruzar com emendas.

Método (conferido na sonda de 05/12/2026, dados/diag/fontes.md):
- Só contas "RO" (orçamentárias). "RO7/RO8/RI..." são intraorçamentárias: ficam fora (dupla contagem).
- Valor líquido = "Receitas Brutas Realizadas" − "Deduções - FUNDEB" − "Outras Deduções da Receita".
- Tributo próprio = RO1.1 (impostos, taxas e contribuições de melhoria).
- Repasses = RO1.7 (transferências correntes) + RO2.4 (transferências de capital).
- Total = RO1.0 + RO2.0 (correntes + capital), sem intra.
- Prefeitura que não entregou a DCA no ano fica sem dado (nunca zero).
- Comparação entre anos só em valor real (IPCA, BCB série 433), nunca nominal.
Uso: python -m robo.siconfi 2019 2025   (anos já baixados são pulados, menos o último)
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "dados" / "siconfi"
API = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/"
BCB_IPCA = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.433/dados?formato=json&dataInicial=01/01/{a}&dataFinal=31/12/{b}"
CONTAS = {"trib": "RO1.1.0.0.00.0.0", "transf_corr": "RO1.7.0.0.00.0.0", "transf_cap": "RO2.4.0.0.00.0.0",
          "correntes": "RO1.0.0.0.00.0.0", "capital": "RO2.0.0.0.00.0.0"}
BRUTA, DED = "Receitas Brutas Realizadas", ("Deduções - FUNDEB", "Outras Deduções da Receita")
# Impostos um a um, PELO NOME: o código da conta mudou no ementário (2019: IPTU = 1.1.1.8.01.1.0, ISS = 1.1.1.8.02.3.0;
# 2024: IPTU = 1.1.1.2.50.0.0, ISS = 1.1.1.4.51.x). Usa a conta de nível mais alto que casa com o nome.
IMPOSTOS = {"iptu": r"Propriedade Predial e Territorial Urbana", "iss": r"Impostos? sobre Servi[çc]os",
            "itbi": r"Transmiss\S{0,3}\s*\S?Inter Vivos", "irrf": r"Renda - Retido na Fonte\s*$"}


def _get(path, tentativas=4, **params):
    for i in range(tentativas):
        try:
            r = requests.get(API + path, params=params, timeout=60)
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(str(r.status_code))
            r.raise_for_status()
            return r.json().get("items", [])
        except (requests.RequestException, ValueError):
            if i == tentativas - 1:
                raise
            time.sleep(3 * (i + 1))


def resumo(itens):
    """Linhas da DCA I-C de um município → valores líquidos por grupo (None se não entregou)."""
    if not itens:
        return None
    v = {k: 0.0 for k in CONTAS}
    achou = set()
    for i in itens:
        for k, conta in CONTAS.items():
            if i.get("cod_conta") == conta:
                x = float(i.get("valor") or 0)
                if i.get("coluna") == BRUTA:
                    v[k] += x
                    achou.add(k)
                elif i.get("coluna") in DED:
                    v[k] -= x
    if "correntes" not in achou:
        return None
    for nome, rx in IMPOSTOS.items():
        cand = {}
        for i in itens:
            cc = i.get("cod_conta") or ""
            if cc.startswith("RO1.1.") and re.search(rx, i.get("conta") or "", re.IGNORECASE):
                cand.setdefault(cc, 0.0)
                x = float(i.get("valor") or 0)
                cand[cc] += x if i.get("coluna") == BRUTA else -x if i.get("coluna") in DED else 0
        if cand:
            topo = min(cand, key=lambda c: len(c.rstrip("0.")))  # conta mais agregada (pai) com esse nome
            v[nome] = cand[topo]
    out = {"trib": v["trib"], "repasses": v["transf_corr"] + v["transf_cap"], "total": v["correntes"] + v["capital"],
           "pop": itens[0].get("populacao"), **{k: v[k] for k in IMPOSTOS if k in v}}
    out["alertas"] = conferir(out)
    if sum(out.get(k, 0) for k in IMPOSTOS) > out["trib"] * 1.02:
        out["alertas"].append("soma dos impostos maior que o tributo próprio")
    return {k: (round(x, 2) if isinstance(x, float) else x) for k, x in out.items()}


def conferir(r):
    """QA interno: incoerência contábil = alerta (o dado não vira post)."""
    a = []
    if r["total"] <= 0:
        a.append("total não positivo")
    if r["trib"] < 0 or r["repasses"] < 0:
        a.append("grupo negativo")
    if r["trib"] + r["repasses"] > r["total"] * 1.02:
        a.append("tributo + repasse maior que o total")
    return a


def coletar(ano, entes):
    def um(e):
        try:
            return str(e["cod_ibge"]), resumo(_get("dca", an_exercicio=ano, no_anexo="DCA-Anexo I-C", id_ente=e["cod_ibge"]))
        except Exception as ex:  # noqa: BLE001
            return str(e["cod_ibge"]), {"erro": str(ex)[:80]}
    with ThreadPoolExecutor(12) as ex:
        dados = dict(ex.map(um, entes))
    PASTA.mkdir(parents=True, exist_ok=True)
    ok = sum(1 for v in dados.values() if v and "erro" not in v)
    sem = sum(1 for v in dados.values() if v is None)
    (PASTA / f"{ano}.json").write_text(json.dumps({"ano": ano, "municipios": len(entes), "com_dado": ok,
                                                   "sem_dca": sem, "dados": dados}, ensure_ascii=False),
                                       encoding="utf-8")
    print(f"Siconfi {ano}: {ok} com dado, {sem} sem DCA, {len(entes) - ok - sem} com erro")


def refazer_erros(ano, entes):
    """Prefeituras que deram erro de consulta (429 = limite da API) são consultadas de novo, devagar."""
    arq = PASTA / f"{ano}.json"
    d = json.loads(arq.read_text(encoding="utf-8"))
    por_cod = {str(e["cod_ibge"]): e for e in entes}
    erros = [c for c, v in d["dados"].items() if v and "erro" in v]
    for c in erros:
        try:
            d["dados"][c] = resumo(_get("dca", tentativas=6, an_exercicio=ano, no_anexo="DCA-Anexo I-C",
                                        id_ente=por_cod[c]["cod_ibge"]))
        except Exception as ex:  # noqa: BLE001
            d["dados"][c] = {"erro": str(ex)[:80]}
        time.sleep(0.5)
    d["com_dado"] = sum(1 for v in d["dados"].values() if v and "erro" not in v)
    d["sem_dca"] = sum(1 for v in d["dados"].values() if v is None)
    arq.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    resto = sum(1 for v in d["dados"].values() if v and "erro" in v)
    print(f"Siconfi {ano}: refeitas {len(erros)} consultas com erro; ainda com erro: {resto}", flush=True)


def ipca_fatores(ate):
    """Fator para levar valor de cada ano a preços de `ate` (IPCA acumulado no ano, BCB série 433)."""
    serie = requests.get(BCB_IPCA.format(a=2015, b=ate), timeout=60).json()
    anual = {}
    for p in serie:
        a = int(p["data"][-4:])
        anual[a] = anual.get(a, 1.0) * (1 + float(p["valor"]) / 100)
    fat, acc = {}, 1.0
    for a in range(ate, 2014, -1):
        fat[a] = acc
        acc *= anual.get(a, 1.0)
    return fat


if __name__ == "__main__":
    import subprocess
    a, b = (int(x) for x in (sys.argv[1:3] if len(sys.argv) > 2 else (2019, 2025)))
    entes = [e for e in _get("entes", tentativas=8) if e.get("esfera") == "M"]
    print(f"entes municipais: {len(entes)}", flush=True)
    for ano in range(b, a - 1, -1):  # do mais recente para trás: o que mais importa chega primeiro
        t = time.time()
        try:
            if (PASTA / f"{ano}.json").exists() and ano != b and "--tudo" not in sys.argv:
                refazer_erros(ano, entes)
            else:
                coletar(ano, entes)
                refazer_erros(ano, entes)
        except Exception as e:  # noqa: BLE001
            print(f"Siconfi {ano}: FALHOU ({e})", flush=True)
            continue
        print(f"  ({time.time() - t:.0f}s)", flush=True)
        # grava cada ano no repositório na hora (se o job cair depois, o ano já baixado fica)
        if "--commit" in sys.argv:
            subprocess.run(f"git add dados/siconfi && git commit -qm 'Siconfi {ano}' && "
                           "git pull -q --rebase --autostash -X theirs origin main && git push -q", shell=True)

"""QA das fontes novas (Siconfi, TSE, homicídios): cobertura, coerência e valores fora do padrão.
Nada destas bases vira post sem passar aqui. Saída: dados/diag/qa_fontes.md
"""
import json
import statistics
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _siconfi(out):
    out += ["## Siconfi (receitas das prefeituras)", ""]
    pasta = RAIZ / "dados" / "siconfi"
    anos = sorted(p.stem for p in pasta.glob("[0-9]*.json")) if pasta.exists() else []
    if not anos:
        out.append("- sem dados ainda")
        return
    prev = None
    for ano in anos:
        d = json.loads((pasta / f"{ano}.json").read_text(encoding="utf-8"))
        dados = {k: v for k, v in d["dados"].items() if v and "erro" not in v}
        alertas = sum(1 for v in dados.values() if v.get("alertas"))
        dep = [v["repasses"] / v["total"] for v in dados.values() if v["total"] > 0 and not v.get("alertas")]
        out.append(f"- {ano}: {len(dados)}/{d['municipios']} com DCA, {d['sem_dca']} sem DCA, "
                   f"{sum(1 for v in d['dados'].values() if v and 'erro' in v)} com erro de consulta, {alertas} com alerta; "
                   f"repasse/receita mediana {statistics.median(dep):.0%}; "
                   f"total Brasil R$ {sum(v['total'] for v in dados.values()) / 1e9:,.0f} bi".replace(",", "."))
        if prev:
            saltos = [(k, v["total"] / prev[k]["total"]) for k, v in dados.items()
                      if k in prev and prev[k]["total"] > 0 and (v["total"] / prev[k]["total"] > 2 or v["total"] / prev[k]["total"] < 0.5)]
            out.append(f"  - receita total dobrou ou caiu à metade vs {int(ano) - 1} (nominal): {len(saltos)} prefeituras "
                       f"→ fora dos posts até conferir; ex.: {saltos[:5]}")
        prev = dados
    ruins = siconfi_implausiveis()
    (pasta / "implausiveis.json").write_text(json.dumps(ruins), encoding="utf-8")
    out.append(f"- valores implausíveis (receita > 3x ou < 1/3 da própria mediana): {len(ruins)} prefeitura-ano, gravados "
               f"em dados/siconfi/implausiveis.json e excluídos; ex.: {ruins[:6]}")
    limpo = {}
    for arq in sorted(pasta.glob("[0-9]*.json")):
        d = json.loads(arq.read_text(encoding="utf-8"))["dados"]
        fora = {c for c, a, _ in ruins if a == arq.stem}
        limpo[arq.stem] = sum(v["total"] for c, v in d.items() if v and "erro" not in v and c not in fora)
    out.append("- total Brasil sem implausíveis: " + ", ".join(f"{a}: R$ {v / 1e9:,.0f} bi".replace(",", ".")
                                                             for a, v in limpo.items()))


def siconfi_implausiveis():
    """(cod, ano) cuja receita total é > 3x ou < 1/3 da mediana dos OUTROS anos da mesma prefeitura: erro de
    declaração na fonte (ex.: São João de Meriti-RJ declarou R$ 365 bi em 2023). Fica fora de qualquer post."""
    pasta = RAIZ / "dados" / "siconfi"
    por = {}
    for arq in sorted(pasta.glob("[0-9]*.json")):
        for c, v in json.loads(arq.read_text(encoding="utf-8"))["dados"].items():
            if v and "erro" not in v and v["total"] > 0:
                por.setdefault(c, {})[arq.stem] = v["total"]
    ruins = []
    for c, anos in por.items():
        for a, v in anos.items():
            outros = [x for b, x in anos.items() if b != a]
            if len(outros) >= 3:
                med = statistics.median(outros)
                if v > 3 * med or v < med / 3:
                    ruins.append((c, a, round(v / med, 2)))
    return ruins


def _tse(out):
    out += ["", "## TSE 2022 (votos por município)", ""]
    arq = RAIZ / "dados" / "tse" / "votos_2022.json"
    if not arq.exists():
        out.append("- sem dados ainda")
        return
    d = json.loads(arq.read_text(encoding="utf-8"))
    q = d["qa"]
    out.append(f"- parlamentares casados: {q['casados']} de {q['parlamentares_no_cadastro']} no cadastro "
               f"(fora: suplentes/sem candidatura em 2022/nome de urna diferente); ambíguos: {len(q['ambiguos'])}")
    out.append(f"- municípios do TSE sem IBGE: {q['municipios_sem_ibge']}")
    fora_uf = []
    poucos = []
    for k, p in d["parlamentares"].items():
        if p["total"] < 5000 and p["cargo"] == "Dep.":
            poucos.append((k, p["total"]))
        # todo voto tem que ser de município da UF do candidato (código IBGE começa com o código da UF)
        ufs = {c[:2] for c in p["municipios"]}
        if len(ufs) > 1:
            fora_uf.append(k)
    out.append(f"- votos fora da UF do candidato (erro de casamento de município): {fora_uf or 'nenhum'}")
    out.append(f"- deputados com menos de 5 mil votos (conferir casamento): {poucos or 'nenhum'}")


def _homicidios(out):
    out += ["", "## Homicídios por ano (SIM/DataSUS)", ""]
    arq = RAIZ / "dados" / "indicadores" / "homicidios_serie.json"
    if not arq.exists():
        out.append("- sem dados ainda")
        return
    d = json.loads(arq.read_text(encoding="utf-8"))
    for ano, por in sorted(d["homicidios"].items()):
        tot = sum(por.values())
        ok = "ok" if 30_000 <= tot <= 70_000 else "FORA DA FAIXA ESPERADA (30–70 mil)"
        out.append(f"- {ano}: {tot:,} homicídios ({ok}); população do ano: "
                   f"{'sim' if ano in d['populacao'] else 'NÃO (taxa usa ano mais próximo)'}".replace(",", "."))
    out.append(f"- anos sem dado final: {d['anos_sem_dado_final']}")


if __name__ == "__main__":
    out = ["# QA das fontes novas", ""]
    _siconfi(out)
    _tse(out)
    _homicidios(out)
    print("\n".join(out))

"""Formato 2: arrecadação própria caindo × emendas subindo, com o imposto que puxou a queda.

Regras (para não virar fake news):
- valores reais (IPCA) a preços de 2025; base = média de 2022-2023; a queda tem de valer também contra 2024;
- fora: prefeitura com ano implausível no Siconfi (2022-2025), base com pico (2022 e 2023 muito diferentes),
  população < 20 mil;
- imposto "que puxou": só se veio declarado (> 0) nos 4 anos (conta reclassificada entre anos não serve)
  e responde por >= 50% da queda;
- emendas = pago a favorecido que é a própria prefeitura (esfera municipal), por ano do pagamento.
Saída: dados/diag/formato2.md (candidatos + post de exemplo). Não publica nada.
"""
import json
import re
import statistics
import unicodedata
from collections import defaultdict

from .bases2 import DIAG, RAIZ

IPCA = {2022: 5.79, 2023: 4.62, 2024: 4.83, 2025: 4.26}
IMPOSTOS = {"iptu": "IPTU", "iss": "ISS", "itbi": "ITBI", "irrf": "IR retido"}
POP_MIN = 20000
QUEDA_MIN = 0.15


def fator(ano):
    """Multiplica um valor de `ano` para levá-lo a preços de 2025."""
    f = 1.0
    for a in range(ano + 1, 2026):
        f *= 1 + IPCA[a] / 100
    return f


def implausiveis():
    """Recalcula com os arquivos atuais (a lista salva pode ser de antes da recoleta)."""
    from .qa_fontes import siconfi_implausiveis
    return {(c, int(a)) for c, a, _ in siconfi_implausiveis()}


def candidatos(sic, ruins, emendas):
    out = []
    for c, v25 in sic[2025].items():
        anos = {a: sic[a].get(c) for a in (2022, 2023, 2024, 2025)}
        if any(not v or "erro" in v or not v.get("trib") for v in anos.values()):
            continue
        if any((c, a) in ruins for a in anos) or (v25.get("pop") or 0) < POP_MIN:
            continue
        real = {a: anos[a]["trib"] * fator(a) for a in anos}
        if not 0.67 <= real[2022] / real[2023] <= 1.5:
            continue  # base com pico: a "queda" seria só volta ao normal
        base = (real[2022] + real[2023]) / 2
        queda = 1 - real[2025] / base
        if queda < QUEDA_MIN or real[2025] >= real[2024] * 0.95:
            continue
        motor = None
        for k in IMPOSTOS:
            serie = [anos[a].get(k, 0) for a in anos]
            if min(serie) <= 0:
                continue
            b = (serie[0] * fator(2022) + serie[1] * fator(2023)) / 2
            d = b - serie[3]
            if d >= 0.5 * (base - real[2025]) and (not motor or d > motor[1]):
                motor = (k, d, b, serie[3])
        if not motor:
            continue
        e = emendas.get(c, {})
        e_base = (e.get(2022, 0) * fator(2022) + e.get(2023, 0) * fator(2023)) / 2
        out.append({"cod": c, "pop": v25["pop"], "trib_base": base, "trib_2025": real[2025], "queda": queda,
                    "motor": motor[0], "motor_base": motor[2], "motor_2025": motor[3],
                    "emendas_base": e_base, "emendas_2025": e.get(2025, 0),
                    "repasses_base": (anos[2022]["repasses"] * fator(2022) + anos[2023]["repasses"] * fator(2023)) / 2,
                    "repasses_2025": anos[2025]["repasses"]})
    return out


def _n(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[-']", " ", t.upper()).split())


def emendas_por_cidade():
    from . import emendas_portal
    from .tse import ALIAS
    por_nome = json.loads((RAIZ / "dados" / "populacao.json").read_text(encoding="utf-8"))["por_nome"]
    ibge = {(_n(k.split("|")[0]), k.split("|")[1]): c for k, c in por_nome.items()}
    out, sem = defaultdict(lambda: defaultdict(float)), set()
    for r in emendas_portal.baixar():
        am = str(r.get("ano_mes") or r.get("ano") or "")
        if not am[:4].isdigit() or not r.get("pago") or emendas_portal.esfera(r.get("natureza")) != "municipal":
            continue
        nm, uf = _n(r.get("municipio")), r.get("uf")
        cod = ibge.get((ALIAS.get((nm, uf), nm), uf))
        if not cod:
            sem.add(f"{nm}-{uf}")
            continue
        out[cod][int(am[:4])] += r["pago"]
    return out, sem, {c: k.split("|") for k, c in por_nome.items()}


def _mi(v):
    return f"R$ {v / 1e6:,.1f} mi".replace(",", "X").replace(".", ",").replace("X", ".")


def post(c, nome, uf):
    m = IMPOSTOS[c["motor"]]
    return (f"{nome.upper()} ({uf}): A ARRECADAÇÃO PRÓPRIA CAIU {round(100 * c['queda'])}% ACIMA DA INFLAÇÃO\n\n"
            f"Impostos da prefeitura: {_mi(c['trib_base'])} (média 2022-23) → {_mi(c['trib_2025'])} em 2025.\n"
            f"Quem puxou: {m}, de {_mi(c['motor_base'])} para {_mi(c['motor_2025'])}.\n"
            f"Emendas pagas à prefeitura: {_mi(c['emendas_base'])} → {_mi(c['emendas_2025'])}.\n\n"
            f"Valores corrigidos pelo IPCA. Fontes: Tesouro (Siconfi) e Portal da Transparência.")


def rodar():
    sic = {a: json.loads((RAIZ / "dados" / "siconfi" / f"{a}.json").read_text(encoding="utf-8"))["dados"]
           for a in (2022, 2023, 2024, 2025)}
    ruins = implausiveis()
    emendas, sem, nomes = emendas_por_cidade()
    cs = candidatos(sic, ruins, emendas)
    cs.sort(key=lambda c: c["emendas_2025"] - c["emendas_base"], reverse=True)
    sobe = [c for c in cs if c["emendas_2025"] > c["emendas_base"] * 1.2 and c["emendas_2025"] >= 1e6]
    linhas = ["# Formato 2: arrecadação própria caindo × emendas", "",
              f"- implausíveis no Siconfi (recalculado): {len(ruins)}; municípios de emenda sem IBGE: {len(sem)}",
              f"- quedas reais >= {int(QUEDA_MIN * 100)}% com imposto identificável: {len(cs)}; "
              f"dessas, com emendas subindo >= 20% e >= R$ 1 mi em 2025: {len(sobe)}", ""]
    for c in sobe[:15]:
        nome, uf = nomes.get(c["cod"], ("?", "?"))
        linhas.append(f"- {nome}-{uf} ({c['cod']}, pop {c['pop']:,}): trib {_mi(c['trib_base'])}→{_mi(c['trib_2025'])} "
                      f"(-{c['queda']:.0%}); {IMPOSTOS[c['motor']]} {_mi(c['motor_base'])}→{_mi(c['motor_2025'])}; "
                      f"emendas {_mi(c['emendas_base'])}→{_mi(c['emendas_2025'])}; repasses "
                      f"{_mi(c['repasses_base'])}→{_mi(c['repasses_2025'])}")
    if sobe:
        nome, uf = nomes.get(sobe[0]["cod"], ("?", "?"))
        linhas += ["", "## Exemplo de post (não publicado)", "", "```", post(sobe[0], nome, uf), "```"]
    (DIAG / "formato2.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(f"Formato 2: {len(cs)} quedas; {len(sobe)} com emendas subindo", flush=True)

"""Análises sob demanda do arquivo de emendas (não publica). Saída: dados/diag/analise.md

1. Função × tipo de emenda por ano (pago + restos pagos): mostra se uma queda é real ou mudança de classificação
   (ex.: dinheiro que saiu de "Segurança pública" e foi para Pix, que aparece como "Encargos especiais").
2. Segurança pública por ano: ações, subfunções e onde foi aplicada (cidade, estado, nacional).
3. Por que empresas/estatais recebem emenda: liga o favorecido à ação orçamentária da emenda.
"""
import csv
import io
import re
from collections import defaultdict

from . import emendas_portal as ep

ANOS = [str(a) for a in range(2019, 2027)]


def _mi(v):
    return f"{v / 1e6:,.0f}".replace(",", ".")


def _linhas_principal():
    leitor = csv.DictReader(io.StringIO(ep._texto(ep._zip(), "EmendasParlamentares.csv")), delimiter=";")
    for ln in leitor:
        ano = "".join(ch for ch in (ln.get("Ano da Emenda") or "") if ch.isdigit())[:4]
        if ano in ANOS:
            ln["_ano"] = ano
            ln["_pago"] = ep._num(ln.get("Valor Pago")) + ep._num(ln.get("Valor Restos A Pagar Pagos"))
            yield ln


def _escopo(loc):
    loc = ep._n(loc)
    if "NACIONAL" in loc or "EXTERIOR" in loc:
        return "nacional"
    if "(UF)" in loc or re.search(r"\bESTADO\b", loc):
        return "estado"
    if re.search(r" - [A-Z]{2}$", loc):
        return "município"
    return "região/outro"


def analisar():
    out = ["# Análises do arquivo de emendas (Portal da Transparência)", "",
           "Valores em R$ milhões, por ano da emenda, pago + restos a pagar pagos.", ""]
    fun_tipo = defaultdict(lambda: defaultdict(float))
    seg_acao = defaultdict(lambda: defaultdict(float))
    seg_sub = defaultdict(lambda: defaultdict(float))
    seg_esc = defaultdict(lambda: defaultdict(float))
    acao_por_emenda = defaultdict(lambda: defaultdict(float))
    for ln in _linhas_principal():
        f, t, a, v = ln.get("Nome Função") or "?", ln.get("Tipo de Emenda") or "?", ln["_ano"], ln["_pago"]
        fun_tipo[(f, t)][a] += v
        if ep._n(f) == "SEGURANCA PUBLICA":
            seg_acao[ln.get("Nome Ação") or "?"][a] += v
            seg_sub[ln.get("Nome Subfunção") or "?"][a] += v
            seg_esc[_escopo(ln.get("Localidade de aplicação do recurso"))][a] += v
        cod = (ln.get("Código da Emenda") or "").strip()
        if cod and cod != "Sem informação":
            acao_por_emenda[cod][f"{ln.get('Nome Função')} › {ln.get('Nome Ação')}"] += v or 1

    def tabela(titulo, d, n=25, filtro=None):
        linhas = [f"## {titulo}", "", "| | " + " | ".join(ANOS) + " |", "|---|" + "---|" * len(ANOS)]
        itens = [(k, v) for k, v in d.items() if not filtro or filtro(k)]
        for k, v in sorted(itens, key=lambda kv: -sum(kv[1].values()))[:n]:
            nome = " / ".join(k) if isinstance(k, tuple) else k
            linhas.append(f"| {nome[:90]} | " + " | ".join(_mi(v.get(a, 0)) for a in ANOS) + " |")
        return linhas + [""]

    por_funcao = defaultdict(lambda: defaultdict(float))
    por_tipo = defaultdict(lambda: defaultdict(float))
    for (f, t), d in fun_tipo.items():
        for a, v in d.items():
            por_funcao[f][a] += v
            por_tipo[t][a] += v
    out += tabela("Total por tipo de emenda", por_tipo)
    out += tabela("Total por função", por_funcao)
    out += tabela("Função × tipo (funções com queda/alta relevantes)", fun_tipo, 40,
                  lambda k: ep._n(k[0]) in ("SEGURANCA PUBLICA", "ENCARGOS ESPECIAIS", "GESTAO AMBIENTAL", "DEFESA NACIONAL",
                                            "SAUDE", "URBANISMO", "MULTIPLO", "TRANSPORTE", "EDUCACAO"))
    out += tabela("Segurança pública: onde foi aplicada", seg_esc)
    out += tabela("Segurança pública: subfunção", seg_sub, 15)
    out += tabela("Segurança pública: ação", seg_acao, 20)

    # 2b. empenhado (sem relator) 2024 × 2025 por função → ações que explicam a variação, por tipo de emenda
    emp = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))  # função -> (ação, tipo) -> ano -> empenhado
    for ln in _linhas_principal():
        if ep._n(ln.get("Tipo de Emenda")) == "EMENDA DE RELATOR" or ln["_ano"] not in ("2024", "2025"):
            continue
        emp[ln.get("Nome Função") or "?"][(ln.get("Nome Ação") or "?", ln.get("Tipo de Emenda") or "?")][ln["_ano"]] += \
            ep._num(ln.get("Valor Empenhado"))
    out += ["## Empenhado sem relator, 2024 × 2025: o que explica cada variação", ""]
    for fn, acs in sorted(emp.items(), key=lambda kv: -sum(sum(d.values()) for d in kv[1].values())):
        t24 = sum(d.get("2024", 0) for d in acs.values())
        t25 = sum(d.get("2025", 0) for d in acs.values())
        if max(t24, t25) < 100e6:
            continue
        out.append(f"### {fn}: 2024 R$ {_mi(t24)} mi → 2025 R$ {_mi(t25)} mi")
        for (ac, tp), d in sorted(acs.items(), key=lambda kv: -abs(kv[1].get("2025", 0) - kv[1].get("2024", 0)))[:5]:
            out.append(f"- {ac[:80]} [{tp}]: {_mi(d.get('2024', 0))} → {_mi(d.get('2025', 0))}")
        out.append("")

    # 3. favorecidos que não são prefeitura: para quê (ação da emenda)
    fav = defaultdict(float)
    fav_acao = defaultdict(lambda: defaultdict(float))
    fav_autor = defaultdict(lambda: defaultdict(float))
    for r in ep.baixar():
        if not r["ano"] == "2026" or not r["pago"]:
            continue
        esf = ep.esfera(r.get("natureza"))
        if esf not in ("privado", "estatal"):
            continue
        k = f"{r['favorecido']} [{r['natureza']}] – {r['municipio']}-{r['uf']}"
        fav[k] += r["pago"]
        fav_autor[k][r["autor"]] += r["pago"]
        acoes = acao_por_emenda.get(r["codigo"]) or {"(emenda sem ação no arquivo principal)": 1}
        tot = sum(acoes.values())
        for ac, peso in acoes.items():
            fav_acao[k][ac] += r["pago"] * peso / tot
    out += ["## Empresas, entidades e estatais que mais receberam em 2026: para quê", "",
            "Ação orçamentária da emenda (arquivo principal), rateada pelo valor da emenda.", ""]
    for k, v in sorted(fav.items(), key=lambda kv: -kv[1])[:25]:
        out.append(f"### {k}: R$ {_mi(v)} mi")
        for ac, x in sorted(fav_acao[k].items(), key=lambda kv: -kv[1])[:4]:
            out.append(f"- {ac}: R$ {_mi(x)} mi")
        out.append("- autores: " + "; ".join(f"{a} R$ {_mi(x)} mi" for a, x in
                                              sorted(fav_autor[k].items(), key=lambda kv: -kv[1])[:4]))
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    print(analisar())

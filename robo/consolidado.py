"""Post forte com dado consolidado (Brasil), 07/12/2026, decisão do João: "mostrar como gastamos mal".

Números calculados aqui a partir da base oficial já no repositório (nada de notícia):
- receita: dados/siconfi/2025.json (Tesouro, Siconfi DCA) — receita tributária própria ÷ receita total;
  só prefeituras com dado e sem alerta de implausível.
- despesa: dados/siconfi_despesa/2025.json (Tesouro, Siconfi DCA I-E, coluna "Despesas Liquidadas") — soma
  por função de todas as prefeituras com dado. Habitação e não Saneamento: saneamento é muitas vezes da
  companhia estadual/autarquia (2.288 prefeituras declaram zero) e o post seria contestável.
Verbo "liquidou"; o ano do dado vai no texto; fonte no 1º comentário e no card.
"""
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ANO = 2025
LINK = "https://siconfi.tesouro.gov.br/siconfi/pages/public/consulta_finbra/finbra_list.jsf"
LIMITE_PROPRIO = 0.10


def _ler(rel):
    return json.loads((RAIZ / rel).read_text(encoding="utf-8"))


def _mil(n):
    return f"{n:,}".replace(",", ".")


def _bi(v):
    return f"{v / 1e9:.1f}".replace(".", ",")


def receita_propria():
    dados = _ler(f"dados/siconfi/{ANO}.json")["dados"]
    validos = [v for v in dados.values() if v and v.get("total") and not v.get("alertas")]
    abaixo = [v for v in validos if v["trib"] / v["total"] < LIMITE_PROPRIO]
    return {"validos": len(validos), "abaixo": len(abaixo), "pct": len(abaixo) / len(validos),
            "repasse90": sum(1 for v in validos if v["repasses"] / v["total"] >= 0.9)}


def despesa_funcoes():
    dados = _ler(f"dados/siconfi_despesa/{ANO}.json")["dados"]
    ok = [v for v in dados.values() if v and v.get("funcoes")]
    soma = {}
    for v in ok:
        for k, x in v["funcoes"].items():
            soma[k] = soma.get(k, 0) + x
    return {"prefeituras": len(ok), "soma": soma}


def _fato(id_, manchete, corpo, numeros, destaque, card_titulo, comentario):
    texto = manchete + "\n\n" + corpo + "\n\n#GastoPublico"
    return {"id": id_, "texto": texto, "numeros": sorted(set(numeros)), "nomes": [], "contratos": [],
            "links": [LINK], "cidades": [], "destaque": destaque, "manchete": card_titulo,
            "comentario": comentario, "forca": 1e9,
            "fonte_card": f"Fonte: Tesouro Nacional (Siconfi, DCA {ANO})"}


def fato_receita():
    r = receita_propria()
    # "2 de cada 3" só se a proporção arredonda para 2/3 (entre 63% e 70%); senão o post não sai
    if not 0.63 <= r["pct"] <= 0.70:
        return None
    pct = f"{r['pct'] * 100:.1f}".replace(".", ",")
    manchete = (f"EM 2 DE CADA 3 PREFEITURAS, IMPOSTOS E TAXAS ARRECADADOS PELA CIDADE "
                f"FICARAM ABAIXO DE 10% DA RECEITA EM {ANO}.")
    corpo = "Repara: o grosso vem de repasse da União e do estado, ou seja, do imposto de todo mundo. Ajuste fiscal que não passa por aí é meio ajuste."
    comentario = (f"{_mil(r['abaixo'])} de {_mil(r['validos'])} prefeituras ({pct}%): receita tributária própria "
                  f"abaixo de 10% da receita total em {ANO}.\n\nFonte: Tesouro Nacional, Siconfi (DCA {ANO}):\n{LINK}")
    return _fato(f"consolidado:receita:{ANO}", manchete, corpo, ["2", "3", "10", str(ANO)], "2 EM CADA 3",
                 f"prefeituras: impostos e taxas arrecadados pela cidade abaixo de 10% da receita ({ANO})", comentario)


def fato_camara():
    d = despesa_funcoes()
    pop = _ler("dados/populacao.json")["por_cod"]
    dados = _ler(f"dados/siconfi_despesa/{ANO}.json")["dados"]
    cods = [c for c, v in dados.items() if v and v.get("funcoes")]
    habitantes = sum(pop.get(c, 0) for c in cods)
    leg = d["soma"].get("Legislativa", 0)
    if not habitantes or any(not pop.get(c) for c in cods):
        return None
    por_morador = round(leg / habitantes)
    familia = 4 * por_morador
    quase = (familia // 100 + 1) * 100  # "quase R$ 600" só se faltar pouco para a centena
    if quase - familia > 30:
        return None
    manchete = f"AS CÂMARAS DE VEREADORES DO BRASIL CUSTARAM R$ {_bi(leg)} BI EM {ANO}. R$ {por_morador} POR MORADOR."
    corpo = f"Numa família de 4, quase R$ {quase} por ano só para manter a câmara. Ajuste fiscal também começa na câmara da sua cidade."
    comentario = (f"Despesa liquidada {ANO}, função Legislativa, soma de {_mil(len(cods))} prefeituras: R$ {_bi(leg)} bi; "
                  f"{_mil(habitantes)} moradores (estimativa IBGE).\n\nFonte: Tesouro Nacional, Siconfi (DCA {ANO}, anexo I-E):\n{LINK}")
    return _fato(f"consolidado:camara:{ANO}", manchete, corpo,
                 [_bi(leg), str(ANO), str(por_morador), "4", str(quase)], f"R$ {_bi(leg)} BI",
                 f"custo das câmaras de vereadores em {ANO}: R$ {por_morador} por morador", comentario)


def candidatos():
    return [f for f in (fato_receita(), fato_camara()) if f]


if __name__ == "__main__":
    print(json.dumps(receita_propria(), indent=1))
    for f in candidatos():
        print("\n---", f["id"], "\n" + f["texto"], "\n[comentário]\n" + f["comentario"])


# ---------------------------------------------------------------- 08–09/12: mais consolidados (mesmas bases)
def _por_porte(funcao):
    """R$ por morador da função, nas cidades < 5 mil e >= 500 mil habitantes (despesa liquidada)."""
    dados = _ler(f"dados/siconfi_despesa/{ANO}.json")["dados"]
    pop = _ler("dados/populacao.json")["por_cod"]
    ok = {c: v for c, v in dados.items() if v and v.get("funcoes") and pop.get(c)}
    def faixa(a, b):
        cs = [c for c in ok if a <= pop[c] < b]
        return round(sum(ok[c]["funcoes"].get(funcao, 0) for c in cs) / sum(pop[c] for c in cs)), len(cs)
    return faixa(0, 5000), faixa(500000, 10 ** 9)


def _emendas_tipo():
    """Tabela 'Total por tipo de emenda' (pago + restos pagos, R$ mi) de dados/diag/analise.md."""
    linhas = (RAIZ / "dados" / "diag" / "analise.md").read_text(encoding="utf-8").splitlines()
    i = linhas.index("## Total por tipo de emenda")
    anos = [a.strip() for a in linhas[i + 2].split("|")[2:-1]]
    out = {}
    for ln in linhas[i + 4:]:
        if not ln.startswith("|"):
            break
        cel = [c.strip() for c in ln.split("|")[1:-1]]
        out[cel[0]] = {a: float(v.replace(".", "")) for a, v in zip(anos, cel[1:])}
    return out


def _mi_bi(v_mi):
    return f"R$ {v_mi / 1000:.1f} bi".replace(".", ",") if v_mi >= 1000 else f"R$ {v_mi:.0f} mi"


LINK_EMENDAS = "https://portaldatransparencia.gov.br/emendas"


def fato_comissao():
    t = _emendas_tipo()
    com, rel = t["Emenda de Comissão"], t["Emenda de Relator"]
    if rel["2023"] != 0:
        return None
    manchete = f"EMENDAS DE COMISSÃO: {_mi_bi(com['2019']).upper()} PAGOS EM 2019. {_mi_bi(com['2025']).upper()} EM 2025."
    corpo = (f"Repara na data: o STF derrubou a emenda de relator em dezembro de 2022. No ano seguinte, a de comissão "
             f"foi de {_mi_bi(com['2022'])} para {_mi_bi(com['2023'])}. O nome mudou.")
    nums = [x.rstrip(".,") for x in re.findall(r"\d[\d.]*(?:,\d+)?", manchete + corpo)]
    comentario = (f"Emendas de comissão, pago + restos a pagar pagos, por ano da emenda (R$ mi): 2019: {com['2019']:.0f}; "
                  f"2022: {com['2022']:.0f}; 2023: {com['2023']:.0f}; 2025: {com['2025']:.0f}. Emenda de relator em 2023: 0."
                  f"\n\nFonte: Portal da Transparência (emendas parlamentares):\n{LINK_EMENDAS}")
    f = _fato("consolidado:comissao:2019-2025", manchete, corpo, nums, _mi_bi(com["2025"]).upper(),
              f"emendas de comissão pagas em 2025. Em 2019: {_mi_bi(com['2019'])}", comentario)
    f["fonte_card"] = "Fonte: Portal da Transparência (emendas, pago + restos pagos)"
    return f


def fato_pix():
    p = _emendas_tipo()["Emenda Individual - Transferências Especiais"]
    vezes = int(p["2025"] // p["2020"])
    manchete = f"EMENDA PIX: {_mi_bi(p['2020']).upper()} PAGOS EM 2020. {_mi_bi(p['2025']).upper()} EM 2025."
    corpo = (f"Repara: é o dinheiro que cai direto no caixa de prefeituras e estados, sem convênio (CF, art. 166-A). "
             f"Mais de {vezes} vezes em cinco anos. Quando o caminho é fácil, o dinheiro corre.")
    nums = [x.rstrip(".,") for x in re.findall(r"\d[\d.]*(?:,\d+)?", manchete + corpo)]
    comentario = (f"Transferências especiais (emenda Pix), pago + restos a pagar pagos, por ano da emenda (R$ mi): "
                  f"2020: {p['2020']:.0f}; 2025: {p['2025']:.0f}.\n\nFonte: Portal da Transparência (emendas parlamentares):\n{LINK_EMENDAS}")
    f = _fato("consolidado:pix:2020-2025", manchete, corpo, nums, _mi_bi(p["2025"]).upper(),
              f"emendas Pix pagas em 2025. Em 2020: {_mi_bi(p['2020'])}", comentario)
    f["fonte_card"] = "Fonte: Portal da Transparência (emendas, pago + restos pagos)"
    return f


def fato_porte(funcao, rotulo, card_rotulo, fecho):
    (peq, n_peq), (gr, n_gr) = _por_porte(funcao)
    manchete = (f"NAS CIDADES COM MENOS DE 5 MIL HABITANTES, {rotulo} CUSTA R$ {_mil(peq)} POR MORADOR. "
                f"ACIMA DE 500 MIL, R$ {_mil(gr)}.")
    corpo = fecho
    nums = [x.rstrip(".,") for x in re.findall(r"\d[\d.]*(?:,\d+)?", manchete + corpo)]
    comentario = (f"Despesa liquidada {ANO}, função {funcao}, por morador (pop. IBGE): {_mil(n_peq)} cidades abaixo "
                  f"de 5 mil hab., R$ {_mil(peq)}; {n_gr} com 500 mil ou mais, R$ {_mil(gr)}.\n\n"
                  f"Fonte: Tesouro Nacional, Siconfi (DCA {ANO}):\n{LINK}")
    return _fato(f"consolidado:porte:{funcao}:{ANO}", manchete, corpo, nums, f"R$ {_mil(peq)}",
                 f"{card_rotulo} por morador nas cidades com menos de 5 mil habitantes ({ANO}). Acima de 500 mil: R$ {_mil(gr)}",
                 comentario)


def extras():
    return [f for f in (
        fato_comissao(),
        fato_porte("Legislativa", "A CÂMARA DE VEREADORES", "custo da câmara de vereadores",
                   "Repara: a Constituição manda ter no mínimo 9 vereadores em qualquer cidade (art. 29, IV). "
                   "Cidade pequena divide a mesma conta por menos gente."),
        fato_pix(),
        fato_porte("Administração", "A ADMINISTRAÇÃO DA PREFEITURA", "custo da administração da prefeitura",
                   "Repara: é 4 vezes mais só para manter a máquina funcionando, antes de qualquer serviço chegar ao morador."),
    ) if f]

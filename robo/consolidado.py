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
    manchete = (f"EM {ANO}, EM 2 DE CADA 3 PREFEITURAS DO BRASIL, OS IMPOSTOS E TAXAS ARRECADADOS PELA CIDADE "
                f"FICARAM ABAIXO DE 10% DA RECEITA.")
    corpo = "O grosso vem de repasse da União e do estado. Antes de falar em ajuste, vale lembrar quem sustenta a conta."
    comentario = (f"{_mil(r['abaixo'])} de {_mil(r['validos'])} prefeituras ({pct}%): receita tributária própria "
                  f"abaixo de 10% da receita total em {ANO}.\n\nFonte: Tesouro Nacional, Siconfi (DCA {ANO}):\n{LINK}")
    return _fato(f"consolidado:receita:{ANO}", manchete, corpo, ["2", "3", "10", str(ANO)], "2 EM CADA 3",
                 f"prefeituras: impostos e taxas arrecadados pela cidade abaixo de 10% da receita ({ANO})", comentario)


def fato_camara():
    d = despesa_funcoes()
    leg, hab = d["soma"].get("Legislativa", 0), d["soma"].get("Habitação", 0)
    if not hab or leg / hab < 5:
        return None
    manchete = (f"AS PREFEITURAS LIQUIDARAM R$ {_bi(leg)} BI COM CÂMARAS DE VEREADORES EM {ANO}. "
                f"COM HABITAÇÃO, R$ {_bi(hab)} BI.")
    corpo = "Para cada R$ 1 em moradia, mais de R$ 5 na câmara. E o assunto do dia é ajuste fiscal."
    comentario = (f"Despesa liquidada {ANO}, soma de {_mil(d['prefeituras'])} prefeituras: função Legislativa "
                  f"R$ {_bi(leg)} bi; função Habitação R$ {_bi(hab)} bi.\n\nFonte: Tesouro Nacional, "
                  f"Siconfi (DCA {ANO}, anexo I-E):\n{LINK}")
    return _fato(f"consolidado:camara-habitacao:{ANO}", manchete, corpo,
                 [_bi(leg), _bi(hab), str(ANO), "1", "5"], f"R$ {_bi(leg)} BI",
                 f"liquidados pelas prefeituras com câmaras de vereadores em {ANO}. Com habitação: R$ {_bi(hab)} bi", comentario)


def candidatos():
    return [f for f in (fato_receita(), fato_camara()) if f]


if __name__ == "__main__":
    print(json.dumps(receita_propria(), indent=1))
    for f in candidatos():
        print("\n---", f["id"], "\n" + f["texto"], "\n[comentário]\n" + f["comentario"])

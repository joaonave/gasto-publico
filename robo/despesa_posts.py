"""Formato despesa por área por morador — só a orientação do Grok (documento de cruzamentos, item 2):
"[CIDADE] ([UF]) LIQUIDOU R$ [X] POR MORADOR EM COMUNICAÇÃO EM 2025. EM SANEAMENTO, R$ [Y]".

Regras:
- "liquidou", nunca "gastou em festa"; nome oficial: subfunção "Comunicação Social" e função "Saneamento";
- cidade que declara zero em Saneamento fica fora (o serviço pode ser do estado/autarquia/concessionária);
- não comparar com show de 2026; ano do dado no post; Tesouro (Siconfi, DCA I-E) e IBGE;
- só cidade com 20 mil habitantes ou mais (regra geral do documento);
- caso isolado ou polêmico fica fora: só a regra, sem exceção manual.
Publicação: verificador → auditoria independente → Buffer. Desligada até aprovação.
"""
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ANO = 2025
POP_MIN = 20000
LINK = "https://siconfi.tesouro.gov.br/siconfi/pages/public/consulta_finbra/finbra_list.jsf"


def _rs(v):
    return f"R$ {v:,.0f}".replace(",", ".")


def _mi(v):
    return f"R$ {v / 1e6:,.1f} mi".replace(",", "X").replace(".", ",").replace("X", ".")


def candidatos():
    d = json.loads((RAIZ / "dados" / "siconfi_despesa" / f"{ANO}.json").read_text(encoding="utf-8"))["dados"]
    pop = json.loads((RAIZ / "dados" / "populacao.json").read_text(encoding="utf-8"))
    nomes = {}
    for k, c in pop["por_nome"].items():
        nomes[c] = k.split("|")
    try:
        from . import siconfi
        acento = {str(e["cod_ibge"]): e["ente"] for e in siconfi._get("entes")}
    except Exception:  # noqa: BLE001
        acento = {}
    out = []
    for c, v in d.items():
        p = pop["por_cod"].get(c) or 0
        if not v or "erro" in v or p < POP_MIN:
            continue
        com = sum(x for k, x in (v.get("subfuncoes") or {}).items() if k.startswith("04.131"))
        san = (v.get("funcoes") or {}).get("Saneamento", 0)
        if com <= 0 or san <= 0 or com / p <= san / p:
            continue
        nome, uf = acento.get(c) or nomes.get(c, ["?"])[0], nomes.get(c, ["", "?"])[1]
        out.append({"cod": c, "nome": nome, "uf": uf, "pop": p, "com": com, "san": san,
                    "com_hab": round(com / p), "san_hab": round(san / p)})
    out.sort(key=lambda x: -x["com_hab"])
    for x in out:
        x["texto"] = texto(x)
        x["fato"] = {"id": f"despesa:{x['cod']}:{ANO}", "tipo": "despesa_area", "situacao": "liquidado",
                     "valor": x["com"], "partido": "",
                     "numeros": {"com_hab": x["com_hab"], "san_hab": x["san_hab"], "com": x["com"], "san": x["san"],
                                 "pop": x["pop"]}, "link": LINK}
    return out


def texto(x):
    return (f"{x['nome'].upper()} ({x['uf']}) LIQUIDOU {_rs(x['com_hab'])} POR MORADOR EM COMUNICAÇÃO SOCIAL EM "
            f"{ANO}. EM SANEAMENTO, {_rs(x['san_hab'])}\n\n"
            f"Comunicação Social: {_mi(x['com'])}. Saneamento: {_mi(x['san'])}.\n"
            f"Despesa liquidada. Tesouro (Siconfi) e IBGE.\n#GastoPublico")


def post_de(x):
    return {"texto": x["texto"], "corpo_sem_link": x["texto"], "link": LINK, "variante_link": "resposta", "card": None,
            "fatos": [x["fato"]["id"]], "despesa_cod": x["cod"], "despesa_ano": ANO, "despesa_pop": x["pop"]}


def rodar(auditar=False, n=10):
    from . import verificar
    cs = candidatos()
    base = {x["fato"]["id"]: x["fato"] for x in cs}
    linhas = ["# Simulação: despesa por área por morador (não publicado)", "",
              f"Cidades que passam na regra (>= {POP_MIN} hab., Saneamento > 0, Comunicação Social > Saneamento "
              f"por morador): {len(cs)}. Mostrando as {n} primeiras.", ""]
    for x in cs[:n]:
        p = post_de(x)
        ver = verificar.verificar({"texto": p["texto"], "fatos": p["fatos"]}, base, {}, "post", set())
        aud = "não rodada"
        if auditar:
            from . import auditoria
            aud = [m for g, m in auditoria.conferir_despesa(p) if g == "segurar"] or "ok"
        linhas += [f"## {x['nome']} ({x['uf']}) {x['cod']} | verificador: {ver or 'ok'} | auditoria: {aud} | "
                   f"{len(x['texto'])} caracteres", "```", x["texto"], "```", ""]
    (RAIZ / "dados" / "diag" / "despesa_posts.md").write_text("\n".join(linhas), encoding="utf-8")
    print(f"despesa: {len(cs)} cidades na regra")

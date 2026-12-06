"""Formato "empresa inidônea recebeu emenda" (aprovado pelo João em 06/12, só inidoneidade, com ressalva).

Regras:
- só Declaração de Inidoneidade (vale para toda a administração); impedimento/suspensão ficam fora do post;
- CNPJ: o pago tem de ser o mesmo CNPJ da sanção, ou a sanção estar na matriz (/0001). Sanção numa filial e
  pagamento a outro CNPJ da empresa → fica fora (conferir o texto da sanção à mão);
- sanção vigente no mês do pagamento; pagamento >= R$ 50 mil (soma do mês, por emenda);
- texto: "recebeu pagamento", nunca "contratou", "ilegal", "irregular", "fraude", "desvio"; sempre a ressalva.
"""
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MIN_PAGO = 50_000
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()
MESES_CAPS = ["JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO", "JULHO", "AGOSTO", "SETEMBRO", "OUTUBRO",
              "NOVEMBRO", "DEZEMBRO"]
PROIBIDO = re.compile(r"\b(contratou|ilegal\w*|irregular\w*|fraud\w*|desvi\w*|corrup\w*|propina)\b", re.I)
SIGLAS = {"CONTROLADORIA-GERAL DA UNIAO": "CGU", "CONTROLADORIA-GERAL DA UNIÃO": "CGU",
          "TRIBUNAL DE CONTAS DA UNIAO": "TCU", "TRIBUNAL DE CONTAS DA UNIÃO": "TCU"}
ANO_MIN = "202601"  # só pagamento do ano corrente: notícia, não arquivo


def _autor(a):
    a = (a or "").strip()
    if re.match(r"^COM\.", a, re.I):  # nome oficial da comissão varia ("do Esporte"): não inventar
        return "comissão (" + re.sub(r"^COM\.\s*", "", a, flags=re.I).title() + ")"
    a = re.sub(r"^BANCADA\s+DE\s+", "bancada de ", a, flags=re.I)
    t = a.title()
    for w in (" De ", " Da ", " Do ", " Das ", " Dos ", " E "):
        t = t.replace(w, w.lower())
    return t.replace("Comissão De ", "Comissão de ").replace("Bancada De ", "bancada de ")


def cnpj_ok(pago, sancionado):
    return pago == sancionado or (pago[:8] == sancionado[:8] and sancionado[8:12] == "0001")


def _valor(v):
    if v >= 1e6:
        return f"R$ {v / 1e6:,.1f} MI".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {round(v / 1e3):,} MIL".replace(",", ".")


def _empresa(nome):
    n = re.sub(r"\s*-\s*", " ", nome or "").strip()
    n = re.sub(r"\b(LTDA|EIRELI|S/?A|ME|EPP)\.?$", "", n, flags=re.I).strip()
    return n.upper()  # nome como está no cadastro (title() estragaria siglas: "JDS" → "Jds")


def texto(a):
    s = a["sancao"]
    orgao = SIGLAS.get((s["orgao"] or "").upper(), s["orgao"])
    am = a["ano_mes"]
    mes, ano = int(am[4:6]), am[:4]
    t = (f"EMPRESA INIDÔNEA RECEBEU {_valor(a['pago'])} DE EMENDA EM {MESES_CAPS[mes - 1]}\n\n"
         f"{_empresa(a['favorecido'])}: inidônea desde {s['inicio']} ({orgao}).\n"
         f"Pago em {MESES[mes - 1]}/{ano}; emenda de {_autor(a['autor'])}.\n\n"
         f"Sanção não anula contrato anterior. Quem paga é o órgão executor da emenda.\n"
         f"CEIS e Portal da Transparência.")
    return t


def checar(t):
    e = []
    if len(t) > 280:
        e.append(f"{len(t)} caracteres")
    if PROIBIDO.search(t):
        e.append("palavra proibida")
    if "não anula contrato anterior" not in t:
        e.append("sem ressalva")
    return e


def candidatos():
    arq = RAIZ / "dados" / "sancoes" / "achados_emendas.json"
    achados = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else []
    melhor = {}
    for a in achados:
        s = a["sancao"]
        if "inidoneidade" not in (s.get("categoria") or "").lower() or a["pago"] < MIN_PAGO or a["ano_mes"][:6] < ANO_MIN:
            continue
        if not cnpj_ok(a["cnpj"], s["cnpj"]):
            continue
        k = a["cnpj"][:8]
        if k not in melhor or a["pago"] > melhor[k]["pago"]:
            melhor[k] = a
    out = []
    for a in sorted(melhor.values(), key=lambda x: -x["pago"]):
        t = texto(a)
        out.append({**a, "texto": t, "erros": checar(t)})
    return out


def post_de(c):
    return {"texto": c["texto"], "corpo_sem_link": c["texto"], "link": "https://portaldatransparencia.gov.br/sancoes/ceis",
            "variante_link": None, "card": None, "sancao_cnpj_pago": c["cnpj"], "sancao_autor": c["autor"],
            "sancao_ano_mes": c["ano_mes"], "sancao_cnpj_sancionado": c["sancao"]["cnpj"]}


def rodar(auditar=False):
    cs = candidatos()
    if auditar:
        from . import auditoria
        for c in cs[:5]:
            c["auditoria"] = [m for g, m in auditoria.conferir_sancao(post_de(c)) if g == "segurar"]
    linhas = ["# Simulação: empresa inidônea recebeu emenda (não publicado)", "",
              f"Candidatos (inidoneidade, CNPJ ok, >= R$ {MIN_PAGO:,}): {len(cs)}", ""]
    for c in cs:
        linhas += [f"## {c['favorecido']} {c['cnpj']} — QA texto: {c['erros'] or 'ok'}; auditoria: "
                   f"{c.get('auditoria', 'não rodada') or 'ok'}", "```", c["texto"], "```", ""]
    (RAIZ / "dados" / "diag" / "sancoes_posts.md").write_text("\n".join(linhas), encoding="utf-8")
    print(f"sanções: {len(cs)} candidatos")

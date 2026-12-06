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


def _orgao(s, curto=False):
    """Regra única: sigla conhecida; senão o nome do cadastro; se não couber, esfera + UF (nunca nome inventado)."""
    sig = SIGLAS.get((s.get("orgao") or "").upper())
    if sig:
        return sig
    if not curto:
        return s.get("orgao") or ""
    esf = {"FEDERAL": "federal", "ESTADUAL": "estadual", "MUNICIPAL": "municipal"}.get((s.get("esfera") or "").upper(), "")
    return f"órgão {esf}, {s.get('uf_orgao')}".replace(" ,", ",") if esf else "CEIS"


def texto(a, curto=False):
    s = a["sancao"]
    orgao = _orgao(s, curto)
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
        if len(t) > 280:
            t = texto(a, curto=True)
        out.append({**a, "texto": t, "erros": checar(t), "partido": partido(a["autor"])})
    return out


def partido(autor):
    """Partido do autor pela base de parlamentares; comissão/bancada/relator = sem partido (neutro no rodízio)."""
    base = json.loads((RAIZ / "dados" / "parlamentares.json").read_text(encoding="utf-8"))
    p = base.get((autor or "").upper().strip())
    return p["partido"] if p else "—"


PUBLICADOS = RAIZ / "dados" / "sancoes_publicados.json"
MAX_PARTIDO = 0.4  # mesma regra do canal: nenhum partido passa de 40% da série


def escolher(cs, feitos):
    """Rodízio: entre os aprovados ainda não publicados, o do partido menos citado na série; empate → maior valor.
    Não escolhe se publicar faria um partido passar de 40% (com pelo menos 3 na série)."""
    from collections import Counter
    usados = Counter(f["partido"] for f in feitos.values() if f["partido"] != "—")
    total = sum(usados.values())
    livres = [c for c in cs if not c["erros"] and c["cnpj"][:8] not in feitos]
    for c in sorted(livres, key=lambda c: (usados.get(c["partido"], 0) if c["partido"] != "—" else -1, -c["pago"])):
        if c["partido"] != "—" and total >= 2 and (usados.get(c["partido"], 0) + 1) / (total + 1) > MAX_PARTIDO:
            continue
        return c
    return None


def publicar():
    """1 por execução (cron diário): escolhe pela regra, audita na hora, agenda. Segurou → tenta o próximo."""
    from . import auditoria, publicar as pub
    feitos = json.loads(PUBLICADOS.read_text(encoding="utf-8")) if PUBLICADOS.exists() else {}
    cs = candidatos()
    rel = []
    for _ in range(len(cs)):
        c = escolher(cs, feitos)
        if not c:
            break
        post = post_de(c)
        prob = [m for g, m in auditoria.conferir_sancao(post) if g == "segurar"]
        if prob:
            rel.append(f"segurado: {c['favorecido']} — {prob}")
            c["erros"] = prob
            continue
        res = pub.agendar([post])
        rel.append(f"agendado: {c['favorecido']} ({c['partido']}) — {res}")
        if res and str(res[0][1]).startswith("agendado"):
            feitos[c["cnpj"][:8]] = {"partido": c["partido"], "autor": c["autor"], "texto": c["texto"], "resultado": res[0][1]}
            PUBLICADOS.write_text(json.dumps(feitos, ensure_ascii=False, indent=1), encoding="utf-8")
        break
    print("\n".join(rel) or "sanções: nada a publicar hoje")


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

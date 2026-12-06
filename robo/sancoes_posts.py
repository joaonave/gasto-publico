"""Formato "emenda pagou entidade com inidoneidade no CEIS" — regras após a auditoria do Grok (06/12/2026).

Quem pode virar post (todas as regras, sem exceção manual):
C1 inidoneidade que vale para a esfera federal: abrangência "Todas as Esferas", fundamento numa lista fechada
   (Lei 14.133 art. 156 IV; Lei 8.666 art. 87 IV; Lei 13.019 art. 73 III; Lei 8.443 art. 46 — TCU) e observações
   sem restrição ("âmbito", "efeitos no", liminar, suspensão, decisão judicial);
C2 "com prazo" e fim vazio = fora (feito na base, bases2.vigente);
M3 vigente no mês inteiro do pagamento (começou até o dia 1, termina no último dia ou depois);
C3 a emenda é posterior à sanção: ano da emenda > ano do início; ou todos os convênios da emenda publicados na data
   do início ou depois. Senão, fora (o pagamento é resto de contrato anterior, que é legal);
CNPJ igual ao sancionado, ou sanção na matriz (/0001); pagamento do ano corrente, >= R$ 50 mil;
autor identificado: parlamentar da base (partido atual), comissão ou bancada de tabela fixa. Desconhecido = fora.
Texto: "EMPRESA" ou "ENTIDADE" pela natureza jurídica; tipo, órgão e período da sanção; ano da emenda; ressalva.
Decisão do João (06/12/2026): caso isolado ou polêmico fica fora. Sem texto manual, sem exceção: o que não passa
nas regras e no verificador com o texto padrão não vai ao ar.
Publicação: verificador do canal (fato na base, #GastoPublico, equilíbrio semanal de partidos) → auditoria
independente → Buffer → histórico. Desligada até aprovação do João.
"""
import json
import re
import unicodedata
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MIN_PAGO = 50_000
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()
LINK_CEIS = "https://portaldatransparencia.gov.br/sancoes/ceis"
import os
# mesmo histórico do verificar --historico (o do Grok fica fora do repositório: ../historico.jsonl)
HIST = Path(os.environ.get("HISTORICO_CANAL") or (RAIZ.parent / "historico.jsonl"))
SIGLAS = {"CONTROLADORIA-GERAL DA UNIAO": "CGU", "TRIBUNAL DE CONTAS DA UNIAO": "TCU",
          "MINISTERIO PUBLICO DA UNIAO": "MPU", "DEPARTAMENTO NACIONAL DE INFRAESTRUTURA DE TRANSPORTES": "DNIT"}
COMISSOES = {  # nome oficial; comissão fora da tabela = fora do post (não inventar nome)
    "COM. ESPORTE": "Comissão do Esporte",
    "COM. DE INTEGRACAO NACIONAL E DES. REGIONAL": "Comissão de Integração Nacional e Desenvolvimento Regional",
}
UFS = {"ACRE": "Acre", "ALAGOAS": "Alagoas", "AMAPA": "Amapá", "AMAZONAS": "Amazonas", "BAHIA": "Bahia",
       "CEARA": "Ceará", "DISTRITO FEDERAL": "Distrito Federal", "ESPIRITO SANTO": "Espírito Santo", "GOIAS": "Goiás",
       "MARANHAO": "Maranhão", "MATO GROSSO": "Mato Grosso", "MATO GROSSO DO SUL": "Mato Grosso do Sul",
       "MINAS GERAIS": "Minas Gerais", "PARA": "Pará", "PARAIBA": "Paraíba", "PARANA": "Paraná",
       "PERNAMBUCO": "Pernambuco", "PIAUI": "Piauí", "RIO DE JANEIRO": "Rio de Janeiro",
       "RIO GRANDE DO NORTE": "Rio Grande do Norte", "RIO GRANDE DO SUL": "Rio Grande do Sul", "RONDONIA": "Rondônia",
       "RORAIMA": "Roraima", "SANTA CATARINA": "Santa Catarina", "SAO PAULO": "São Paulo", "SERGIPE": "Sergipe",
       "TOCANTINS": "Tocantins"}
OBS_RESTRICAO = re.compile(r"[aâ]mbito|efeitos? n[oa]|liminar|suspens|decis[aã]o judicial", re.I)


def _sa(t):
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().upper()


def _d(t):
    try:
        return date(int(t[6:10]), int(t[3:5]), int(t[:2]))
    except (ValueError, TypeError):
        return None


_FUND = re.compile(r"^\s*(?:LEI\s+(\d+)(?:\s*\([A-Z]{2}\))?|(ESTABELECE O REGIME JURIDICO DAS PARCERIAS)[^-]*)"
                   r"\s*-\s*ART\.?\s*(\d+)\s*(?:,\s*([IVX][IVX ,]*?))?\s*-")
# A categoria do CEIS já diz que a sanção é inidoneidade; o fundamento pode citar o artigo da sanção ou o da infração.
# Lei 14.133: art. 155 (infrações VIII–XII, ou II–VII se mais grave) → sanção do art. 156, IV, § 5º: todos os entes.
# Lei 8.666: art. 88 manda aplicar as sanções do art. 87, III e IV. Lei 13.019, art. 73, III: todas as esferas.
# Lei 8.443, art. 46 (TCU): licitações federais e de outros entes com recursos federais transferidos.
FUND_OK = {("14133", "156"): "IV", ("14133", "155"): None, ("8666", "87"): "IV", ("8666", "88"): None,
           ("13019", "73"): "III", ("8443", "46"): None}


def fundamento_ok(f):
    """Vários fundamentos vêm separados por ';': basta um estar na lista."""
    return any(_um_fundamento(x) for x in (f or "").split(";"))


def _um_fundamento(f):
    """Só o cabeçalho "LEI n - ART. x, inciso -" conta (o texto da lei que vem depois cita outros incisos).
    A Lei 13.019 aparece no CEIS pela ementa ("Estabelece o regime jurídico das parcerias...")."""
    m = _FUND.match(_sa(f))
    if not m:
        return False
    lei = "13019" if m.group(2) else m.group(1)
    inc_exigido = FUND_OK.get((lei, m.group(3)), False)
    if inc_exigido is False:
        return False
    incisos = {x.strip() for x in (m.group(4) or "").split(",") if x.strip()}
    return inc_exigido is None or inc_exigido in incisos


def alcanca_federal(s):
    return ("inidoneidade" in (s.get("categoria") or "").lower()
            and (s.get("abrangencia") or "").startswith("Todas as Esferas")
            and fundamento_ok(s.get("fundamento"))
            and not OBS_RESTRICAO.search(s.get("observacoes") or ""))


def _norm_nome(n):
    n = re.sub(r"\b(LTDA|EIRELI|S/?A|ME|EPP)\b\.?", "", _sa(n))
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", n).split())


def convenios_do_favorecido(a):
    """Só os convênios da emenda cujo convenente é este favorecido (a emenda pode ter centenas de convênios)."""
    alvo = _norm_nome(a.get("favorecido"))
    return sorted(c["publicado"] for c in a.get("convenios") or []
                  if isinstance(c, dict) and alvo and _norm_nome(c.get("convenente")) == alvo)


_PNCP = {}


def pncp_contratos(cnpj):
    """Datas de assinatura dos contratos do CNPJ no PNCP (busca). None = PNCP indisponível (segura)."""
    if cnpj in _PNCP:
        return _PNCP[cnpj]
    import subprocess
    datas, pagina = [], 1
    while True:
        url = f"https://pncp.gov.br/api/search/?q={cnpj}&tipos_documento=contrato&pagina={pagina}&tam_pagina=100"
        r = subprocess.run(["curl", "-s", "--max-time", "60", url], capture_output=True, text=True)
        try:
            d = json.loads(r.stdout)
        except ValueError:
            _PNCP[cnpj] = None
            return None
        itens = d.get("items") or []
        for it in itens:
            if re.sub(r"\D", "", str(it.get("orgao_cnpj") or "")) == cnpj:
                continue  # o CNPJ apareceu como órgão, não como fornecedor
            dt = it.get("data_assinatura") or it.get("data_inicio_vigencia") or it.get("data_publicacao_pncp")
            if dt:
                datas.append(str(dt)[:10])
        if len(itens) < 100 or pagina >= 10:
            break
        pagina += 1
    _PNCP[cnpj] = sorted(datas)
    return _PNCP[cnpj]


def posterior(a):
    """C3: o dinheiro não é de contrato/convênio anterior à sanção.
    Convênio deste favorecido: todos publicados na data do início ou depois.
    Sem convênio (execução direta): o ano da emenda não prova nada → PNCP: nenhum contrato do CNPJ antes do início
    (e pelo menos um contrato achado, para o post citar a data)."""
    ini = _d(a["sancao"]["inicio"])
    if not ini or not a.get("ano_emenda"):
        return False
    convs = convenios_do_favorecido(a)
    if convs:
        a["data_base"] = ("convênio publicado em", convs[0])
        return all(c >= ini.isoformat() for c in convs)
    ctr = pncp_contratos(a["cnpj"])
    if not ctr:
        return False
    a["data_base"] = ("contrato no PNCP desde", ctr[0])
    return all(c >= ini.isoformat() for c in ctr)


def cnpj_ok(pago, sancionado):
    return pago == sancionado or (pago[:8] == sancionado[:8] and sancionado[8:12] == "0001")


def autor(nome):
    """(texto, partido). partido '—' = comissão/bancada (neutro). None = autor desconhecido (fora)."""
    n = _sa(nome).strip()
    if n in COMISSOES:
        return COMISSOES[n], "—"
    m = re.match(r"BANCADA D[EOA]S? (.+)$", n)
    if m and m.group(1) in UFS:
        return f"bancada de {UFS[m.group(1)]}", "—"
    base = json.loads((RAIZ / "dados" / "parlamentares.json").read_text(encoding="utf-8"))
    p = base.get(n)
    return (p["nome"], p["partido"]) if p else (None, None)


def _orgao(s):
    o = s.get("orgao") or ""
    sig = SIGLAS.get(_sa(o).strip())
    if sig:
        return sig
    m = re.match(r"PREFEITURA(?: MUNICIPAL)? DE (.+?)(?:\s*[-(].*)?$", _sa(o))
    if m:
        return f"Prefeitura de {m.group(1).title()} ({s.get('uf_orgao')})"
    return o


def _nome(n):
    n = re.sub(r"\s*-\s*", " ", n or "").strip()
    n = re.sub(r"\b(LTDA|EIRELI|S/?A|ME|EPP)\.?$", "", n, flags=re.I).strip()
    out = []
    for w in n.split():
        out.append(w if not re.search(r"[AEIOU]", w.upper()) else
                   (w.lower() if w.upper() in ("DE", "DA", "DO", "DAS", "DOS", "E") else w.capitalize()))
    return " ".join(out)


def _valor(v):
    if v >= 1e6:
        return f"R$ {v / 1e6:,.1f} MI".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {round(v / 1e3):,} MIL".replace(",", ".")


def entidade(natureza):
    return "EMPRESA" if re.search(r"empres|sociedade|ltda|eireli|limitada|individual", natureza or "", re.I) else "ENTIDADE"


def texto(a, nome_autor):
    s = a["sancao"]
    am = a["ano_mes"]
    periodo = f"{s['inicio']} a {s['fim']}" if s.get("fim") else f"desde {s['inicio']}, sem prazo"
    return (f"EMENDA DE {a['ano_emenda']} PAGOU {_valor(a['pago'])} A {entidade(a.get('natureza'))} COM SANÇÃO NO CEIS\n\n"
            f"{_nome(a['favorecido'])}: inidoneidade ({_orgao(s)}, {periodo}).\n"
            f"Pago em {MESES[int(am[4:6]) - 1]}/{am[:4]}; emenda de {nome_autor}; {_data_base(a)}.\n\n"
            f"A sanção não anula contrato anterior.\nCEIS e Portal da Transparência.\n#GastoPublico")


def _data_base(a):
    rot, iso = a["data_base"]
    return f"{rot} {iso[8:10]}/{iso[5:7]}/{iso[:4]}"


def fato(a, partido):
    return {"id": f"sancao:{a['cnpj']}:{a['codigo_emenda']}:{a['ano_mes']}", "tipo": "sancao_pagamento",
            "situacao": "pago", "valor": a["pago"], "partido": "" if partido == "—" else partido,
            "numeros": {"pago": a["pago"]}, "link": LINK_CEIS}


def candidatos():
    arq = RAIZ / "dados" / "sancoes" / "achados_emendas.json"
    achados = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else []
    ano = str(date.today().year)
    porque, ok, total, aprov = {}, {}, 0, 0
    for a in achados:
        total += 1
        s = a["sancao"]
        k = (a["cnpj"], a.get("codigo_emenda"), a["ano_mes"])
        motivo = ("não é inidoneidade" if "inidoneidade" not in (s.get("categoria") or "").lower() else
                  f"pagamento fora de {ano}" if a["ano_mes"][:4] != ano else
                  "abaixo de R$ 50 mil" if a["pago"] < MIN_PAGO else
                  "não alcança a esfera federal (abrangência/fundamento/observação)" if not alcanca_federal(s) else
                  "sem código da emenda" if not (a.get("codigo_emenda") or "")[:4].isdigit() else
                  "sanção só na filial" if not cnpj_ok(a["cnpj"], s["cnpj"]) else
                  "contrato/convênio anterior à sanção ou PNCP indisponível" if not posterior(a) else None)
        nome_autor, partido = autor(a.get("autor"))
        if not motivo and not nome_autor:
            motivo = "autor fora da base (ex-parlamentar ou nome não reconhecido)"
        if motivo:
            porque[motivo] = porque.get(motivo, 0) + 1  # por registro: a soma fecha com o total
            continue
        aprov += 1
        if k not in ok or a["pago"] > ok[k]["pago"]:  # mesma emenda/mês com 2 sanções: conta 1 vez
            t = texto(a, nome_autor)
            ok[k] = {**a, "autor_texto": nome_autor, "partido": partido, "texto": t, "fato": fato(a, partido)}
    melhor = {}
    for c in ok.values():  # 1 post por entidade: o maior pagamento
        if c["cnpj"][:8] not in melhor or c["pago"] > melhor[c["cnpj"][:8]]["pago"]:
            melhor[c["cnpj"][:8]] = c
    porque["aprovados (registros)"] = aprov
    porque["TOTAL de registros"] = total
    return sorted(melhor.values(), key=lambda c: -c["pago"]), porque


def post_de(c):
    return {"texto": c["texto"], "corpo_sem_link": c["texto"], "link": LINK_CEIS, "variante_link": "resposta",
            "card": None, "fatos": [c["fato"]["id"]], "sancao_cnpj_pago": c["cnpj"],
            "sancao_cnpj_sancionado": c["sancao"]["cnpj"], "sancao_codigo_emenda": c["codigo_emenda"],
            "sancao_ano_mes": c["ano_mes"], "sancao_data_base": list(c["data_base"])}


def _historico():
    return [json.loads(l) for l in HIST.read_text(encoding="utf-8").splitlines() if l.strip()] if HIST.exists() else []


def avaliar(cs, auditar=False):
    """Passa cada candidato pelo verificador do canal (e, se pedido, pela auditoria). Não publica."""
    from . import verificar
    hist = _historico()
    contagem = verificar._partidos_semana(hist)
    publicados = verificar.ja_publicados(hist)
    base = {c["fato"]["id"]: c["fato"] for c in cs}
    for c in cs:
        p = post_de(c)
        c["verificador"] = verificar.verificar({"texto": p["texto"], "fatos": p["fatos"]}, base, contagem.copy(),
                                               "post", publicados)
        if auditar:
            from . import auditoria
            c["auditoria"] = [m for g, m in auditoria.conferir_sancao(p) if g == "segurar"]
    return cs


def rodar(auditar=False):
    cs, fora = candidatos()
    avaliar(cs, auditar)
    linhas = ["# Simulação: emenda pagou entidade com inidoneidade no CEIS (não publicado)", "",
              f"Entidades aprovadas nas regras de seleção: {len(cs)}",
              f"Histórico do canal usado no rodízio: {HIST} ({'existe' if HIST.exists() else 'NÃO EXISTE: publicação bloqueada'})",
              "", "Registros por motivo (a soma fecha com o total):"]
    linhas += [f"- {m}: {n}" for m, n in fora.items()] + [""]
    for c in cs:
        linhas += [f"## {c['favorecido']} {c['cnpj']} | {c['autor_texto']} ({c['partido']}) | emenda {c['codigo_emenda']}",
                   f"verificador: {c['verificador'] or 'ok'} | auditoria: {c.get('auditoria', 'não rodada') or 'ok'} "
                   f"| {len(c['texto'])} caracteres", "```", c["texto"], "```", ""]
    (RAIZ / "dados" / "diag" / "sancoes_posts.md").write_text("\n".join(linhas), encoding="utf-8")
    print(f"sanções: {len(cs)} candidatos; fora: {fora}")


def publicar():
    """Não ligado em nenhum workflow: depende de aprovação do João."""
    from datetime import datetime, timezone
    from . import publicar as pub
    if not HIST.exists():
        print(f"sanções: sem histórico do canal em {HIST} (defina HISTORICO_CANAL): nada publicado")
        return
    cs, _ = candidatos()
    for c in avaliar(cs, auditar=True):
        if c["verificador"] or c["auditoria"]:
            continue
        res = pub.agendar([post_de(c)])
        print(f"{c['favorecido']}: {res}")
        if res and str(res[0][1]).startswith("agendado"):
            with HIST.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"quando": datetime.now(timezone.utc).isoformat(timespec="seconds"), "modo": "post",
                                     "fatos": [c["fato"]["id"]], "partidos": [c["fato"]["partido"]] if c["fato"]["partido"] else [],
                                     "buffer": res[0][1]}, ensure_ascii=False) + "\n")
        return
    print("sanções: nada aprovado hoje")

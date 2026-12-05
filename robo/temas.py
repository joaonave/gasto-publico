"""Posts de substância sobre emendas (além de contrato): quem recebe sem ser prefeitura, e para que área vai.

Regras para não errar (aprendidas em 05/12/2026):
- "Quem recebe": empresa, entidade ou estatal que recebeu pagamento de emenda. Sempre com o PORQUÊ (ação
  orçamentária da emenda) e quem indicou. Pagamento a empresa não é irregular: nada de insinuação.
- "Área": série por função usando valor EMPENHADO por ano da emenda, só anos FECHADOS (o pago de um ano ainda
  cresce nos anos seguintes com restos a pagar) e SEM emenda de relator (extinta pelo STF em 2022; inflava 2020-22).
  Emenda Pix aparece como "Encargos especiais", sem área: fica fora e o post avisa.
"""
from collections import defaultdict
from datetime import datetime

from . import emendas, emendas_portal
from .shows import valor_manchete

LINK = "https://portaldatransparencia.gov.br/emendas"
MIN_FAVORECIDO = 20_000_000   # quem recebe: só valores grandes
MIN_AREA = 100_000_000        # área: só funções com volume relevante no ano
FUNCOES_FORA = {"ENCARGOS ESPECIAIS", "MULTIPLO", ""}  # Pix e "múltiplo" não dizem a área
RELATOR = "EMENDA DE RELATOR"


def _vm(v):
    return valor_manchete(v)


def _v(v):
    return (_vm(v).replace("BILHÕES", "bi").replace("BILHÃO", "bi").replace("MILHÕES", "mi").replace("MILHÃO", "mi")
            .replace("MIL", "mil"))


def _acao_curta(a):
    a = " ".join((a or "").split()).capitalize()
    return a if len(a) <= 60 else a[:57].rsplit(" ", 1)[0] + "…"


def _autor(a, cadastro):
    c = cadastro.get(emendas.norm(a))
    if c:
        return f"{c['cargo']} {c['nome']} ({c['partido']}-{c['uf']})"
    return " ".join(a.split()).title().replace("Com. ", "Comissão ").replace("De ", "de ").replace("Do ", "do ") \
        .replace("Da ", "da ").replace(" E ", " e ")


def favorecidos(linhas, funcoes, cadastro, ano=None):
    """Fatos 'quem recebe' do ano corrente (ano do pagamento), com ação e autores."""
    ano = ano or str(datetime.now().year)
    acao = defaultdict(lambda: defaultdict(float))  # código da emenda -> ação -> peso
    for r in funcoes:
        if r.get("codigo") and r["codigo"] != "Sem informação":
            acao[r["codigo"]][r.get("acao") or "?"] += r.get("empenhado") or r.get("pago") or 1
    tot, por_acao, por_autor, info = defaultdict(float), defaultdict(lambda: defaultdict(float)), \
        defaultdict(lambda: defaultdict(float)), {}
    for r in linhas:
        if r.get("ano") != ano or not r.get("pago"):
            continue
        esf = emendas_portal.esfera(r.get("natureza"))
        if esf not in ("privado", "estatal"):
            continue
        k = r.get("cod_favorecido") or r.get("favorecido")
        info[k] = (r.get("favorecido") or "", r.get("natureza") or "", esf, r.get("municipio") or "", r.get("uf") or "")
        tot[k] += r["pago"]
        por_autor[k][r.get("autor") or "?"] += r["pago"]
        ac = acao.get(r.get("codigo") or "")
        if ac:
            s = sum(ac.values())
            for nome, peso in ac.items():
                por_acao[k][nome] += r["pago"] * peso / s
    nomes = defaultdict(set)  # nome normalizado -> códigos (o nome curto da manchete tem que ser único)
    for r in linhas:
        nomes[emendas_portal._n(r.get("favorecido"))].add(r.get("cod_favorecido") or r.get("favorecido"))

    def curto(nome, k):
        if " - " in nome:  # "FIOTEC - FUNDACAO PARA..." → tenta a sigla primeiro
            sigla = nome.split(" - ")[0].strip()
            cn = emendas_portal._n(sigla)
            if {x for nm, cods in nomes.items() if nm.startswith(cn) for x in cods} == {k}:
                return sigla
        ps = nome.split()
        for n in range(3, len(ps) + 1):
            c = " ".join(ps[:n]).rstrip(",.-")
            cn = emendas_portal._n(c)
            if {x for nm, cods in nomes.items() if nm.startswith(cn) for x in cods} == {k}:
                return c
        return None

    out = []
    for k, v in sorted(tot.items(), key=lambda kv: -kv[1]):
        if v < MIN_FAVORECIDO:
            break
        acoes = sorted(por_acao[k].items(), key=lambda kv: -kv[1])
        if not acoes or sum(x for _, x in acoes) < 0.6 * v:
            continue  # sem o porquê para a maior parte do valor: não posta
        nome, natureza, esf, mun, uf = info[k]
        autores = sorted(por_autor[k].items(), key=lambda kv: -kv[1])
        c = curto(nome, k)
        if not c:
            continue  # nome não identifica um único favorecido: não posta
        manchete = f"{c.upper()} RECEBEU {_vm(v)} EM EMENDAS EM {ano}"
        para = f"{_acao_curta(acoes[0][0])} ({_v(acoes[0][1])})"
        quem = f"{_autor(autores[0][0], cadastro)} ({_v(autores[0][1])})"
        linha = f"Para quê: {para}.\nQuem mais indicou: {quem}."
        empresa = any(t in emendas_portal._n(natureza) for t in ("SOCIEDADE", "EMPRESARI", "LIMITADA", "ANONIMA"))
        comentario = ("Estatal também recebe emenda." if esf == "estatal" else
                      "Pago direto a quem forneceu, não à prefeitura." if empresa else
                      "Pago direto à entidade, não à prefeitura.")
        out.append({"id": f"favorecido-{emendas.norm(k)}-{ano}", "tipo": "favorecido", "link": LINK,
                    "valor": v, "valor_manchete": _vm(v), "manchete_padrao": manchete, "linha_fato": linha,
                    "comentario_fixo": comentario, "favorecido": nome, "natureza": natureza, "uf": "", "municipio": "",
                    "ano": ano, "acoes": [[a, round(x, 2)] for a, x in acoes[:3]],
                    "autores": [[a, round(x, 2)] for a, x in autores[:3]],
                    "contexto": f"Pagamentos de emendas em {ano} a {nome} ({natureza}, {mun}-{uf}), Portal da Transparência."})
    return out


def reclassificado(acao, fn, ano, delta):
    """Quanto da variação de `fn` é a mesma ação orçamentária trocando de função entre ano-1 e ano.
    Ex.: 'apoio a projetos de desenvolvimento sustentável local' sair de Agricultura e entrar em Urbanismo
    faz Urbanismo "subir" sem dinheiro novo."""
    migrou = 0.0
    for a, anos in acao.items():
        agora, antes = anos.get(ano, {}), anos.get(ano - 1, {})
        if delta > 0:  # entrou em fn vindo de outra função
            fora_antes = sum(x for f, x in antes.items() if f != fn)
            migrou += min(max(agora.get(fn, 0) - antes.get(fn, 0), 0), fora_antes)
        else:          # saiu de fn para outra função
            fora_agora = sum(x for f, x in agora.items() if f != fn)
            migrou += min(max(antes.get(fn, 0) - agora.get(fn, 0), 0), fora_agora)
    return migrou


def areas(funcoes, ano_fechado=None):
    """Fatos 'para onde vai': empenhado por função, último ano fechado contra o anterior, sem relator."""
    ano = int(ano_fechado or datetime.now().year - 1)
    serie = defaultdict(lambda: defaultdict(float))
    acao = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))  # ação -> ano -> função -> empenhado
    for r in funcoes:
        if emendas_portal._n(r.get("tipo")) == RELATOR:
            continue
        fn = r.get("funcao") or ""
        acao[emendas_portal._n(r.get("acao"))][int(r["ano"])][fn] += r.get("empenhado") or 0
        if emendas_portal._n(fn) in FUNCOES_FORA:
            continue
        serie[fn][int(r["ano"])] += r.get("empenhado") or 0
    # ano em que muita emenda ficou sem função ("Múltiplo": em 2024, R$ 2,8 bi de comissão) não serve de base:
    # o dinheiro aparece "novo" no ano seguinte só porque ganhou função. Compara com o ano válido mais recente.
    total, multiplo = defaultdict(float), defaultdict(float)
    for a_, por_fn in ((a_, f) for anos_ in acao.values() for a_, f in anos_.items()):
        for f_, x in por_fn.items():
            total[a_] += x
            if emendas_portal._n(f_) == "MULTIPLO":
                multiplo[a_] += x
    base = next((b for b in range(ano - 1, ano - 5, -1) if total.get(b) and multiplo.get(b, 0) <= 0.05 * total[b]), None)
    out = []
    for fn, d in serie.items():
        if base is None:
            break
        v, ant = d.get(ano, 0), d.get(base, 0)
        if v < MIN_AREA and ant < MIN_AREA or not ant:
            continue
        pct = round(100 * (v - ant) / ant)
        if abs(pct) < 15:
            continue  # variação pequena não é notícia
        if base == ano - 1 and reclassificado(acao, fn, ano, v - ant) > 0.3 * abs(v - ant):
            continue  # a variação vem de ação que mudou de função no orçamento, não de dinheiro novo
        verbo = "SUBIRAM" if pct > 0 else "CAÍRAM"
        periodo = f"EM {ano}" if base == ano - 1 else f"DE {base} A {ano}"
        manchete = f"EMENDAS PARA {fn.upper()} {verbo} {abs(pct)}% {periodo}: {_vm(v)}"
        anos = list(range(min(base, ano - 2), ano + 1))
        linha = (" · ".join(f"{a}: {_v(d.get(a, 0))}" for a in anos) +
                 "\nValor empenhado, sem emenda de relator. Emenda Pix não tem área e fica fora." +
                 (f" {ano - 1} fica fora: muita emenda sem área." if base != ano - 1 else ""))
        out.append({"id": f"area-{emendas.norm(fn)}-{ano}", "tipo": "area", "link": LINK, "valor": v,
                    "valor_manchete": _vm(v), "manchete_padrao": manchete, "linha_fato": linha,
                    "comentario_fixo": "Seu deputado mandou emenda para quê?", "funcao": fn, "ano": str(ano),
                    "serie": {str(a): round(d.get(a, 0), 2) for a in anos}, "pct": pct, "base": str(base),
                    "uf": "", "municipio": "",
                    "contexto": f"Emendas empenhadas por função, {anos[0]}-{ano}, Portal da Transparência."})
    return sorted(out, key=lambda f: -abs(f["pct"]))

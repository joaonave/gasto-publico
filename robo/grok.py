"""Arquivo diário para o Grok: base de fatos + desempenho no Buffer + destaques.

O Grok lê o X (posts-alvo, pautas em alta, quem engaja) e escreve as respostas; o código só entrega fatos
conferidos e o verificador (robo/verificar.py). Nada aqui publica.

Saída (repositório público, lida pela URL):
- saida/grok/fatos.json   base completa (o verificador usa esta)
- saida/grok/hoje.json    resumo do dia: desempenho, destaques, regras
- saida/grok/AAAAMMDD.json cópia do resumo do dia
Rodar: python -m robo.grok
"""
import json
import os
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import acervo, cota, emendas, emendas_portal, homicidios, municipio, pontos, prefeitos, ranking

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "saida" / "grok"
BRT = timezone(timedelta(hours=-3))
RAW = "https://raw.githubusercontent.com/joaonave/gasto-publico/main/saida/grok/"
BASE_URL = "https://github.com/joaonave/gasto-publico/releases/download/grok/fatos.json"  # fora do git (14 MB/dia)
LINK_EMENDAS = ranking.LINK
MIN_DESTINO = 100_000      # emenda autor → município: só a partir deste valor no ano
MAX_DESTINO = 15_000       # teto de linhas autor → município na base

REGRAS = [
    "Post do canal: MANCHETE EM CAIXA ALTA na 1ª linha, comentário em texto normal, #GastoPublico, sem link "
    "(o código põe a fonte oficial no 1º comentário). Até 3 por rodada; fato já publicado reprova.",
    "Resposta a outra conta: texto normal, sem publicar (resposta automática é proibida pelo X).",
    "Sempre: até 280 caracteres, sem @, sem link no texto.",
    "Só números que estão nos fatos citados (campo numeros). Cite os ids dos fatos usados.",
    "Situação manda no verbo: 'contratado' = contratou/fechou contrato; 'empenhado' = reservou; "
    "'pago' = pagou. Contrato não é pagamento. Publicidade (valor_e_teto) = 'de até'.",
    "Sem palavra de acusação (corrupção, desvio, roubo, superfaturamento, fraude, crime, esquema...).",
    "Mesmo critério para todos os partidos; o verificador reprova se um partido passar de 40% na semana.",
    "Passe cada resposta pelo verificador antes de entregar; reescreva o que for reprovado.",
]


def _brl(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _fato(id_, tipo, texto, valor, situacao, link, fonte, data="", partido="", **extra):
    numeros = {"valor": round(valor, 2)} if valor is not None else {}
    numeros.update({k: v for k, v in extra.pop("numeros", {}).items() if v is not None})
    return dict({"id": id_, "tipo": tipo, "texto": texto, "valor": None if valor is None else round(valor, 2),
                 "valor_txt": "" if valor is None else _brl(valor),
                 "situacao": situacao, "data": data, "link": link, "fonte": fonte, "partido": partido,
                 "numeros": numeros}, **extra)


# ---------- fontes → fatos ----------

def fatos_contratos(pop, pref):
    out = []
    for f in acervo.carregar()["fatos"].values():
        cod = pop.cod(f)
        p = pref.get(cod, {})
        hab = pop.por_cod.get(cod)
        teto = f.get("tipo") == "midia"
        texto = (f"{f.get('orgao', '')} ({f.get('uf', '')}) – contrato com {f.get('fornecedor', '')}: "
                 f"{(f.get('objeto') or '')[:160]}")
        out.append(_fato(
            f"pncp:{f['id']}", f"contrato_{f.get('tipo')}", texto, f.get("valor", 0), "contratado", f.get("link", ""),
            "PNCP", data=f.get("data_assinatura", ""), partido=p.get("partido", ""),
            municipio=f.get("municipio", ""), uf=f.get("uf", ""), cod_ibge=cod, artista=f.get("artista", ""),
            fornecedor=f.get("fornecedor", ""), valor_e_teto=teto,
            prefeito=(f"{p['nome']} ({p['partido']}, eleito em 2024 – TSE)" if p else ""),
            numeros={"por_morador": round(f["valor"] / hab, 2) if hab else None, "populacao": hab}))
    return out


def fatos_emendas(linhas, cadastro, ano):
    pago, pix, emp = defaultdict(float), defaultdict(float), defaultdict(float)
    destino, recebido = defaultdict(float), defaultdict(float)
    for r in linhas:
        if r.get("ano") != ano:
            continue
        k = emendas.norm(r.get("autor"))
        v = r.get("pago") or 0
        emp[k] += r.get("empenhado") or 0
        if not v:
            continue
        pago[k] += v
        if r.get("tipo") == ranking.PIX:
            pix[k] += v
        if r.get("municipio") and r.get("uf"):
            destino[(k, r["municipio"], r["uf"])] += v
            recebido[(r["municipio"], r["uf"])] += v
    out = []
    for k, v in pago.items():
        c = cadastro.get(k)
        if not c:
            continue  # coletivas (bancada/comissão/relator) e ex-parlamentares ficam fora
        quem = f"{c['cargo']} {c['nome']} ({c['partido']}-{c['uf']})"
        out.append(_fato(f"emenda:autor:{k}:{ano}", "emenda_autor", f"{quem}: emendas pagas em {ano}", v, "pago",
                         LINK_EMENDAS, "Portal da Transparência", data=ano, partido=c["partido"], parlamentar=c["nome"],
                         uf=c["uf"], numeros={"pix": round(pix.get(k, 0), 2)}))
        if emp.get(k):
            out.append(_fato(f"emenda:autor-empenhado:{k}:{ano}", "emenda_autor", f"{quem}: emendas empenhadas em {ano}",
                             emp[k], "empenhado", LINK_EMENDAS, "Portal da Transparência", data=ano,
                             partido=c["partido"], parlamentar=c["nome"], uf=c["uf"]))
    top = sorted(((kk, v) for kk, v in destino.items() if v >= MIN_DESTINO and kk[0] in cadastro), key=lambda x: -x[1])
    for (k, mun, uf), v in top[:MAX_DESTINO]:
        c = cadastro[k]
        out.append(_fato(f"emenda:destino:{k}:{emendas.norm(mun)}-{uf}:{ano}", "emenda_destino",
                         f"{c['cargo']} {c['nome']} ({c['partido']}-{c['uf']}) → {mun} ({uf}): emendas pagas em {ano}",
                         v, "pago", LINK_EMENDAS, "Portal da Transparência", data=ano, partido=c["partido"],
                         parlamentar=c["nome"], municipio=mun, uf=uf))
    for (mun, uf), v in recebido.items():
        if v >= MIN_DESTINO:
            out.append(_fato(f"emenda:municipio:{emendas.norm(mun)}-{uf}:{ano}", "emenda_municipio",
                             f"{mun} ({uf}): emendas recebidas em {ano} (todos os autores)", v, "pago", LINK_EMENDAS,
                             "Portal da Transparência", data=ano, municipio=mun, uf=uf))
    return out


def fatos_cota(ano, cadastro, log):
    out = []
    for nome, fn in (("Câmara", lambda: cota.camara(ano)), ("Senado", lambda: cota.senado(ano, cadastro))):
        try:
            dados = fn()
        except Exception as e:  # noqa: BLE001
            log.append(f"cota {nome}: indisponível ({str(e)[:120]})")
            continue
        log.append(f"cota {nome}: {len(dados)} parlamentares")
        for k, d in dados.items():
            quem = f"{d['cargo']} {d['nome']} ({d['partido']}-{d['uf']})"
            out.append(_fato(f"cota:{d['cargo']}:{k}:{ano}", "cota_total", f"{quem}: cota parlamentar reembolsada em {ano}",
                             d["total"], "pago", d["link"], f"{nome} (dados abertos)", data=ano, partido=d["partido"],
                             parlamentar=d["nome"], uf=d["uf"], numeros={"notas": d["notas"]}))
            m = d.get("maior")
            if m and m["valor"] > 0:
                out.append(_fato(f"cota:maior:{d['cargo']}:{k}:{ano}", "cota_nota",
                                 f"{quem}: maior nota da cota em {ano} – {m['tipo']}, {m['fornecedor']}", m["valor"],
                                 "pago", m["link"] or d["link"], f"{nome} (dados abertos)", data=m["data"],
                                 partido=d["partido"], parlamentar=d["nome"], uf=d["uf"]))
    return out


def fatos_municipios(cods, pop, hom, muni_cache, pref):
    nome = {c: n for n, c in pop.por_nome.items()}  # "NOME|UF"
    out = []
    for cod in sorted(c for c in cods if c):
        d = muni_cache.get(cod, {})
        h = hom.de(cod) if hom.ok else None
        if h and h[2] < 15:
            h = None  # cidade pequena oscila: mesma regra do 1º comentário do robô (15+ óbitos no período)
        nums = {"populacao": pop.por_cod.get(cod), "idhm": d.get("idhm"),
                "pct_sem_esgoto": round(100 - d["esgoto"], 1) if "esgoto" in d else None,
                "pct_sem_agua": round(100 - d["agua"], 1) if "agua" in d else None,
                "pct_precario": d.get("precario"),
                "homicidios_por_100mil_ano": round(h[0], 1) if h else None,
                "homicidios_vezes_media_br": round(h[1], 1) if h else None,
                "homicidios_periodo": h[2] if h else None,
                "br_pct_sem_esgoto": municipio.BRASIL["sem_esgoto"], "br_pct_sem_agua": municipio.BRASIL["sem_agua"]}
        p = pref.get(cod, {})
        out.append(_fato(f"mun:{cod}", "indicador_municipio",
                         f"Indicadores de {nome.get(cod, cod).replace('|', ' (')}) (IBGE Censo 2022, PNUD 2010, DataSUS {getattr(hom, 'anos', '')})",
                         None, "indicador", f"https://cidades.ibge.gov.br/brasil/{cod}", "IBGE / PNUD / DataSUS",
                         cod_ibge=cod, prefeito=(f"{p['nome']} ({p['partido']}, eleito em 2024 – TSE)" if p else ""),
                         numeros=nums))
    return out


# ---------- desempenho e destaques ----------

def desempenho(log):
    try:
        from . import fila
        posts = fila.metricas() if os.environ.get("BUFFER_KEY") else None
    except Exception as e:  # noqa: BLE001
        log.append(f"métricas do Buffer: falha ({str(e)[:120]})")
        posts = None
    if posts is None:
        arq = RAIZ / "dados" / "diag" / "metricas.json"
        posts = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else []
        log.append("métricas: cópia salva em dados/diag/metricas.json")
    limite = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    out = []
    for p in posts:
        if (p.get("sentAt") or "") < limite:
            continue
        m = {x["name"]: x["value"] for x in p.get("metrics") or []}
        out.append({"enviado": p.get("sentAt"), "manchete": (p.get("text") or "").split("\n")[0][:140],
                    "link_x": p.get("externalLink"), "impressoes": m.get("Impressions"), "reacoes": m.get("Reactions"),
                    "comentarios": m.get("Comments"), "reposts": m.get("Reposts"), "cliques": m.get("Clicks"),
                    "metricas_em": p.get("metricsUpdatedAt")})
    out.sort(key=lambda x: x["enviado"] or "", reverse=True)
    out = out[:10]  # resumo enxuto: cada KB lido gasta pool do Grok
    if out and not any(x["impressoes"] for x in out):
        log.append("AVISO: impressões zeradas em todos os posts. O Buffer só lê as métricas logo após o envio; "
                   "não tire conclusão daqui. Use o que for público no X.")
    return out


def destaques(fatos):
    corte = (date.today() - timedelta(days=10)).isoformat()
    novos = [f for f in fatos if f["tipo"].startswith("contrato_") and acervo._iso(f["data"]) >= corte]
    novos.sort(key=lambda f: -(f["numeros"].get("por_morador") or 0))

    def top(tipo, n, situacao=None):
        xs = [f for f in fatos if f["tipo"] == tipo and (situacao is None or f["situacao"] == situacao)]
        return sorted(xs, key=lambda f: -(f["valor"] or 0))[:n]
    resumo = lambda f: {k: f[k] for k in ("id", "valor_txt", "situacao", "partido")} | {"texto": f["texto"][:110]}  # noqa: E731
    return {"contratos_recentes_por_morador": [resumo(f) for f in novos[:5]],
            "emendas_maiores_autores": [resumo(f) for f in top("emenda_autor", 3, "pago")],
            "cota_maiores_notas": [resumo(f) for f in top("cota_nota", 2)]}


def gerar():
    agora = datetime.now(BRT)
    ano = str(agora.year)
    log = []
    pop = pontos.Populacao(RAIZ / "dados" / "populacao.json")
    pref = prefeitos.carregar()
    log.append(f"prefeitos (TSE 2024): {len(pref)} municípios")
    cadastro = emendas.parlamentares()
    fatos = fatos_contratos(pop, pref)
    log.append(f"contratos (acervo PNCP): {len(fatos)}")
    try:
        linhas = emendas_portal.baixar()
        fe = fatos_emendas(linhas, cadastro, ano)
        fatos += fe
        log.append(f"emendas {ano}: {len(fe)} fatos")
    except Exception as e:  # noqa: BLE001
        log.append(f"emendas: indisponível ({str(e)[:120]})")
    fatos += fatos_cota(ano, cadastro, log)
    cods = {f.get("cod_ibge") for f in fatos} | set(json.loads((RAIZ / "dados" / "municipios.json").read_text()).keys())
    for f in fatos:  # municípios das emendas também ganham indicadores
        if f.get("municipio") and f.get("uf") and not f.get("cod_ibge"):
            f["cod_ibge"] = pop.cod(f)
            cods.add(f["cod_ibge"])
    muni_cache = json.loads((RAIZ / "dados" / "municipios.json").read_text(encoding="utf-8"))
    fatos += fatos_municipios(cods, pop, homicidios.Homicidios(pop.por_cod), muni_cache, pref)
    ids = [f["id"] for f in fatos]
    assert len(ids) == len(set(ids)), "id de fato repetido"

    PASTA.mkdir(parents=True, exist_ok=True)
    base = {"gerado_em": agora.isoformat(timespec="minutes"), "qtd": len(fatos), "fatos": fatos}
    (PASTA / "fatos.json").write_text(json.dumps(base, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    hoje = {
        "gerado_em": agora.isoformat(timespec="minutes"),
        "como_usar": {
            "base_de_fatos": BASE_URL,
            "resumo_do_dia": RAW + "hoje.json",
            "preparar": "git clone https://github.com/joaonave/gasto-publico && cd gasto-publico && pip install requests "
                        "(depois, todo dia: git pull)",
            "buscar_fatos": "python -m robo.buscar \"cidade ou parlamentar\" (não abra o fatos.json: gasta pool)",
            "posts_do_canal": "python -m robo.verificar posts.json --modo post --historico ../historico.jsonl --registrar --publicar",
            "respostas": "python -m robo.verificar respostas.json --historico ../historico.jsonl --registrar (não publica)",
            "formato_json": [{"alvo": "link do post/pauta no X", "texto": "texto", "fatos": ["id do fato"]}],
            "divisao": "O código coleta, calcula, verifica e agenda no Buffer. O Grok lê o X, acha as pautas, "
                       "escreve os posts do canal (publicados pelo verificador) e as respostas (entregues ao João).",
        },
        "regras": REGRAS,
        "desempenho_7_dias": desempenho(log),
        "destaques": destaques(fatos),
        "log": log,
    }
    txt = json.dumps(hoje, ensure_ascii=False, indent=1)
    (PASTA / "hoje.json").write_text(txt, encoding="utf-8")
    (PASTA / f"{agora:%Y%m%d}.json").write_text(txt, encoding="utf-8")
    print("\n".join(log))
    print(f"fatos: {len(fatos)} -> saida/grok/fatos.json")


if __name__ == "__main__":
    gerar()

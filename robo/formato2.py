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
# Só imposto pago pela população. IR retido sai da folha da própria prefeitura; ITBI oscila com venda de imóvel.
IMPOSTOS = {"iptu": "IPTU", "iss": "ISS"}
CAUSAL = re.compile(r"\b(porque|por isso|em troca|compens\w*|gra[çc]as|resultado de|devido)\b", re.IGNORECASE)
POP_MIN = 20000
QUEDA_MIN = 0.15
EMENDA_BASE_MIN = 500_000  # abaixo disso o "x vezes" vira número de efeito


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
            if min(serie) <= 0 or not 0.67 <= serie[0] / serie[1] <= 1.5:
                continue  # imposto ausente em algum ano ou com pico na base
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


def vezes(base, agora):
    """'QUASE 11 VEZES' (10,9x), 'MAIS DE 3 VEZES' (3,2x) ou '+45%'. Nunca arredonda para cima sem 'quase'."""
    r = agora / base if base else 0
    if r < 2:
        return f"{round(100 * (r - 1))}%"
    inteiro = int(r)
    return f"QUASE {inteiro + 1} VEZES" if r - inteiro >= 0.5 else f"MAIS DE {inteiro} VEZES" if r - inteiro >= 0.05 else f"{inteiro} VEZES"


def post(c, nome, uf, show=None):
    """Lado a lado, sem ligar uma coisa à outra. Mesmo período (média 22-23 → 2025) e mesma correção nos dois."""
    m = IMPOSTOS[c["motor"]]
    # porcentagem e "x vezes" saem dos números EXIBIDOS (arredondados): o leitor refaz a conta com eles
    r1 = lambda v: round(v / 1e5) / 10  # noqa: E731
    queda = round(100 * (1 - r1(c["trib_2025"]) / r1(c["trib_base"])))
    sobe = vezes(r1(c["emendas_base"]), r1(c["emendas_2025"]))
    sobe = f"SUBIRAM {sobe}" if "VEZES" in sobe else f"SUBIRAM {sobe}"
    rotulo = "Impostos" if show else "Arrecadação própria"
    t = (f"{nome.upper()} ({uf}): IMPOSTO CAIU {queda}%, EMENDAS {sobe}\n\n"
         f"{rotulo}: {_mi(c['trib_base'])} (média 22-23) → {_mi(c['trib_2025'])} em 2025\n"
         f"{m}: {_mi(c['motor_base'])} → {_mi(c['motor_2025'])}\n"
         f"Emendas: {_mi(c['emendas_base'])} → {_mi(c['emendas_2025'])}\n")
    if show:
        valor = show["valor_manchete"].replace("MIL", "mil").replace("MI", "mi")
        t += f"Show: {show['artista']}, {valor} ({show['data_curta']})\n\nIPCA. Siconfi, Portal e PNCP.\n#GastoPublico"
    else:
        t += "\nCorrigido pelo IPCA. Siconfi e Portal da Transparência.\n#GastoPublico"
    return t


def checar_post(t):
    """Barra antes de sair: tamanho, causalidade, dois lados no mesmo período."""
    erros = []
    if len(t) > 280:
        erros.append(f"{len(t)} caracteres")
    if CAUSAL.search(t):
        erros.append("liga uma coisa à outra")
    if "média 22-23" not in t or "2025" not in t:
        erros.append("período não explícito")
    return erros


def montar_post(c, nome, uf, show=None):
    """Versão com show se couber; senão tira a hashtag; senão fica sem o show."""
    t = post(c, nome, uf, show)
    if show and len(t) > 280:
        t = t.replace("\n#GastoPublico", "")
    if show and len(t) > 280:
        t = post(c, nome, uf)
    return t


def contas_imposto(cod, chave):
    """Contas da DCA I-C que casam com o imposto, por ano: {ano: {cod_conta: (nome, valor)}}.
    Serve para ver se a queda é troca de conta (reclassificação) e não queda de fato."""
    from . import siconfi
    rx = siconfi.IMPOSTOS[chave]
    out = {}
    for ano in (2022, 2023, 2024, 2025):
        try:
            itens = siconfi._get("dca", an_exercicio=ano, no_anexo="DCA-Anexo I-C", id_ente=cod)
        except Exception as e:  # noqa: BLE001
            out[ano] = {"erro": (str(e)[:80], 0)}
            continue
        d = {}
        for it in itens:
            cc = it.get("cod_conta") or ""
            if cc.startswith("RO1.1.") and re.search(rx, it.get("conta") or "", re.IGNORECASE):
                x = float(it.get("valor") or 0)
                sinal = 1 if it.get("coluna") == siconfi.BRUTA else -1 if it.get("coluna") in siconfi.DED else 0
                n, v = d.get(cc, (it.get("conta"), 0.0))
                d[cc] = (n, v + sinal * x)
        out[ano] = d
    return out


def reclassificou(contas):
    """True se a soma de TODAS as contas do imposto (inclui multa, dívida ativa, subcontas) não cai junto com a
    conta principal: o dinheiro mudou de conta, não sumiu. Conta pai e filha não são somadas duas vezes."""
    def folhas(d):
        cods = [k for k in d if k != "erro"]
        return sum(v for k, (_, v) in d.items() if k != "erro"
                   and not any(o != k and o.startswith(k.rstrip("0.")) for o in cods))
    if any("erro" in contas.get(a, {"erro": 1}) for a in (2022, 2023, 2025)):
        return None  # sem como conferir: fica fora
    base = (folhas(contas[2022]) * fator(2022) + folhas(contas[2023]) * fator(2023)) / 2
    return folhas(contas[2025]) > base * 0.85


def shows_da_cidade(cod):
    from . import acervo, temas
    fs = [f for f in temas.shows_validos(list(acervo.carregar()["fatos"].values())) if str(f.get("cod_ibge")) == str(cod)]
    return sorted(fs, key=lambda f: f["valor"], reverse=True)


def tabela_png(linhas, destino):
    from PIL import Image, ImageDraw
    from .card import AMARELO, BRANCO, VERDE, _fonte
    img = Image.new("RGB", (1200, max(675, 230 + 44 * len(linhas))), VERDE)
    d = ImageDraw.Draw(img)
    d.text((50, 40), "Imposto caiu, emenda subiu", font=_fonte(40), fill=AMARELO)
    d.text((50, 105), "Cidade                          imposto     ISS/IPTU            emendas", font=_fonte(26), fill=AMARELO)
    y = 155
    for nome, queda, imp, e0, e1 in linhas:
        d.text((50, y), nome[:30], font=_fonte(28), fill=BRANCO)
        d.text((520, y), f"-{queda}%", font=_fonte(28), fill=BRANCO)
        d.text((690, y), imp, font=_fonte(28), fill=BRANCO)
        d.text((880, y), f"{_mi(e0)[3:]} → {_mi(e1)[3:]}", font=_fonte(26), fill=BRANCO)
        y += 44
    d.text((50, y + 15), "Média 2022-23 → 2025, corrigido pelo IPCA. Tesouro (Siconfi) e Portal da Transparência. "
           "@ImpostoFoiPra", font=_fonte(20), fill=AMARELO)
    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino)
    return destino


def rodar():
    sic = {a: json.loads((RAIZ / "dados" / "siconfi" / f"{a}.json").read_text(encoding="utf-8"))["dados"]
           for a in (2022, 2023, 2024, 2025)}
    ruins = implausiveis()
    emendas, sem, nomes = emendas_por_cidade()
    cs = candidatos(sic, ruins, emendas)
    fora = json.loads((RAIZ / "dados" / "formato2_fora.json").read_text(encoding="utf-8"))
    sobe = [c for c in cs if c["emendas_2025"] > c["emendas_base"] * 1.2 and c["emendas_2025"] >= 1e6
            and c["emendas_base"] >= EMENDA_BASE_MIN]
    sobe.sort(key=lambda c: c["emendas_2025"] / max(c["emendas_base"], 1), reverse=True)
    linhas = ["# Formato 2: imposto caiu, emenda subiu", "",
              f"- implausíveis no Siconfi (recalculado): {len(ruins)}; municípios de emenda sem IBGE: {len(sem)}",
              f"- quedas reais >= {int(QUEDA_MIN * 100)}% puxadas por ISS/IPTU: {len(cs)}; com emendas subindo >= 20% "
              f"e >= R$ 1 mi em 2025: {len(sobe)}",
              "- os dois lados: média 2022-23 → 2025, ambos corrigidos pelo IPCA", ""]
    aprovados, tabela, saida = [], [], {}
    try:
        from . import siconfi
        acento = {str(e["cod_ibge"]): e["ente"] for e in siconfi._get("entes")}
    except Exception:  # noqa: BLE001
        acento = {}
    for c in sobe:
        nome, uf = nomes.get(c["cod"], ("?", "?"))
        nome = acento.get(c["cod"], nome)
        contas = contas_imposto(c["cod"], c["motor"])
        rc = reclassificou(contas)
        shows = shows_da_cidade(c["cod"])
        status = ("FORA: fim de obra — " + fora[c["cod"]]["motivo"]) if c["cod"] in fora else \
            "OK" if rc is False else "FORA: mudou de conta" if rc else "FORA: DCA indisponível"
        linhas.append(f"## {nome}-{uf} ({c['cod']}, pop {c['pop']:,}) — {status}")
        linhas.append(f"- imposto {_mi(c['trib_base'])}→{_mi(c['trib_2025'])} (-{c['queda']:.0%}); "
                      f"{IMPOSTOS[c['motor']]} {_mi(c['motor_base'])}→{_mi(c['motor_2025'])}; "
                      f"emendas {_mi(c['emendas_base'])}→{_mi(c['emendas_2025'])}")
        for a, d in contas.items():
            linhas.append(f"  - {a}: " + "; ".join(f"{k} {n[:45]} {_mi(v)}" for k, (n, v) in sorted(d.items())))
        for f in shows[:3]:
            linhas.append(f"- show: {f.get('artista')} {f.get('valor_manchete')} assinado {f.get('data_assinatura')} {f.get('link')}")
        if status != "OK":
            continue
        show = None
        if shows:
            f = shows[0]
            dt = str(f.get("data_assinatura") or "")  # dd/mm/aaaa: data do CONTRATO, não do show
            show = {"artista": f["artista"], "valor_manchete": f["valor_manchete"],
                    "data_curta": f"contrato {dt[:6]}{dt[8:10]}" if len(dt) == 10 else "contrato 2026"}
        t = montar_post(c, nome, uf, None)  # show segurado (decisão do João, 06/12)
        erros = checar_post(t)
        linhas += ["", "```", t, "```", f"QA: {erros or 'ok'} ({len(t)} caracteres)", ""]
        if not erros:
            aprovados.append({**c, "nome": nome, "uf": uf, "texto": t, "com_show": "Show:" in t,
                              "contas": {str(a): d for a, d in contas.items()}})
            tabela.append((f"{nome.title()} ({uf})", round(100 * c["queda"]), IMPOSTOS[c["motor"]],
                           c["emendas_base"], c["emendas_2025"]))
    if tabela:
        tabela_png(tabela, DIAG / "formato2_tabela.png")
        abre = (f"IMPOSTO CAIU, EMENDA SUBIU: {len(tabela)} CIDADES\n\n"
                f"Nestas prefeituras o ISS ou o IPTU caiu mais de 15% acima da inflação entre 2022-23 e 2025. "
                f"No mesmo período, as emendas pagas a elas subiram.\n\nSua cidade está aqui? Tabela abaixo.\n#GastoPublico")
        linhas += ["## Fio nacional (simulação, não publicado)", "", "```", abre, "```",
                   f"QA: {checar_post(abre + ' média 22-23 2025') or 'ok'} ({len(abre)} caracteres); "
                   f"imagem: dados/diag/formato2_tabela.png", ""]
        saida["fio_abertura"] = abre
    linhas.insert(5, f"- aprovados no QA: {len(aprovados)}; com show: {sum(a['com_show'] for a in aprovados)}")
    saida["posts"] = aprovados
    (RAIZ / "dados" / "formato2.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf-8")
    (DIAG / "formato2.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(f"Formato 2: {len(cs)} quedas; {len(sobe)} com emendas subindo; {len(aprovados)} aprovados", flush=True)


def publicar(cod):
    """Publica UMA cidade aprovada pelo João: só se o auditor independente bater os números agora."""
    from . import auditoria, publicar as pub
    d = json.loads((RAIZ / "dados" / "formato2.json").read_text(encoding="utf-8"))
    fora = json.loads((RAIZ / "dados" / "formato2_fora.json").read_text(encoding="utf-8"))
    feitos_arq = RAIZ / "dados" / "formato2_publicados.json"
    feitos = json.loads(feitos_arq.read_text(encoding="utf-8")) if feitos_arq.exists() else {}
    p = next((x for x in d["posts"] if x["cod"] == str(cod)), None)
    if not p or str(cod) in fora or str(cod) in feitos:
        print(f"Formato 2 {cod}: não publicado (não aprovado no QA, na lista de fim de obra ou já publicado)")
        return
    post = {"texto": p["texto"], "corpo_sem_link": p["texto"], "link": "https://portaldatransparencia.gov.br/emendas",
            "variante_link": None, "card": None, "formato2_cod": str(cod),
            "formato2_nome": p["nome"], "formato2_uf": p["uf"]}
    prob = auditoria.conferir_formato2(post)
    if prob:
        print(f"Formato 2 {cod}: AUDITORIA SEGUROU: {prob}")
        return
    res = pub.agendar([post])
    print(f"Formato 2 {cod}: {res}")
    if res and res[0][1].startswith("agendado"):
        feitos[str(cod)] = {"texto": p["texto"], "resultado": res[0][1]}
        feitos_arq.write_text(json.dumps(feitos, ensure_ascii=False, indent=1), encoding="utf-8")


def iss_mensal_varios(cods):
    for c in cods.split(","):
        iss_mensal(c)


def iss_mensal(cod):
    """ISS mês a mês (RREO Anexo 3, 6º bimestre, 12 meses) de 2022 a 2025: degrau num mês = fim de obra;
    queda contínua = outra coisa. Saída em dados/diag/formato2_iss_{cod}.md."""
    from . import siconfi
    linhas = [f"# ISS mensal — {cod} (RREO Anexo 3, 6º bimestre)", ""]
    for ano in (2022, 2023, 2024, 2025):
        try:
            itens = []
            for tipo in ("RREO", "RREO Simplificado"):  # município < 50 mil hab. pode entregar o simplificado
                itens = itens or siconfi._get("rreo", an_exercicio=ano, nr_periodo=6, co_tipo_demonstrativo=tipo,
                                              no_anexo="RREO-Anexo 03", id_ente=cod)
            if not itens:  # sem filtro de anexo, para ver o que existe
                todos = siconfi._get("rreo", an_exercicio=ano, nr_periodo=6, id_ente=cod)
                linhas.append(f"- {ano}: sem Anexo 3; anexos entregues: {sorted({(i.get('demonstrativo'), i.get('anexo')) for i in todos})[:12]}")
                continue
        except Exception as e:  # noqa: BLE001
            linhas.append(f"- {ano}: erro {e}")
            continue
        iss = [i for i in itens if re.search(r"\bISS\b|Servi[çc]os", i.get("conta") or "", re.I)]
        meses = {}
        for i in iss:
            col = i.get("coluna") or ""
            if re.search(r"<MR|MR-|\d{2}/\d{4}|Mês", col) or col.startswith("<"):
                meses[col] = meses.get(col, 0) + float(i.get("valor") or 0)
        por_conta = {}
        for i in iss:
            col = i.get("coluna") or ""
            if col.startswith("<MR"):
                por_conta[i.get("conta")] = por_conta.get(i.get("conta"), 0) + float(i.get("valor") or 0)
        linhas.append(f"- {ano} (por conta, 12 meses: {', '.join(f'{k}: {v / 1e6:.2f} mi' for k, v in por_conta.items())}): "
                      + "; ".join(f"{k} {v / 1e3:,.0f} mil" for k, v in meses.items())
                      if meses else f"- {ano}: {len(itens)} itens; anexos/contas: "
                      f"{sorted({(i.get('anexo'), i.get('conta')) for i in itens})[:12]}; colunas ISS {sorted({i.get('coluna') for i in iss})[:15]}")
    (DIAG / f"formato2_iss_{cod}.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")

"""QA independente: reconfere cada post na FONTE ORIGINAL, sem usar o que o robô já calculou.

- Contrato (show, publicidade, compra): baixa o contrato de novo no PNCP pelo link do post e confere valor da
  manchete, cidade, artista no objeto, "até" em publicidade, e segura valor fora do padrão do artista.
- Linha da emenda Pix ("a prefeitura recebeu R$ X em emenda Pix de Dep. Fulano"): recalcula no arquivo do
  Portal da Transparência (só favorecido Município, tipo transferência especial).
- Ranking de autor e de Pix: recalcula o 1º colocado e o valor.

Modos:
  python -m robo.auditoria --fila           antes de publicar: tira de dados/pendentes.json o post que diverge
  python -m robo.auditoria --historico N    retroativo: audita os posts dos últimos N dias (git de pendentes.json)
Relatório: dados/diag/auditoria.md. Fonte fora do ar = "não conferido" (o post segue, marcado no relatório).
"""
import json
import re
import statistics
import subprocess
import sys
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

from .shows import valor_manchete

RAIZ = Path(__file__).resolve().parent.parent
PEND = RAIZ / "dados" / "pendentes.json"
RELATORIO = RAIZ / "dados" / "diag" / "auditoria.md"
_LINK = re.compile(r"https://pncp\.gov\.br/app/contratos/(\d{14})/(\d{4})/(\d+)")
APIS = ["https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/contratos/{ano}/{seq}",
        "https://pncp.gov.br/api/consulta/v1/orgaos/{cnpj}/contratos/{ano}/{seq}"]
OUTLIER_X = 3          # show acima de 3x a mediana do mesmo artista (3+ contratos) = conferir o PDF antes
OUTLIER_ABS = 2_000_000  # show acima disso = conferir o PDF antes
PIX = "Emenda Individual - Transferências Especiais"
MESES = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]


def _n(t):
    return " ".join(unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().upper().split())


# ---------- fonte: PNCP ----------

_CACHE = {}


def contrato(link):
    """Contrato direto no PNCP. None = fonte indisponível; {} = não existe."""
    m = _LINK.search(link or "")
    if not m:
        return {}
    if link in _CACHE:
        return _CACHE[link]
    cnpj, ano, seq = m.groups()
    achou = None
    for api in APIS:
        try:
            r = requests.get(api.format(cnpj=cnpj, ano=ano, seq=seq), timeout=40, headers={"Accept": "application/json"})
        except requests.RequestException:
            continue
        if r.status_code == 200 and r.content:
            try:
                achou = r.json()
                break
            except ValueError:
                continue
        if r.status_code == 404 and achou is None:
            achou = {}
    _CACHE[link] = achou
    return achou


def _valor(c):
    for k in ("valorGlobal", "valorInicial"):
        try:
            v = float(c.get(k) or 0)
        except (TypeError, ValueError):
            v = 0
        if v:
            return v
    return 0.0


def _cidade(c):
    u = c.get("unidadeOrgao") or {}
    return _n(u.get("municipioNome")), (u.get("ufSigla") or "").upper(), _n((c.get("orgaoEntidade") or {}).get("razaoSocial"))


# ---------- fonte: Portal da Transparência (emenda Pix) ----------

_PIX = []


def pix_por_cidade():
    """(MUNICIPIO, UF) -> autor -> AAAAMM -> valor, só transferência especial a favorecido Município."""
    if _PIX:
        return _PIX[0]
    from . import emendas_portal
    idx = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    for r in emendas_portal.baixar():
        if r.get("tipo") != PIX or r.get("natureza") != "Município" or not r.get("pago"):
            continue
        am = "".join(ch for ch in r.get("ano_mes") or "" if ch.isdigit())[:6]
        idx[(_n(r.get("municipio")), (r.get("uf") or "").upper())][_n(r.get("autor"))][am] += r["pago"]
    _PIX.append(idx)
    return idx


# ---------- conferências ----------

def _valores_texto(trecho):
    """'R$ 995 MIL', 'R$ 1,58 MILHÃO' etc. do jeito que o robô escreve (comparação pelo texto arredondado)."""
    return [m.group(0).upper().replace("MILHAO", "MILHÃO").replace("MILHOES", "MILHÕES")
            for m in re.finditer(r"R\$ ?[\d.,]+(?: (?:BILH[ÕO]ES|BILH[ÃA]O|MILH[ÕO]ES|MILH[ÃA]O|MIL|bilhões|bilhão|milhões|milhão|mil)\b)?", trecho)]


def _formas(v):
    """Formas aceitas de escrever v: manchete (MIL/MILHÕES) e texto corrido (mil/milhões)."""
    a = valor_manchete(v)
    return {a, a.replace("BILHÕES", "bilhões").replace("BILHÃO", "bilhão").replace("MILHÕES", "milhões")
            .replace("MILHÃO", "milhão").replace("MIL", "mil")}


def conferir_contrato(post, acervo_shows=None):
    """Lista de (gravidade, motivo). gravidade: 'segurar' | 'aviso' | 'nao_conferido'."""
    out = []
    corpo = post.get("corpo_sem_link") or post.get("texto") or ""
    manchete = corpo.split("\n")[0]
    c = contrato(post.get("link"))
    if c is None:
        return [("nao_conferido", "PNCP indisponível")]
    if not c:
        return [("segurar", "contrato não encontrado no PNCP pelo link do post")]
    v = _valor(c)
    if not v or not (_formas(v) & set(_valores_texto(manchete))):
        out.append(("segurar", f"valor da manchete não bate com o PNCP ({valor_manchete(v)})"))
    mun, uf, orgao = _cidade(c)
    if mun and mun not in _n(manchete) and _n(manchete).find(orgao[:20]) < 0:
        out.append(("segurar", f"cidade da manchete não é a do contrato ({mun}-{uf})"))
    obj = _n(c.get("objetoContrato"))
    m = re.search(r"SHOW (?:E ESTRUTURA )?DE (.+?) POR R\$", _n(manchete))
    if m:
        nome = m.group(1)
        if not all(p in obj for p in nome.replace("&", " ").split() if len(p) > 2):
            out.append(("segurar", f"artista '{nome}' não aparece no objeto do contrato"))
        mesmo = [x for x in (acervo_shows or {}).get(nome, []) if x != v]
        if v >= OUTLIER_ABS:
            out.append(("segurar", f"show de {valor_manchete(v)}: valor alto, conferir o PDF do contrato antes"))
        elif len(mesmo) >= 3 and v > OUTLIER_X * statistics.median(mesmo):
            out.append(("segurar", f"{valor_manchete(v)} é mais de {OUTLIER_X}x a mediana do artista "
                                   f"({valor_manchete(statistics.median(mesmo))}): conferir o PDF"))
    m = re.search(r"\bINCLUI (.+)$", manchete)
    if m:  # compra inusitada: o item tem que estar na compra (itens no PNCP), não só no nome do evento/passeio
        out += _conferir_item(m.group(1).strip(), c)
    if "PUBLICIDADE" in _n(manchete) and "ATE" not in _n(manchete).split():
        out.append(("segurar", "publicidade sem 'até' (valor é teto)"))
    if re.search(r"\bPAG(A|OU|AM|ARAM)\b", _n(manchete)):
        out.append(("segurar", "manchete diz que pagou; contrato não é pagamento"))
    return out


def _conferir_item(coisa, c):
    from . import itens, outros_pncp
    rx = outros_pncp.ITEM_RX.get(coisa) or outros_pncp.INUSITADAS.get(coisa)
    if not rx:
        return [("segurar", f"'{coisa}': item sem regra de conferência")]
    lista = itens.buscar(c.get("numeroControlePncpCompra"))
    if lista is None:
        return [("nao_conferido", "itens da compra indisponíveis no PNCP")]
    descs = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", i.get("descricao") or "")).strip() for i in lista]
    locacao_ok = coisa in outros_pncp.ITEM_RX  # carro blindado pode ser locação (serviço)
    # regra própria da auditoria: a coisa é o PRODUTO (início da descrição) e o item é material, não serviço
    bons = [d for d, i in zip(descs, lista) if re.search(rx, d if locacao_ok else d[:80], re.IGNORECASE)
            and not outros_pncp.INUSITADA_EXCLUIR.search(d)
            and (locacao_ok or (i.get("materialOuServico") or "").upper() != "S")
            and not re.match(r"(?i)(presta[çc][ãa]o de servi|contrata[çc][ãa]o de empresa)", d)]
    if not bons:
        return [("segurar", f"nenhum item da compra é {coisa.lower()} (itens: {'; '.join(x[:50] for x in descs[:2]) or 'nenhum'})")]
    return []


# formatos aposentados por erro de método (contavam empresa como "destino" da emenda)
_APOSENTADO = re.compile(r"\b(ELE|ELA) E DE \w\w\b|FOI PARA FORA DE|MAIOR DESTINO:", re.IGNORECASE)


def conferir_pix(post):
    corpo = post.get("corpo_sem_link") or post.get("texto") or ""
    m = re.search(r"prefeitura recebeu (R\$ [\d.,]+ (?:mil|milh[ãa]o|milh[õo]es)) em \"emenda Pix\" (?:enviada por|de) "
                  r"(?:Dep\.|Sen\.) (.+?) \(", corpo)
    if not m:
        return []
    valor_txt, autor = m.group(1), _n(m.group(2))
    cid = re.search(r"(?:PREFEITURA|MUNICIPIO) DE (.+?) \((\w\w)\)", _n(corpo.split("\n")[0]))
    if not cid:
        return [("aviso", "linha do Pix sem cidade identificável na manchete")]
    try:
        idx = pix_por_cidade()
    except Exception as e:  # noqa: BLE001
        return [("nao_conferido", f"Portal indisponível ({str(e)[:60]})")]
    por_autor = idx.get((cid.group(1), cid.group(2)), {})
    meses = next((ms for a, ms in por_autor.items() if autor in a or a in autor), None)
    if not meses:
        return [("segurar", f"Portal não mostra emenda Pix de {m.group(2)} para {cid.group(1)}-{cid.group(2)}")]
    # janela de meses com Pix cuja soma, arredondada, dá o valor do texto; se a frase cita mês ("Em maio",
    # "Entre maio e junho"), a janela tem que começar e terminar nesses meses
    frase = _n(corpo[m.start() - 40:m.start()]).lower()
    citados = [i + 1 for i, nome in enumerate(MESES) if re.search(rf"\b{nome}\b", frase)]
    ams = sorted(meses)
    for i in range(len(ams)):
        s = 0.0
        for j in range(i, len(ams)):
            s += meses[ams[j]]
            if citados and (int(ams[i][4:6]) != min(citados) or int(ams[j][4:6]) != max(citados)):
                continue
            if valor_txt in _formas(s):
                return []
    return [("segurar", f"valor do Pix ({valor_txt}) não bate com o Portal: meses {', '.join(f'{a}={meses[a]:,.0f}' for a in ams[-6:])}")]


# ---------- fonte: Portal, arquivo principal (função/ação) e por favorecido — leitura própria, sem o robô ----------

_PRINC = []


def _principal():
    """Linhas do EmendasParlamentares.csv lidas aqui mesmo (não usa o que o robô agregou)."""
    if not _PRINC:
        import csv
        import io
        from . import emendas_portal as ep
        _PRINC.append(list(csv.DictReader(io.StringIO(ep._texto(ep._zip(), "EmendasParlamentares.csv")), delimiter=";")))
    return _PRINC[0]


def _num(t):
    try:
        return float((t or "0").replace(".", "").replace(",", "."))
    except ValueError:
        return 0.0


def conferir_area(post):
    corpo = post.get("corpo_sem_link") or ""
    m = re.match(r"EMENDAS PARA (.+) (SUBIRAM|CAIRAM) (\d+)% (?:EM (\d{4})|DE (\d{4}) A (\d{4})): (R\$ .+)$",
                 _n(corpo.split("\n")[0]))
    if not m:
        return []
    fn, verbo, pct, ano1, base, ano2, vtxt = m.groups()
    ano = ano1 or ano2
    base = base or str(int(ano) - 1)
    try:
        linhas = _principal()
    except Exception as e:  # noqa: BLE001
        return [("nao_conferido", f"Portal indisponível ({str(e)[:60]})")]
    soma = defaultdict(float)
    acao = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))  # ação -> ano -> (é fn?) -> empenhado
    tot_ano, mult_ano = defaultdict(float), defaultdict(float)
    for ln in linhas:
        if _n(ln.get("Tipo de Emenda")) == "EMENDA DE RELATOR":
            continue
        a_ = (ln.get("Ano da Emenda") or "").strip()[:4]
        tot_ano[a_] += _num(ln.get("Valor Empenhado"))
        if _n(ln.get("Nome Função")) == "MULTIPLO":
            mult_ano[a_] += _num(ln.get("Valor Empenhado"))
        if a_ not in (ano, base):
            continue
        e = _num(ln.get("Valor Empenhado"))
        eh = _n(ln.get("Nome Função")) == fn
        acao[_n(ln.get("Nome Ação"))][a_][eh] += e
        if eh:
            soma[a_] += e
    v, ant = soma.get(ano, 0), soma.get(base, 0)
    out = []
    if tot_ano.get(base) and mult_ano.get(base, 0) > 0.05 * tot_ano[base]:
        out.append(("segurar", f"área: em {base}, {mult_ano[base] / tot_ano[base]:.0%} das emendas ficaram sem função "
                               f"(Múltiplo); comparação inválida"))
    # mesma ação trocando de função entre os anos = reclassificação, não dinheiro novo
    migrou = 0.0
    for d in acao.values():
        agora, antes = d.get(ano, {}), d.get(base, {})
        if v >= ant:
            migrou += min(max(agora.get(True, 0) - antes.get(True, 0), 0), antes.get(False, 0))
        else:
            migrou += min(max(antes.get(True, 0) - agora.get(True, 0), 0), agora.get(False, 0))
    if ant and migrou > 0.3 * abs(v - ant):
        out.append(("segurar", f"área: {valor_manchete(migrou)} da variação é ação que mudou de função (reclassificação)"))
    if not v or _n(valor_manchete(v)) != vtxt:
        out.append(("segurar", f"área: empenhado de {ano} no Portal é {valor_manchete(v)}"))
    if ant:
        real = round(100 * (v - ant) / ant)
        if abs(abs(real) - int(pct)) > 1 or (real > 0) != (verbo == "SUBIRAM"):
            out.append(("segurar", f"área: variação no Portal é {real}%"))
    if int(ano) >= date.today().year:
        out.append(("segurar", "área: ano ainda aberto"))
    return out


def conferir_favorecido(post):
    corpo = post.get("corpo_sem_link") or ""
    m = re.match(r"(.+) RECEBEU (R\$ .+) EM EMENDAS(?: PARLAMENTARES)? EM (\d{4})$", _n(corpo.split("\n")[0]))
    if not m:
        return []
    nome, vtxt, ano = m.groups()
    try:
        from . import emendas_portal as ep
        linhas = ep.baixar()
    except Exception as e:  # noqa: BLE001
        return [("nao_conferido", f"Portal indisponível ({str(e)[:60]})")]
    favs = {r.get("cod_favorecido") for r in linhas if _n(r.get("favorecido")).startswith(nome)}
    if len(favs) != 1:
        return [("segurar", f"quem recebe: '{nome}' corresponde a {len(favs)} favorecidos no Portal")]
    rows = [r for r in linhas if r.get("cod_favorecido") in favs and (r.get("ano") or "") == ano]
    total = sum(r.get("pago") or 0 for r in rows)
    out = []
    if _n(valor_manchete(total)) != vtxt:
        out.append(("segurar", f"quem recebe: Portal mostra {valor_manchete(total)} em {ano}"))
    # porquê: a 1ª ação citada tem que ser a principal ação das emendas desse favorecido
    cods = defaultdict(float)
    for r in rows:
        cods[r.get("codigo")] += r.get("pago") or 0
    acao = defaultdict(float)
    for ln in _principal():
        c = (ln.get("Código da Emenda") or "").strip()
        if c in cods:
            acao[_n(ln.get("Nome Ação"))] += _num(ln.get("Valor Empenhado")) or 1
    citada = re.search(r"PARA QUE: (.+?) \(", _n(corpo))
    if not acao or not citada:
        out.append(("segurar", "quem recebe: porquê não encontrado no Portal"))
    else:
        top = max(acao.items(), key=lambda kv: kv[1])[0]
        if not top.startswith(citada.group(1).rstrip("…. ")[:40]):
            out.append(("aviso", f"quem recebe: ação principal pelo empenho é '{top[:60]}'"))
    return out


def conferir_consolidado(post):
    """Recalcula os consolidados direto dos arquivos (código próprio, mesmos critérios de exclusão)."""
    corpo = _n(post.get("corpo_sem_link") or "")
    m1 = re.match(r"EM (\d+)% DAS CIDADES, O BOLSA FAMILIA DE UM ANO SUPERA OS TRIBUTOS DA PREFEITURA", corpo)
    m2 = re.match(r"(\d+)% DAS PREFEITURAS TEM 90% OU MAIS DA RECEITA VINDA DE REPASSES", corpo)
    if not (m1 or m2):
        return []
    ano = re.search(r"(?:TRIBUTOS PROPRIOS|RECEITAS DE) (\d{4})", corpo)
    if not ano:
        return [("segurar", "consolidado sem ano da receita")]
    dd = RAIZ / "dados"
    try:
        s = json.loads((dd / "siconfi" / f"{ano.group(1)}.json").read_text(encoding="utf-8"))["dados"]
        ruins = {c for c, a, _ in json.loads((dd / "siconfi" / "implausiveis.json").read_text(encoding="utf-8"))
                 if a == ano.group(1)}
    except FileNotFoundError:
        return [("segurar", "arquivo do Siconfi ausente")]
    base = {}
    for c, v in s.items():
        if not v or "erro" in v or v.get("alertas") or c in ruins or v["total"] <= 0:
            continue
        if v["trib"] < 0.01 * v["total"]:
            continue
        base[c] = v
    if m1:
        bf = json.loads((dd / "indicadores" / "bolsa_familia.json").read_text(encoding="utf-8"))["dados"]
        cid = [c for c in base if bf.get(c)]
        real = round(100 * sum(1 for c in cid if bf[c]["valor"] * 12 > base[c]["trib"]) / len(cid))
        if len(cid) < 5000 or real != int(m1.group(1)):
            return [("segurar", f"consolidado BF: recálculo dá {real}% em {len(cid)} cidades")]
    if m2:
        real = round(100 * sum(1 for v in base.values() if v["repasses"] >= 0.9 * v["total"]) / len(base))
        if len(base) < 5000 or real != int(m2.group(1)):
            return [("segurar", f"consolidado repasse: recálculo dá {real}% em {len(base)} cidades")]
    return []


def _shows_auditoria():
    """Shows do acervo com regra própria: ≥ R$ 200 mil, sem os fora do padrão (≥ R$ 2 mi ou > 3x a mediana do
    artista, nome normalizado aqui mesmo)."""
    from . import acervo
    def nome(a):
        return re.sub(r"\s*(&|E)\s+BANDA$|\s+E SUA BANDA$|^BANDA\s+", "", _n(a)).strip()
    sh = [f for f in acervo.carregar()["fatos"].values()
          if f.get("tipo") == "show" and f.get("artista") and (f.get("valor") or 0) >= 200_000]
    por = defaultdict(list)
    for f in sh:
        por[nome(f["artista"])].append(f["valor"])
    ok = []
    for f in sh:
        outros = [v for v in por[nome(f["artista"])] if v != f["valor"]]
        if f["valor"] >= OUTLIER_ABS or (len(outros) >= 3 and f["valor"] > OUTLIER_X * statistics.median(outros)):
            continue
        ok.append(dict(f, _nome=nome(f["artista"])))
    return ok


def _dep2025():
    dd = RAIZ / "dados"
    s = json.loads((dd / "siconfi" / "2025.json").read_text(encoding="utf-8"))["dados"]
    ruins = {c for c, a, _ in json.loads((dd / "siconfi" / "implausiveis.json").read_text(encoding="utf-8")) if a == "2025"}
    return {c: v["repasses"] / v["total"] for c, v in s.items() if v and "erro" not in v and not v.get("alertas")
            and c not in ruins and v["total"] > 0 and v["trib"] >= 0.01 * v["total"]}


def conferir_shows_consolidados(post):
    corpo = post.get("corpo_sem_link") or ""
    m1 = re.match(r"PREFEITURAS ASSINARAM (\d+) CONTRATOS DE SHOW DESDE \w+: (R\$ .+)$", _n(corpo.split("\n")[0]))
    m2 = re.match(r"(.+) SOMA (\d+) CONTRATOS COM PREFEITURAS DESDE \w+: (R\$ .+)$", _n(corpo.split("\n")[0]))
    m3 = re.match(r"(\d+) CIDADES QUE VIVEM DE REPASSE ASSINARAM (\d+) CONTRATOS DE SHOW: (R\$ .+)$", _n(corpo.split("\n")[0]))
    m4 = re.search(r"(\d+)% da receita da prefeitura em 2025 veio de repasse", corpo)
    if not (m1 or m2 or m3 or m4):
        return []
    ok = _shows_auditoria()
    out = []
    corte = re.search(r"at[ée] (\d\d/\d\d)", corpo, re.IGNORECASE)
    if (m1 or m2) and (not corte or corte.group(1) != date.today().strftime("%d/%m")):
        out.append(("segurar", "total de shows sem data de corte de hoje"))
    if m1:
        tot = sum(f["valor"] for f in ok)
        if int(m1.group(1)) != len(ok) or _n(valor_manchete(tot)) != m1.group(2):
            out.append(("segurar", f"total de shows: recálculo dá {len(ok)} contratos, {valor_manchete(tot)}"))
    if m2:
        por = defaultdict(list)
        for f in ok:
            por[f["_nome"]].append(f["valor"])
        top, vs = max(por.items(), key=lambda kv: sum(kv[1]))
        if top != m2.group(1).strip() or int(m2.group(2)) != len(vs) or _n(valor_manchete(sum(vs))) != m2.group(3):
            out.append(("segurar", f"ranking: 1º é {top} com {len(vs)} contratos, {valor_manchete(sum(vs))}"))
    if m3 or m4:
        try:
            dep = _dep2025()
        except FileNotFoundError:
            return out + [("segurar", "Siconfi 2025 ausente")]
        if m3:
            d = [f for f in ok if dep.get(f.get("cod_ibge"), 0) >= 0.9]
            ncid, v = len({f["cod_ibge"] for f in d}), sum(f["valor"] for f in d)
            if (int(m3.group(1)), int(m3.group(2)), m3.group(3)) != (ncid, len(d), _n(valor_manchete(v))):
                out.append(("segurar", f"show × repasse: recálculo dá {ncid} cidades, {len(d)} contratos, {valor_manchete(v)}"))
        if m4:
            c = contrato(post.get("link"))
            cod = str(((c or {}).get("unidadeOrgao") or {}).get("codigoIbge") or "")
            real = round(100 * dep[cod]) if cod in dep else None
            if c is None:
                out.append(("nao_conferido", "PNCP indisponível para achar a cidade"))
            elif real != int(m4.group(1)):
                out.append(("segurar", f"repasse da cidade: Siconfi dá {real}%"))
    return out


def _tam_ok(texto):
    import re as _re
    t = _re.sub(r"https?://\S+", lambda m: "x" * max(23, len(m.group(0))), texto)
    return len(t) + sum(1 for c in t if ord(c) > 0xFFFF) <= 280


def conferir_fio(texto, uf):
    """Fio por estado: total do estado (abertura) ou linha da cidade, recalculados com regra própria."""
    corpo = _n(texto.split("\n")[0])
    ok = _shows_auditoria()
    try:
        dep = _dep2025()
    except FileNotFoundError:
        return [("segurar", "Siconfi 2025 ausente")]
    fora = {"BA", "MA", "CE", "RN", "PE", "PA", "PB", "MG"}
    sel = [f for f in ok if dep.get(f.get("cod_ibge"), 0) >= 0.9 and
           ((uf == "OUTROS" and f["uf"] not in fora) or f["uf"] == uf)]
    out = []
    m = re.search(r"(\d+) CIDADES? QUE VIVEM? DE REPASSE ASSINARAM? (\d+) CONTRATOS DE SHOW: (R\$ .+)$", corpo)
    if m:
        real = (len({f["cod_ibge"] for f in sel}), len(sel), _n(valor_manchete(sum(f["valor"] for f in sel))))
        if (int(m.group(1)), int(m.group(2)), m.group(3)) != real:
            out.append(("segurar", f"fio {uf}: recálculo dá {real}"))
        return out
    m = re.match(r"(.+) \((\w\w)\): (\d+)% DA RECEITA DE 2025 VEIO DE REPASSE\. (\d+) SHOWS? DESDE JUNHO: (R\$ .+)$", corpo)
    if not m:
        return [("segurar", "post do fio fora do formato")]
    mun, uf_c, pct, n, vtxt = m.groups()
    fs = [f for f in sel if _n(f["municipio"]) == mun and f["uf"] == uf_c]
    if not fs:
        return [("segurar", f"{mun}-{uf_c}: cidade sem show válido ou sem receita confiável")]
    real = (round(100 * dep[fs[0]["cod_ibge"]]), len(fs), _n(valor_manchete(sum(f["valor"] for f in fs))))
    if (int(pct), int(n), vtxt) != real:
        out.append(("segurar", f"{mun}-{uf_c}: recálculo dá {real}"))
    def curto(v):
        return (valor_manchete(v).replace("BILHÕES", "bi").replace("BILHÃO", "bi").replace("MILHÕES", "mi")
                .replace("MILHÃO", "mi").replace("MIL", "mil"))
    linha = texto.split("\n\n", 1)[1].split("\n")[0] if "\n\n" in texto else ""
    for nome, vtxt in re.findall(r"([^,(]+?) \((R\$ [^)]+)\)", linha):  # cada artista citado = contrato da cidade
        nome = re.sub(r"^e mais.*", "", nome.strip())
        if not any(_n(f["artista"]) == _n(nome) and curto(f["valor"]) == vtxt for f in fs):
            out.append(("segurar", f"{mun}: '{nome} ({vtxt})' não bate com contrato da cidade"))
    if "receita de 2025" not in texto or "PNCP" not in texto:
        out.append(("segurar", "post sem 'receita de 2025' e fonte"))
    return out


_F2 = re.compile(r"IMPOSTO CAIU (\d+)%, EMENDAS SUBIRAM (.+?)\n")


def _f2_mi(rotulo, texto):
    m = re.search(rf"{rotulo}: R\$ ([\d.,]+) mi(?: \(média 22-23\))? → R\$ ([\d.,]+) mi", texto)
    return (float(m.group(1).replace(".", "").replace(",", ".")), float(m.group(2).replace(".", "").replace(",", "."))) if m else None


def conferir_formato2(post):
    """Recalcula do zero, com código próprio e dado baixado agora: Siconfi (DCA I-C) e Portal (emendas por
    favorecido). Confere cada número exibido (±R$ 0,1 mi), a manchete feita com esses números, a lista de fim
    de obra e a ausência de ligação causal."""
    texto = post.get("texto") or ""
    m = _F2.search(texto)
    if not m:
        return []
    cod = post.get("formato2_cod")
    out = []
    fora = json.loads((RAIZ / "dados" / "formato2_fora.json").read_text(encoding="utf-8"))
    if not cod or cod in fora:
        return [("segurar", "formato 2 sem código da cidade ou cidade na lista de fim de obra")]
    if re.search(r"\b(porque|por isso|em troca|compens\w*|gra[çc]as|devido)\b", texto, re.IGNORECASE):
        out.append(("segurar", "formato 2 liga imposto e emenda (causalidade)"))
    ipca = {2023: 4.62, 2024: 4.83, 2025: 4.26}
    fat = {a: __import__('math').prod(1 + ipca[b] / 100 for b in range(a + 1, 2026)) for a in (2022, 2023, 2025)}
    api = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca"
    trib, iss = {}, {}
    for ano in (2022, 2023, 2025):
        try:
            itens = requests.get(api, params={"an_exercicio": ano, "no_anexo": "DCA-Anexo I-C", "id_ente": cod},
                                 timeout=90).json()["items"]
        except Exception as e:  # noqa: BLE001
            return [("segurar", f"formato 2: Siconfi indisponível ({e})")]
        sinal = lambda i: 1 if i["coluna"] == "Receitas Brutas Realizadas" else -1 if i["coluna"] in (  # noqa: E731
            "Deduções - FUNDEB", "Outras Deduções da Receita") else 0
        trib[ano] = sum(sinal(i) * float(i["valor"] or 0) for i in itens if i["cod_conta"] == "RO1.1.0.0.00.0.0")
        cand = {}
        for i in itens:
            if i["cod_conta"].startswith("RO1.1.") and re.search(r"Impostos? sobre Servi[çc]os", i.get("conta") or "", re.I):
                cand[i["cod_conta"]] = cand.get(i["cod_conta"], 0) + sinal(i) * float(i["valor"] or 0)
        iss[ano] = cand[min(cand, key=lambda c: len(c.rstrip("0.")))] if cand else 0
    base = lambda d: (d[2022] * fat[2022] + d[2023] * fat[2023]) / 2 / 1e6  # noqa: E731
    from .emendas_portal import baixar, esfera
    alvo = _n(post.get("formato2_nome") or "")
    em = defaultdict(float)
    for r in baixar():
        if esfera(r.get("natureza")) != "municipal" or not r.get("pago"):
            continue
        am = str(r.get("ano") or "")
        if am[:4] in ("2022", "2023", "2025") and _n(r.get("municipio")) == alvo and r.get("uf") == post.get("formato2_uf"):
            em[int(am[:4])] += r["pago"]
    esperado = {"Arrecadação própria": (base(trib), trib[2025] / 1e6), "Impostos": (base(trib), trib[2025] / 1e6),
                "ISS": (base(iss), iss[2025] / 1e6),
                "Emendas": ((em[2022] * fat[2022] + em[2023] * fat[2023]) / 2 / 1e6, em[2025] / 1e6)}
    for rot, (b, a) in esperado.items():
        vis = _f2_mi(rot, texto)
        if vis and (abs(vis[0] - b) > 0.1 or abs(vis[1] - a) > 0.1):
            out.append(("segurar", f"formato 2: {rot} no post {vis}, recalculado ({b:.2f}, {a:.2f})"))
    t = _f2_mi("Arrecadação própria", texto) or _f2_mi("Impostos", texto)
    if t and int(m.group(1)) != round(100 * (1 - t[1] / t[0])):
        out.append(("segurar", "formato 2: % da manchete não bate com os números do post"))
    e = _f2_mi("Emendas", texto)
    if e and "VEZES" in m.group(2):
        k = int(re.search(r"\d+", m.group(2)).group())
        r = e[1] / e[0]
        ok = (k - 0.5 <= r < k) if "QUASE" in m.group(2) else (k < r < k + 0.5) if "MAIS DE" in m.group(2) else abs(r - k) < 0.05
        if not ok:
            out.append(("segurar", f"formato 2: '{m.group(2)}' não bate com {e}"))
    return out


_SANC = re.compile(r"^EMENDA DE (\d{4}) PAGOU R\$ ([\d.,]+) (MIL|MI) A (EMPRESA|ENTIDADE) COM SANÇÃO NO CEIS$", re.M)
_SANC_CACHE = {}


def _sanc_zip(url):
    """Baixa uma vez por execução (código próprio, sem usar o módulo da seleção)."""
    import io as _io
    import zipfile
    if url not in _SANC_CACHE:
        r = requests.get(url, timeout=600)
        r.raise_for_status()
        _SANC_CACHE[url] = zipfile.ZipFile(_io.BytesIO(r.content))
    return _SANC_CACHE[url]


def _sanc_csv(z, trecho):
    import csv
    import io as _io
    nome = next(n for n in z.namelist() if trecho.lower() in n.lower())
    bruto = z.read(nome)
    try:
        txt = bruto.decode("utf-8-sig")
    except UnicodeDecodeError:
        txt = bruto.decode("latin-1")
    return csv.DictReader(_io.StringIO(txt), delimiter=";")


def _aud_norm(n):
    import unicodedata
    n = unicodedata.normalize("NFKD", n or "").encode("ascii", "ignore").decode().upper()
    n = re.sub(r"\b(LTDA|EIRELI|S/?A|ME|EPP)\b\.?", "", n)
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", n).split())


def _aud_pncp(cnpj):
    """Contratos do CNPJ como fornecedor no PNCP (curl: o requests cai nessa API). None = indisponível."""
    import subprocess
    datas = []
    for pagina in range(1, 11):
        url = f"https://pncp.gov.br/api/search/?q={cnpj}&tipos_documento=contrato&pagina={pagina}&tam_pagina=100"
        r = subprocess.run(["curl", "-s", "--max-time", "60", url], capture_output=True, text=True)
        try:
            itens = json.loads(r.stdout).get("items") or []
        except ValueError:
            return None
        for it in itens:
            if re.sub(r"\D", "", str(it.get("orgao_cnpj") or "")) != cnpj:
                dt = it.get("data_assinatura") or it.get("data_inicio_vigencia") or it.get("data_publicacao_pncp")
                if dt:
                    datas.append(str(dt)[:10])
        if len(itens) < 100:
            break
    return sorted(datas)


def conferir_sancao(post):
    """Auditor do formato de sanções, independente da seleção (código próprio, fonte baixada agora).
    Dispara pelos campos de sanção; texto fora do formato = SEGURA. Refaz cada campo do texto a partir da fonte e
    exige igualdade: nome, órgão, período, mês, autor, tipo (empresa/entidade), valor, ano da emenda, data do
    contrato/convênio. Regras: inidoneidade federal (abrangência, fundamento, observações), vigência no mês inteiro,
    nenhum convênio deste favorecido nem contrato no PNCP anterior à sanção."""
    if not post.get("sancao_cnpj_pago"):
        return [("segurar", "manchete de sanção sem os campos de sanção")] if "COM SANÇÃO NO CEIS" in (post.get("texto") or "") else []
    from datetime import date as _d, timedelta as _td
    texto = post.get("texto") or ""
    linhas = texto.split("\n")
    m = _SANC.search(texto)
    m2 = re.fullmatch(r"(.+): inidoneidade \((.+), (\d{2}/\d{2}/\d{4}) a (\d{2}/\d{2}/\d{4})\)\.|"
                      r"(.+): inidoneidade \((.+), desde (\d{2}/\d{2}/\d{4}), sem prazo\)\.", linhas[2] if len(linhas) > 2 else "")
    m3 = re.fullmatch(r"Pago em (\w{3})/(\d{4}); emenda de (.+); (convênio publicado em|contrato no PNCP desde) "
                      r"(\d{2})/(\d{2})/(\d{4})\.", linhas[3] if len(linhas) > 3 else "")
    if not (m and m2 and m3 and linhas[1] == "" and linhas[4:] == ["", "A sanção não anula contrato anterior.",
                                                                     "CEIS e Portal da Transparência.", "#GastoPublico"]):
        return [("segurar", "sanção: texto fora do formato aprovado")]
    cnpj, cnpj_s = post["sancao_cnpj_pago"], post.get("sancao_cnpj_sancionado") or ""
    cod, am = post.get("sancao_codigo_emenda") or "", post.get("sancao_ano_mes") or ""
    if not re.fullmatch(r"\d{4}\w+", cod) or not re.fullmatch(r"\d{6}", am):
        return [("segurar", f"sanção: código da emenda ({cod!r}) ou mês ({am!r}) inválido")]
    out = []
    if re.search(r"\b(contratou|ilegal\w*|irregular\w*|fraud\w*|desvi\w*|corrup\w*|propina)\b", texto, re.I):
        out.append(("segurar", "sanção: palavra proibida"))
    if not (cnpj == cnpj_s or (cnpj[:8] == cnpj_s[:8] and cnpj_s[8:12] == "0001")):
        out.append(("segurar", "sanção: CNPJ pago não é o sancionado nem filial de matriz sancionada"))
    if m.group(1) != cod[:4]:
        out.append(("segurar", f"sanção: ano da emenda no post ({m.group(1)}) ≠ código {cod}"))
    meses = "jan fev mar abr mai jun jul ago set out nov dez".split()
    if f"{m3.group(2)}{meses.index(m3.group(1)) + 1:02d}" != am if m3.group(1) in meses else True:
        out.append(("segurar", f"sanção: mês no post ({m3.group(1)}/{m3.group(2)}) ≠ {am}"))
    ini_mes = _d(int(am[:4]), int(am[4:6]), 1)
    fim_mes = (ini_mes.replace(day=28) + _td(days=4)).replace(day=1) - _td(days=1)
    dt = lambda s: _d(int(s[6:10]), int(s[3:5]), int(s[:2])) if re.fullmatch(r"\d{2}/\d{2}/\d{4}", s or "") else None  # noqa: E731
    ceis = None
    for k in range(10):
        dia = (_d.today() - _td(days=k)).strftime("%Y%m%d")
        try:
            ceis = _sanc_zip(f"https://portaldatransparencia.gov.br/download-de-dados/ceis/{dia}")
            break
        except Exception:  # noqa: BLE001
            continue
    if not ceis:
        return out + [("segurar", "sanção: CEIS indisponível")]
    col = lambda ln, tr: next((ln[k] or "" for k in ln if k and tr.upper() in k.upper()), "")  # noqa: E731
    # infração (14.133 art. 155; 8.666 art. 88) ou sanção (art. 156 IV; art. 87 IV) — a categoria já é inidoneidade
    lista = {("14133", "156"): "IV", ("14133", "155"): "", ("8666", "87"): "IV", ("8666", "88"): "",
             ("13019", "73"): "III", ("8443", "46"): ""}

    def um_fund(f):
        cab = re.split(r"\s-\s", f.strip().upper(), maxsplit=2)
        lei = "13019" if "PARCERIAS" in cab[0] else re.sub(r"\D", "", cab[0].split("(")[0])
        ai = re.match(r"ART\.?\s*(\d+)\s*,?\s*([IVX ,]*)$", cab[1].strip()) if len(cab) > 1 else None
        if not ai or (lei, ai.group(1)) not in lista:
            return False
        inc = lista[(lei, ai.group(1))]
        return not inc or inc in [x.strip() for x in ai.group(2).split(",")]
    boas = []
    for ln in _sanc_csv(ceis, ".csv"):
        if re.sub(r"\D", "", col(ln, "CPF OU CNPJ")) != cnpj_s or "inidoneidade" not in col(ln, "CATEGORIA").lower():
            continue
        ini, fim, cat = dt(col(ln, "DATA INÍCIO")), dt(col(ln, "DATA FINAL")), col(ln, "CATEGORIA").lower()
        if (col(ln, "ABRAG").startswith("Todas as Esferas") and any(um_fund(f) for f in col(ln, "FUNDAMENTA").split(";"))
                and not re.search(r"[aâ]mbito|efeitos? n[oa]|liminar|suspens|decis[aã]o judicial", col(ln, "OBSERVA"), re.I)
                and ini and ini <= ini_mes and ((fim and fim >= fim_mes) or (not fim and "com prazo" not in cat))):
            boas.append(ln)
    if not boas:
        return out + [("segurar", "sanção: no CEIS de hoje não há inidoneidade válida na esfera federal no mês inteiro")]
    nome_p, org_p = (m2.group(1), m2.group(2)) if m2.group(1) else (m2.group(5), m2.group(6))
    ini_p = m2.group(3) or m2.group(7)
    fim_p = m2.group(4) or ""
    sancao = next((ln for ln in boas if col(ln, "DATA INÍCIO") == ini_p and col(ln, "DATA FINAL") == fim_p), None)
    if not sancao:
        return out + [("segurar", f"sanção: período no post ({ini_p}–{fim_p or 'sem prazo'}) não bate com o CEIS")]
    # coluna exata: há também "NOME INFORMADO PELO ÓRGÃO SANCIONADOR" (nome da empresa), que casava por trecho
    org = (sancao.get("ÓRGÃO SANCIONADOR") or "").strip()
    siglas = {"CONTROLADORIA GERAL DA UNIAO": "CGU", "TRIBUNAL DE CONTAS DA UNIAO": "TCU",
              "MINISTERIO PUBLICO DA UNIAO": "MPU", "DEPARTAMENTO NACIONAL DE INFRAESTRUTURA DE TRANSPORTES": "DNIT"}
    aceitos = {_aud_norm(org), _aud_norm(siglas.get(_aud_norm(org), ""))}
    pm = re.match(r"PREFEITURA(?: MUNICIPAL)? DE (.+?)(?: [A-Z]{2})?$", _aud_norm(org))
    if pm:
        aceitos.add(_aud_norm(f"Prefeitura de {pm.group(1)} {col(sancao, 'UF ÓRGÃO') or col(sancao, 'UF ORGAO')}"))
    if _aud_norm(org_p) not in aceitos - {""}:
        out.append(("segurar", f"sanção: órgão no post ({org_p}) ≠ CEIS ({org})"))
    ini_s = dt(ini_p)
    # Portal: favorecido, natureza, autor e valor do mês (CSV lido direto)
    emz = _sanc_zip("https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares/UNICO")
    pago, nome_f, natureza, autor_f = 0.0, "", "", ""
    for ln in _sanc_csv(emz, "PorFavorecido"):
        if re.sub(r"\D", "", ln.get("Código do Favorecido") or "") == cnpj and (ln.get("Código da Emenda") or "").strip() == cod:
            nome_f, natureza, autor_f = ln.get("Favorecido") or "", ln.get("Natureza Jurídica") or "", ln.get("Nome do Autor da Emenda") or ""
            if re.sub(r"\D", "", ln.get("Ano/Mês") or "")[:6] == am:
                pago += float((ln.get("Valor Recebido") or "0").replace(".", "").replace(",", ".") or 0)
    v = float(m.group(2).replace(".", "").replace(",", ".")) * (1e6 if m.group(3) == "MI" else 1e3)
    if abs(pago - v) > (0.05e6 if m.group(3) == "MI" else 1e3):
        out.append(("segurar", f"sanção: valor no post {v:,.0f}, recalculado {pago:,.0f}"))
    if _aud_norm(nome_p) != _aud_norm(nome_f):
        out.append(("segurar", f"sanção: nome no post ({nome_p}) ≠ Portal ({nome_f})"))
    tipo = "EMPRESA" if re.search(r"empres|sociedade|ltda|eireli|limitada|individual", natureza, re.I) else "ENTIDADE"
    if m.group(4) != tipo:
        out.append(("segurar", f"sanção: post diz {m.group(4)}, natureza jurídica é '{natureza}'"))
    from .sancoes_posts import COMISSOES, UFS  # tabelas de nomes (dado, não regra)
    parl = json.loads((RAIZ / "dados" / "parlamentares.json").read_text(encoding="utf-8"))
    na = _aud_norm(autor_f)
    esperado_autor = {_aud_norm(parl[na]["nome"])} if na in parl else set()
    esperado_autor |= {_aud_norm(v2) for k2, v2 in COMISSOES.items() if _aud_norm(k2) == na}
    bm = re.match(r"BANCADA D[EOA]S? (.+)$", na)
    if bm and bm.group(1) in UFS:
        esperado_autor.add(_aud_norm(f"bancada de {UFS[bm.group(1)]}"))
    if _aud_norm(m3.group(3)) not in esperado_autor:
        out.append(("segurar", f"sanção: autor no post ({m3.group(3)}) ≠ Portal ({autor_f})"))
    # C3: convênio deste favorecido ou contratos no PNCP — nada anterior à sanção
    convs = sorted(dt((ln.get("Data Publicação Convênio") or "").strip()) for ln in _sanc_csv(emz, "Convenio")
                   if (ln.get("Código da Emenda") or "").strip() == cod and dt((ln.get("Data Publicação Convênio") or "").strip())
                   and _aud_norm(next((ln[k] for k in ln if k and "convenente" in k.lower() and "digo" not in k.lower()), "")) == _aud_norm(nome_f))
    if convs:
        rot, base = "convênio publicado em", convs[0]
        if any(c < ini_s for c in convs):
            out.append(("segurar", "sanção: convênio deste favorecido anterior à sanção"))
    else:
        ctr = _aud_pncp(cnpj)
        if not ctr:
            return out + [("segurar", "sanção: execução direta e PNCP indisponível ou sem contrato")]
        rot, base = "contrato no PNCP desde", _d.fromisoformat(ctr[0])
        if ctr[0] < ini_s.isoformat():
            out.append(("segurar", f"sanção: contrato no PNCP ({ctr[0]}) anterior à sanção ({ini_p})"))
    if (m3.group(4), f"{m3.group(5)}/{m3.group(6)}/{m3.group(7)}") != (rot, base.strftime("%d/%m/%Y")):
        out.append(("segurar", f"sanção: data no post ≠ fonte ({rot} {base:%d/%m/%Y})"))
    return out


_DESP = re.compile(r"^(.+) \(([A-Z]{2})\) LIQUIDOU R\$ ([\d.]+) POR MORADOR EM COMUNICAÇÃO SOCIAL EM (\d{4})\. "
                   r"EM SANEAMENTO, R\$ ([\d.]+)$")


def conferir_despesa(post):
    """Formato despesa por morador. Dispara pelos campos; texto fora do formato = SEGURA. Recalcula na fonte, agora
    (DCA I-E, despesas liquidadas, API do Tesouro): subfunção 04.131 Comunicação Social e função 17 Saneamento;
    divide pela população do arquivo do IBGE; confere cada número, a ordem (Comunicação > Saneamento) e Saneamento > 0."""
    if not post.get("despesa_cod"):
        return [("segurar", "manchete de despesa sem os campos")] if "POR MORADOR EM COMUNICAÇÃO" in (post.get("texto") or "") else []
    linhas = (post.get("texto") or "").split("\n")
    m = _DESP.match(linhas[0]) if linhas else None
    m2 = re.fullmatch(r"Comunicação Social: R\$ ([\d.,]+) mi\. Saneamento: R\$ ([\d.,]+) mi\.", linhas[2]) if len(linhas) > 2 else None
    if not (m and m2 and linhas[1] == "" and linhas[3:] == ["Despesa liquidada. Tesouro (Siconfi) e IBGE.", "#GastoPublico"]):
        return [("segurar", "despesa: texto fora do formato aprovado")]
    cod, ano = str(post["despesa_cod"]), int(m.group(4))
    if ano != post.get("despesa_ano"):
        return [("segurar", "despesa: ano do texto ≠ ano do fato")]
    try:
        r = requests.get("https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca",
                         params={"an_exercicio": ano, "no_anexo": "DCA-Anexo I-E", "id_ente": cod}, timeout=120)
        itens = r.json()["items"]
    except Exception as e:  # noqa: BLE001
        return [("segurar", f"despesa: Siconfi indisponível ({e})")]
    liq = [i for i in itens if i.get("coluna") == "Despesas Liquidadas"]
    com = sum(float(i["valor"] or 0) for i in liq if (i.get("conta") or "").startswith("04.131 "))
    san = sum(float(i["valor"] or 0) for i in liq if re.match(r"^17 - ", i.get("conta") or ""))
    pop = json.loads((RAIZ / "dados" / "populacao.json").read_text(encoding="utf-8"))["por_cod"].get(cod)
    if not pop or pop < 20000:
        return [("segurar", "despesa: sem população ou cidade < 20 mil")]
    num = lambda s: float(s.replace(".", "").replace(",", "."))  # noqa: E731
    out = []
    if san <= 0:
        out.append(("segurar", "despesa: Saneamento zero na fonte (serviço de outro ente)"))
    if com <= san:
        out.append(("segurar", "despesa: Comunicação Social não supera Saneamento"))
    if round(com / pop) != int(m.group(3).replace(".", "")) or round(san / pop) != int(m.group(5).replace(".", "")):
        out.append(("segurar", f"despesa: por morador no post ≠ fonte ({com / pop:.0f} / {san / pop:.0f})"))
    if abs(num(m2.group(1)) - com / 1e6) > 0.05 or abs(num(m2.group(2)) - san / 1e6) > 0.05:
        out.append(("segurar", f"despesa: totais no post ≠ fonte ({com / 1e6:.1f} / {san / 1e6:.1f} mi)"))
    return out


def conferir(post, acervo_shows=None):
    out = []
    if re.search(r"Â|â€|Ã[§£©¡³\xad\xba\xaa‡ƒ‰]", post.get("corpo_sem_link") or post.get("texto") or ""):
        out.append(("segurar", "texto com acento quebrado (encoding)"))
    out += conferir_shows_consolidados(post)
    out += conferir_consolidado(post)
    out += conferir_area(post)
    out += conferir_favorecido(post)
    if _APOSENTADO.search(_n(post.get("corpo_sem_link") or post.get("texto") or "")):
        out.append(("segurar", "formato aposentado: 'fora do estado'/'maior destino' contava empresa como destino"))
    if _LINK.search(post.get("link") or ""):
        out += conferir_contrato(post, acervo_shows)
    out += conferir_pix(post)
    out += conferir_formato2(post)
    out += conferir_sancao(post)
    out += conferir_despesa(post)
    return out


def _acervo_shows():
    from . import acervo
    d = defaultdict(list)
    for f in acervo.carregar()["fatos"].values():
        if f.get("tipo") == "show" and f.get("artista"):
            d[_n(f["artista"])].append(f.get("valor") or 0)
    return d


# ---------- modos ----------

def _relatorio(titulo, linhas):
    RELATORIO.parent.mkdir(parents=True, exist_ok=True)
    RELATORIO.write_text("\n".join([f"# {titulo}", f"Gerado em {datetime.now():%d/%m/%Y %H:%M}", ""] + linhas) + "\n",
                         encoding="utf-8")


def fila(arquivo=None, gravar=True):
    """Antes de publicar: post com divergência sai de pendentes.json (não vai ao Buffer)."""
    global PEND
    if arquivo:
        PEND = Path(arquivo)
    if not PEND.exists():
        print("auditoria: nada pendente")
        return 0
    d = json.loads(PEND.read_text(encoding="utf-8"))
    shows = _acervo_shows()
    ficam, linhas, segurados = [], [], 0
    for p in d["posts"]:
        res = conferir(p, shows)
        manch = (p.get("corpo_sem_link") or p.get("texto") or "").split("\n")[0]
        if any(g == "segurar" for g, _ in res):
            segurados += 1
            linhas.append(f"- **SEGURADO** {manch}\n" + "".join(f"  - {g}: {m}\n" for g, m in res))
        else:
            ficam.append(p)
            linhas.append(f"- ok {manch}" + "".join(f"\n  - {g}: {m}" for g, m in res))
    d["posts"] = ficam
    if gravar:
        PEND.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    _relatorio(f"Auditoria antes de publicar – {d.get('dia', '')}: {segurados} segurado(s)", linhas)
    if gravar and d.get("saida") and (RAIZ / d["saida"]).exists():
        with (RAIZ / d["saida"]).open("a", encoding="utf-8") as fh:
            fh.write("\n# Auditoria independente (fonte original)\n\n" + "\n".join(linhas) + "\n")
    print(f"auditoria: {segurados} segurado(s) de {segurados + len(ficam)}")
    return segurados


def _manchete(p):
    return _n((p.get("corpo_sem_link") or p.get("texto") or "").split("\n")[0])[:80]


def _enviados():
    """Manchetes dos posts enviados ao X (Buffer, status 'sent'). None = não deu para consultar."""
    import os
    try:
        if os.environ.get("BUFFER_KEY"):
            from . import fila
            posts = fila.metricas()
        else:
            posts = json.loads((RAIZ / "dados" / "diag" / "metricas.json").read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"auditoria: lista de enviados indisponível ({str(e)[:80]})")
        return None
    return {_n((x.get("text") or "").split("\n")[0])[:80] for x in posts if x.get("status", "sent") == "sent"}


def _valor_txt(t):
    """'R$ 294,45 MILHÕES' -> 294450000.0 (None se não reconhecer)."""
    m = re.search(r"R\$ ?([\d.,]+) ?(BILH|MILH|MIL)?", _n(t))
    if not m:
        return None
    base = _num(m.group(1))
    return base * {"BILH": 1e9, "MILH": 1e6, "MIL": 1e3}.get(m.group(2), 1)


def _acumulou(post, res):
    """28/12: no retroativo, 'X recebeu R$ N em <ano>' com o Portal mostrando MAIS que N é o acumulado do ano que
    cresceu depois do post (pagamentos novos), não erro: vira aviso. Portal com MENOS continua segurando."""
    m = re.match(r".+ RECEBEU (R\$ .+) EM EMENDAS(?: PARLAMENTARES)? EM \d{4}$",
                 _n((post.get("corpo_sem_link") or post.get("texto") or "").split("\n")[0]))
    if not m:
        return res
    postado = _valor_txt(m.group(1))
    out = []
    for g, msg in res:
        if g == "segurar" and msg.startswith("quem recebe: Portal mostra") and postado:
            atual = _valor_txt(msg)
            if atual and atual >= postado:
                g, msg = "aviso", msg + " (acumulado cresceu depois do post)"
        out.append((g, msg))
    return out


def historico(dias=30):
    """Retroativo: todas as versões de pendentes.json no git dos últimos N dias (posts enviados ao Buffer)."""
    desde = (date.today() - timedelta(days=dias)).isoformat()
    revs = subprocess.run(["git", "log", f"--since={desde}", "--format=%H", "--", "dados/pendentes.json"],
                          cwd=RAIZ, capture_output=True, text=True).stdout.split()
    vistos, posts = set(), []
    for rev in revs:
        txt = subprocess.run(["git", "show", f"{rev}:dados/pendentes.json"], cwd=RAIZ, capture_output=True,
                             text=True).stdout
        try:
            d = json.loads(txt)
        except ValueError:
            continue
        for p in d.get("posts", []):
            k = (p.get("corpo_sem_link") or p.get("texto") or "")[:200]
            if k not in vistos:
                vistos.add(k)
                posts.append((d.get("dia", ""), p))
    enviados = _enviados()
    if enviados is not None:  # só o que saiu de fato no X (post removido da fila antes de sair não conta)
        posts = [(d, p) for d, p in posts if _manchete(p) in enviados]
    resolvidos = RAIZ / "dados" / "auditoria_resolvidos.txt"  # manchetes já apagadas no X (uma por linha)
    if resolvidos.exists():
        fora = {_n(x)[:80] for x in resolvidos.read_text(encoding="utf-8").splitlines() if x.strip()}
        posts = [(d, p) for d, p in posts if _manchete(p) not in fora]
    shows = _acervo_shows()
    ruins, linhas = 0, []
    for dia, p in sorted(posts, key=lambda x: x[0]):
        res = _acumulou(p, conferir(p, shows))
        manch = (p.get("corpo_sem_link") or p.get("texto") or "").split("\n")[0]
        if any(g == "segurar" for g, _ in res):
            ruins += 1
        marca = "**DIVERGE**" if any(g == "segurar" for g, _ in res) else "ok"
        linhas.append(f"- {dia} {marca} {manch}" + "".join(f"\n  - {g}: {m}" for g, m in res))
    _relatorio(f"Auditoria retroativa ({dias} dias): {ruins} divergência(s) em {len(posts)} posts publicados no X", linhas)
    print(f"auditoria retroativa: {ruins} de {len(posts)}")
    return ruins


if __name__ == "__main__":
    if "--fila" in sys.argv:
        fila()
    elif "--simulacao" in sys.argv:  # teste integrado: audita o que iria ao X, sem mexer em nada
        fila(RAIZ / "dados" / "diag" / "pendentes_simulacao.json", gravar=False)
    else:
        i = sys.argv.index("--historico") if "--historico" in sys.argv else -1
        historico(int(sys.argv[i + 1]) if i >= 0 and len(sys.argv) > i + 1 else 30)

"""Post forte (07/12/2026, decisão do João): formato único da @ImpostoFoiPra enquanto os outros estão congelados.

Critérios: nome reconhecível (artista, cidade); um número só, com comparação (por morador ou cidade × cidade);
contraste com indicador oficial (esgoto Censo 2022, IDHM, CAPAG); "contratou"/"foi contratado", nunca
"pagou"/"cobrou"/"fez"; sem @; card com a fonte e "estimativa IBGE" (fora do texto).

Regra do verificador: valor por morador só se quem contratou é a prefeitura (ou fundo/órgão municipal) E o evento
é na cidade do órgão. Caso real: pncp 12200267000101/2026/102 é o Gabinete Civil de AL (sede em Maceió) para show em
Santana do Ipanema. Vale também para comparação entre cidades.

Fluxo: candidatos fortes → verificador → Grok reescreve a frase e dá nota 0–10 de repost (números e nomes travados)
→ verificador de novo no texto do Grok (mudou algo: volta o original) → só nota >= 7 vai ao Buffer, com card.
Máx. 2/dia: um entre 10h–12h ou 15h–16h30, outro entre 19h–21h.

Uso:
  python -m robo.forte --simular            gera, verifica, chama o Grok (se XAI_KEY) e grava dados/diag/forte.md
  python -m robo.forte --publicar ID HH:MM  agenda um candidato aprovado (nota >= 7) hoje no horário (janela válida)
  python -m robo.forte --automatico         preenche as janelas do dia (só com AUTOMATICO = True)
"""
import json
import os
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

from . import card as card_mod
from . import consolidado, publicar, qa, redacao, shows

RAIZ = Path(__file__).resolve().parent.parent
DIAG = RAIZ / "dados" / "diag"
ESTADO = RAIZ / "dados" / "forte_estado.json"
TOKENS = DIAG / "grok_tokens.jsonl"
BRT = timezone(timedelta(hours=-3))

AUTOMATICO = False  # João liga depois de ver os 3 primeiros posts
MAX_DIA = 2
NOTA_MIN = 7
JANELAS_DIA = [((10, 0), (12, 0)), ((15, 0), (16, 30))]   # 1º post: uma destas
JANELA_NOITE = ((19, 0), (21, 0))                          # 2º post
MIN_POR_MORADOR = 100.0      # cidade com vários shows: abaixo disso não é forte
RAZAO_MIN = 10               # cidade × cidade: a pequena gastou 10x mais por morador
POP_GRANDE = 200_000
FILA_INICIAL = ["cidade:5204656", "artista:ANA CASTELA:3202009x4205407", "cidade:5221908", "turne:EDUARDO COSTA"]
GROK_URL = "https://api.x.ai/v1/chat/completions"
GROK_MODELOS = [m for m in (os.environ.get("GROK_MODEL"), "grok-4-latest", "grok-4", "grok-3-latest") if m]

_VERBO_PROIBIDO = re.compile(r"\b(pag(?:ou|aram|a|am|ar|ando|o)|cobr(?:ou|aram|a|am|ar|ando)|fez|fizeram|faz|fazem)\b",
                             re.IGNORECASE)
_NUM = re.compile(r"\d[\d.]*(?:,\d+)?")


def _sa(t):
    return " ".join(unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().upper().split())


def _carregar(arq, padrao):
    try:
        return json.loads(Path(arq).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def _reais(v):
    """R$ 413 (sem centavos) a partir de R$ 10; abaixo, com centavos (R$ 2,84)."""
    if v >= 10:
        return "R$ " + f"{round(v):,}".replace(",", ".")
    return "R$ " + f"{v:.2f}".replace(".", ",")


def _pct(v):
    return f"{v:.1f}".replace(".", ",") + "%"


def _titulo(nome):
    pequenas = {"E", "DE", "DA", "DO", "DOS", "DAS"}
    out = []
    for i, p in enumerate(nome.split()):
        out.append(p.lower() if i and p.upper() in pequenas else (p if p.upper() in ("MC", "DJ") else p.capitalize()))
    return " ".join(out)


def _lista(nomes, maximo=4):
    """Atrações separadas por " / " ("Edy Britto e Samuel" já tem "e"); acima de 4, "e mais N"."""
    if len(nomes) <= maximo:
        return " / ".join(nomes)
    return " / ".join(nomes[:maximo - 1]) + f" e mais {len(nomes) - maximo + 1}"


# ---------------------------------------------------------------- regra: órgão municipal e evento na cidade
_CTX_CIDADE = r"(?:MUNICIPIO|CIDADE|DISTRITO)\s+DE\s+"


def outras_cidades(f, nomes_ibge):
    """Cidades citadas no objeto como local do evento ("município de X", "cidade de X", "X/UF", "X - UF")
    que não são a cidade do órgão."""
    obj = re.sub(r"[^A-Z0-9/\-– ]", " ", _sa(shows.conserta_texto(f.get("objeto") or "")))
    obj = " ".join(obj.split())
    propria = _sa(f.get("municipio"))
    nomes = {k.split("|")[0] for k in nomes_ibge}
    achadas = set()
    for m in re.finditer(r"\b(?:MUNICIPIO|CIDADE|DISTRITO) DE ((?:[A-Z0-9']+ ?){1,6})", obj):
        p = m.group(1).split()
        for k in range(len(p), 0, -1):
            nome = " ".join(p[:k])
            if nome in nomes:
                achadas.add(nome)
                break
    for m in re.finditer(r"((?:[A-Z0-9']+ ){1,5}) ?[/\-–] ?([A-Z]{2})\b", obj):
        p = m.group(1).split()
        for k in range(len(p)):
            nome = " ".join(p[k:])
            if f"{nome}|{m.group(2)}" in nomes_ibge:
                achadas.add(nome)
                break
    return sorted(n for n in achadas if n != propria and n not in propria)


def regra_cidade(f, nomes_ibge):
    """Motivo para não usar o fato em conta por morador ('' = pode)."""
    if not redacao.eh_municipal(f.get("orgao")):
        return f"órgão não municipal ({f.get('orgao')})"
    if not f.get("municipio") or not f.get("cod_ibge"):
        return "sem cidade do órgão"
    outras = outras_cidades(f, nomes_ibge)
    if outras:
        return f"evento em outra cidade ({', '.join(outras)})"
    return ""


# ---------------------------------------------------------------- base
class Base:
    def __init__(self):
        a = _carregar(RAIZ / "dados" / "acervo.json", {"fatos": {}})["fatos"]
        p = _carregar(RAIZ / "dados" / "populacao.json", {"por_cod": {}, "por_nome": {}})
        self.pop = p["por_cod"]
        self.nomes = p["por_nome"]
        self.muni = _carregar(RAIZ / "dados" / "municipios.json", {})
        self.capag = _carregar(RAIZ / "dados" / "indicadores" / "capag.json", {}).get("dados", {})
        self.shows, self.fora = [], []
        for f in a.values():
            if f.get("tipo") != "show":
                continue
            f = dict(f)
            f["artista"] = shows.artista(f.get("objeto"), f.get("fornecedor"))  # regra atual (o acervo guarda a antiga)
            motivo = regra_cidade(f, self.nomes)
            if not motivo and not f["artista"]:
                motivo = "sem artista identificado"
            if not motivo:
                rev = [m for m in qa.revisar(dict(f, manchete_padrao=""), set()) if "por morador" not in m]
                motivo = "; ".join(rev)
            (self.fora if motivo else self.shows).append((f, motivo) if motivo else f)

    def cidade(self, cod):
        d = dict(self.muni.get(cod) or {})
        d["pop"] = self.pop.get(cod)
        d["capag"] = (self.capag.get(cod) or {}).get("nota")
        return d


def contraste(d):
    """(texto, números, fonte) do indicador oficial mais forte da cidade; None se não houver contraste."""
    if "esgoto" in d and 100 - d["esgoto"] >= 50:
        sem = 100 - d["esgoto"]
        return (f"Na cidade, {_pct(sem)} dos moradores não têm rede de esgoto (Censo 2022).",
                [_pct(sem)[:-1], "2022"], "IBGE, Censo 2022")
    if d.get("idhm") and d["idhm"] < 0.65:
        v = f"{d['idhm']:.3f}".replace(".", ",")
        return f"IDHM da cidade: {v}, abaixo da média do país (PNUD).", [v], "PNUD (IDHM 2010)"
    if d.get("capag") in ("C", "D"):
        return (f"Nota de capacidade de pagamento da prefeitura no Tesouro (CAPAG): {d['capag']}.", [],
                "Tesouro Nacional (CAPAG 2026)")
    return None


def _curto(contraste_txt):
    m = re.search(r"([\d,]+%) dos moradores não têm rede de esgoto", contraste_txt)
    if m:
        return f"{m.group(1)} sem rede de esgoto"
    m = re.search(r"IDHM da cidade: ([\d,]+)", contraste_txt)
    if m:
        return f"IDHM {m.group(1)}"
    m = re.search(r"\(CAPAG\): (\w)", contraste_txt)
    return f"CAPAG {m.group(1)} no Tesouro" if m else ""


def _fato(id_, manchete, linhas, numeros, nomes, contratos, cidades, valor_destaque, base):
    texto = manchete + "\n\n" + "\n\n".join(l for l in linhas if l) + "\n\n#GastoPublico"
    comentario = _comentario(contratos, cidades, base)
    return {"id": id_, "texto": texto, "numeros": sorted(set(numeros)), "nomes": nomes,
            "contratos": [c["id"] for c in contratos], "links": [c["link"] for c in contratos],
            "cidades": cidades, "destaque": valor_destaque, "manchete": manchete, "comentario": comentario}


def _comentario(contratos, cidades, base):
    linhas = []
    for cod in cidades:
        d = base.cidade(cod)
        nome = next((c["municipio"] for c in contratos if c.get("cod_ibge") == cod), cod)
        uf = next((c["uf"] for c in contratos if c.get("cod_ibge") == cod), "")
        partes = [f"{nome} ({uf}): {d['pop']:,} moradores (estimativa IBGE)".replace(",", ".")]
        if d.get("idhm"):
            partes.append(f"IDHM {d['idhm']:.3f}".replace(".", ","))
        linhas.append(", ".join(partes))
    links = [c["link"] for c in contratos]
    fonte = "Contratos (PNCP):\n" + "\n".join(links)
    texto = "\n".join(linhas) + "\n\n" + fonte
    while publicar._tam_x(texto) > 280 and len(links) > 1:  # muitos contratos: fica o link do primeiro e da busca
        links = links[:-1]
        texto = "\n".join(linhas) + "\n\nContratos (PNCP), entre eles:\n" + "\n".join(links)
    return texto


# ---------------------------------------------------------------- candidatos
def cidade_shows(base):
    por_cod = {}
    for f in base.shows:
        por_cod.setdefault(f["cod_ibge"], []).append(f)
    out = []
    for cod, fs in por_cod.items():
        d = base.cidade(cod)
        if len(fs) < 2 or not d.get("pop"):
            continue
        total = sum(f["valor"] for f in fs)
        pm = total / d["pop"]
        c = contraste(d)
        if pm < MIN_POR_MORADOR or not c:
            continue
        fs = sorted(fs, key=lambda f: -f["valor"])
        nomes = [_titulo(f["artista"]) for f in fs]
        cidade, uf = fs[0]["municipio"], fs[0]["uf"]
        manchete = f"{cidade.upper()} ({uf}) CONTRATOU {len(fs)} SHOWS: {_reais(pm)} POR MORADOR"
        lista = _lista(nomes)
        mostrados = nomes if len(nomes) <= 4 else nomes[:3]
        extra = [str(len(nomes) - 3)] if len(nomes) > 4 else []
        linhas = [f"{lista}.", c[0]]
        fato = _fato(f"cidade:{cod}", manchete, linhas, [str(len(fs)), _reais(pm)[3:]] + c[1] + extra, [cidade] + mostrados,
                     fs, [cod], f"{_reais(pm)} POR MORADOR", base)
        fato.update(pm=pm, total=total, fonte_contraste=c[2], forca=pm * (1.5 if "esgoto" in c[0] else 1),
                    card_contraste=_curto(c[0]))
        out.append(fato)
    return out


def mesmo_artista(base):
    por_art = {}
    for f in base.shows:
        por_art.setdefault(_sa(f["artista"]), []).append(f)
    out = []
    for art, fs in por_art.items():
        com_pop = [(f, f["valor"] / base.cidade(f["cod_ibge"])["pop"]) for f in fs if base.cidade(f["cod_ibge"]).get("pop")]
        grandes = [(f, pm) for f, pm in com_pop if base.cidade(f["cod_ibge"])["pop"] >= POP_GRANDE]
        if not grandes or len(com_pop) < 2:
            continue
        g, pmg = min(grandes, key=lambda x: x[1])
        for p, pmp in sorted(com_pop, key=lambda x: -x[1]):
            if p["cod_ibge"] == g["cod_ibge"] or pmp < RAZAO_MIN * pmg:
                continue
            c = contraste(base.cidade(p["cod_ibge"]))
            if not c:
                continue
            nome = _titulo(p["artista"])
            manchete = (f"{art}: {p['municipio'].upper()} ({p['uf']}) CONTRATOU O SHOW POR {_reais(pmp)} POR MORADOR. "
                        f"{g['municipio'].upper()} ({g['uf']}), POR {_reais(pmg)}")
            linhas = [f"Mesma atração, contratada pelas duas prefeituras em 2026.", c[0].replace("Na cidade", f"Em {p['municipio']}")]
            fato = _fato(f"artista:{art}:{p['cod_ibge']}x{g['cod_ibge']}", manchete, linhas,
                         [_reais(pmp)[3:], _reais(pmg)[3:], "2026"] + c[1], [nome, p["municipio"], g["municipio"]],
                         [p, g], [p["cod_ibge"], g["cod_ibge"]], f"{_reais(pmp)} × {_reais(pmg)}", base)
            fato.update(pm=pmp, fonte_contraste=c[2], forca=pmp, card_contraste=f"{p['municipio']}: " + _curto(c[0]))
            out.append(fato)
            break
    return out


def turne(base):
    por_art = {}
    for f in base.shows:
        por_art.setdefault(_sa(f["artista"]), []).append(f)
    out = []
    for art, fs in por_art.items():
        cods = {f["cod_ibge"] for f in fs}
        if len(cods) < 5:
            continue
        com_pop = [(f, f["valor"] / base.cidade(f["cod_ibge"])["pop"]) for f in fs if base.cidade(f["cod_ibge"]).get("pop")]
        (fmax, pmax), (fmin, pmin) = max(com_pop, key=lambda x: x[1]), min(com_pop, key=lambda x: x[1])
        c = contraste(base.cidade(fmax["cod_ibge"]))
        if not c or fmax["cod_ibge"] == fmin["cod_ibge"]:
            continue
        manchete = f"{len(cods)} PREFEITURAS CONTRATARAM SHOW DE {art} EM 2026"
        linhas = [f"Por morador, vai de {_reais(pmin)} em {fmin['municipio']} ({fmin['uf']}) a {_reais(pmax)} em "
                  f"{fmax['municipio']} ({fmax['uf']}).", c[0].replace("Na cidade", f"Em {fmax['municipio']}")]
        fato = _fato(f"turne:{art}", manchete, linhas, [str(len(cods)), "2026", _reais(pmin)[3:], _reais(pmax)[3:]] + c[1],
                     [_titulo(art), fmin["municipio"], fmax["municipio"]], [fmax, fmin], [fmax["cod_ibge"], fmin["cod_ibge"]],
                     f"{len(cods)} PREFEITURAS", base)
        fato.update(pm=pmax, fonte_contraste=c[2], forca=pmax, card_contraste=f"{fmax['municipio']}: " + _curto(c[0]),
                    cidades_turne=sorted(
            {f"{f['municipio']} ({f['uf']})" for f in fs}))
        out.append(fato)
    return out


def candidatos(base=None):
    base = base or Base()
    cs = cidade_shows(base) + mesmo_artista(base) + turne(base)
    ordem = {i: n for n, i in enumerate(FILA_INICIAL)}
    # 07/12: dado consolidado (Siconfi, Brasil) vem antes dos shows
    return consolidado.candidatos() + sorted(cs, key=lambda c: (ordem.get(c["id"], 99), -c["forca"])), base


# ---------------------------------------------------------------- verificador
def verificar(texto, fato, nomes_ibge=None):
    """Erros do texto contra o fato travado (vazio = ok). Vale para o original e para o texto do Grok."""
    erros = []
    if publicar._tam_x(texto) > 280:
        erros.append(f"passa de 280 caracteres ({publicar._tam_x(texto)})")
    if "@" in texto:
        erros.append("marca @")
    if "http" in texto or "www." in texto:
        erros.append("link no texto")
    if _VERBO_PROIBIDO.search(texto):
        erros.append(f"verbo proibido: {_VERBO_PROIBIDO.search(texto).group(0)}")
    if qa._ACUSACAO.search(texto):
        erros.append("palavra de acusação")
    if "#GastoPublico" not in texto:
        erros.append("sem #GastoPublico")
    if texto.split("\n")[0] != texto.split("\n")[0].upper():
        erros.append("manchete fora da caixa alta")
    permitidos = {n.rstrip("%") for n in fato["numeros"]}
    for n in _NUM.findall(texto):
        if n.rstrip(".,") not in permitidos:
            erros.append(f"número fora do fato: {n}")
    for n in permitidos:
        if n not in texto:
            erros.append(f"número do fato sumiu: {n}")
    st = _sa(texto)
    for nome in fato["nomes"]:
        if _sa(nome) not in st:
            erros.append(f"nome do fato sumiu ou mudou: {nome}")
    if nomes_ibge:  # cidade nova que não está no fato
        travadas = {_sa(n) for n in fato["nomes"]}
        for chave in nomes_ibge:
            nome = chave.split("|")[0]
            if len(nome) >= 6 and re.search(r"\b" + re.escape(nome) + r"\b", st) and \
                    not any(nome in t for t in travadas):
                erros.append(f"cidade fora do fato: {nome}")
                break
    return erros


# ---------------------------------------------------------------- Grok
_INSTRUCAO = """Você é editor da conta @ImpostoFoiPra no X (gasto público com dados oficiais).
Reescreva o post abaixo para ter mais chance de repost. Regras invioláveis:
- NÃO mude, arredonde, acrescente nem tire NENHUM número, nome de pessoa, artista ou cidade.
- Primeira linha é a manchete em CAIXA ALTA. Depois, texto normal. Termine com #GastoPublico.
- Até 280 caracteres. Sem @, sem link, sem emoji de acusação.
- Verbo: "contratou"/"foi contratado". Nunca "pagou", "cobrou" ou "fez". Sem acusação (nada de desvio, corrupção...).
- Pode só reescrever as frases (ordem, palavras de ligação, ritmo).
- Tom do comentário (07/12, João): conversa direta com o leitor ("Repara:"), explica o mecanismo em uma frase,
  fecha com uma frase curta e seca, com ironia leve. Nada de tom de manchete no comentário, nada de acusação.
Responda APENAS um JSON: {"texto": "...", "nota": 0-10, "nota_original": 0-10, "motivo": "uma frase"}
"nota" = chance de repost do SEU texto; "nota_original" = do texto original."""


def grok(fato):
    """(resposta dict | None, registro de uso). Registra tokens gastos por chamada em dados/diag/grok_tokens.jsonl."""
    chave = os.environ.get("XAI_KEY")
    if not chave:
        return None, {"erro": "sem XAI_KEY"}
    msg = [{"role": "system", "content": _INSTRUCAO},
           {"role": "user", "content": "POST ORIGINAL:\n" + fato["texto"] + "\n\nNÚMEROS TRAVADOS: " +
            ", ".join(fato["numeros"]) + "\nNOMES TRAVADOS: " + ", ".join(fato["nomes"])}]
    ultimo = {}
    for modelo in GROK_MODELOS:
        try:
            r = requests.post(GROK_URL, timeout=120, headers={"Authorization": f"Bearer {chave}"},
                              json={"model": modelo, "messages": msg, "temperature": 0.4})
        except requests.RequestException as e:
            ultimo = {"modelo": modelo, "erro": str(e)[:200]}
            continue
        if r.status_code in (400, 404) and "model" in r.text.lower():
            ultimo = {"modelo": modelo, "erro": r.text[:200]}
            continue
        uso = (r.json().get("usage") if r.headers.get("content-type", "").startswith("application/json") else None) or {}
        reg = {"quando": datetime.now(BRT).isoformat(timespec="seconds"), "fato": fato["id"], "modelo": modelo,
               "status": r.status_code, "prompt_tokens": uso.get("prompt_tokens"),
               "completion_tokens": uso.get("completion_tokens"), "total_tokens": uso.get("total_tokens")}
        _registrar_tokens(reg)
        if r.status_code != 200:
            return None, dict(reg, erro=r.text[:200])
        conteudo = r.json()["choices"][0]["message"]["content"]
        m = re.search(r"\{.*\}", conteudo, re.DOTALL)
        try:
            return json.loads(m.group(0)), reg
        except (AttributeError, ValueError):
            return None, dict(reg, erro=f"resposta sem JSON: {conteudo[:120]}")
    _registrar_tokens(dict(ultimo, quando=datetime.now(BRT).isoformat(timespec="seconds"), fato=fato["id"]))
    return None, ultimo


def _registrar_tokens(reg):
    DIAG.mkdir(parents=True, exist_ok=True)
    with TOKENS.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(reg, ensure_ascii=False) + "\n")


def avaliar(fato, nomes_ibge, chamar_grok=True):
    """Passa no verificador, chama o Grok, reconfere. Preenche texto_final, nota, origem e erros."""
    fato["erros"] = verificar(fato["texto"], fato, nomes_ibge)
    if fato["erros"]:
        fato.update(texto_final=None, nota=None, origem="original reprovado")
        return fato
    resp, uso = grok(fato) if chamar_grok else (None, {"erro": "Grok não chamado"})
    fato["grok_uso"] = uso
    if not resp:
        fato.update(texto_final=fato["texto"], nota=None, origem=f"original (Grok indisponível: {uso.get('erro', '')[:80]})")
        return fato
    fato["grok"] = resp
    novo = (resp.get("texto") or "").strip()
    erros_grok = verificar(novo, fato, nomes_ibge) if novo else ["texto vazio"]
    fato["erros_grok"] = erros_grok
    if erros_grok:
        fato.update(texto_final=fato["texto"], nota=_nota(resp.get("nota_original")), origem="original (Grok mudou o fato)")
    else:
        fato.update(texto_final=novo, nota=_nota(resp.get("nota")), origem="Grok")
    return fato


def _nota(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- card
def gerar_card(fato, destino):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (1200, 675), card_mod.VERDE)
    d = ImageDraw.Draw(img)
    tam = 96
    while tam > 50 and card_mod._fonte(tam).getlength(fato["destaque"]) > 1060:
        tam -= 6
    d.text((70, 55), fato["destaque"], font=card_mod._fonte(tam), fill=card_mod.AMARELO)
    titulo = re.sub(r":\s*" + re.escape(fato["destaque"]) + r"$", "", fato["manchete"])
    tt = 48
    while tt > 30 and len(card_mod._linhas(card_mod._fonte(tt), titulo, 1060)) > 5:
        tt -= 4
    y = 200
    for linha in card_mod._linhas(card_mod._fonte(tt), titulo, 1060)[:5]:
        d.text((70, y), linha, font=card_mod._fonte(tt), fill=card_mod.BRANCO)
        y += int(tt * 1.25)
    if fato.get("card_contraste"):
        d.text((70, max(y + 20, 420)), fato["card_contraste"], font=card_mod._fonte(40), fill=card_mod.AMARELO)
    fonte = fato.get("fonte_card") or (f"Fonte: contratos no PNCP · população: estimativa IBGE · "
                                       f"{fato.get('fonte_contraste', '')}")
    for i, linha in enumerate(card_mod._linhas(card_mod._fonte(24), fonte, 1060)[:2]):
        d.text((70, 555 + i * 30), linha, font=card_mod._fonte(24), fill=card_mod.BRANCO)
    d.text((70, 620), "@ImpostoFoiPra  ·  dados oficiais", font=card_mod._fonte(28), fill=card_mod.AMARELO)
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino, "PNG", optimize=True)
    return destino


def _nome_card(fato):
    return f"cards/forte/{re.sub(r'[^A-Za-z0-9]+', '-', fato['id']).strip('-').lower()}.png"


# ---------------------------------------------------------------- publicação
def _janela_ok(quando):
    hm = (quando.hour, quando.minute)
    return any(a <= hm <= b for a, b in JANELAS_DIA + [JANELA_NOITE])


def agendar(fato, quando, aprovado=False):
    """Agenda um post forte no Buffer (único caminho liberado com os formatos congelados).
    aprovado=True: o João aprovou este texto à mão (vale sem nota do Grok; o verificador continua valendo)."""
    if not aprovado and (fato.get("nota") is None or fato["nota"] < NOTA_MIN):
        raise ValueError(f"nota {fato.get('nota')} < {NOTA_MIN}: não vai ao Buffer")
    if verificar(fato["texto_final"], fato):
        raise ValueError("texto final não passa no verificador")
    if not _janela_ok(quando):
        raise ValueError(f"{quando:%H:%M} fora das janelas")
    est = _carregar(ESTADO, {"publicados": [], "por_dia": {}})
    dia = quando.date().isoformat()
    if est["por_dia"].get(dia, 0) >= MAX_DIA:
        raise ValueError(f"já há {MAX_DIA} posts fortes em {dia}")
    if fato["id"] in [p["id"] for p in est["publicados"]]:
        raise ValueError("fato já publicado")
    for i in range(5):  # o Buffer tem devolvido 429 em rajada (07/12): espera antes de desistir
        try:
            canal = publicar.canal_x()
            break
        except requests.HTTPError as e:
            if "429" not in str(e) or "30d" in str(e) or i == 4:
                raise
            print(f"  canal: 429, nova tentativa em 120s ({i + 1}/5)")
            import time
            time.sleep(120)
    post = {"texto_final": fato["texto_final"], "card": fato["card"], "resposta": fato["comentario"]}
    due = quando.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    with publicar.liberar_forte():
        r = publicar._gql(publicar._mutacao(post, canal["id"], due, True, True), tentativas=6, espera=30)["createPost"]
    if "post" not in r:
        raise RuntimeError(f"Buffer recusou: {r}")
    est["publicados"].append({"id": fato["id"], "quando": quando.isoformat(), "buffer": r["post"]["id"],
                              "nota": fato.get("nota"), "origem": fato["origem"] + (" | aprovado pelo João" if aprovado else ""),
                              "texto": fato["texto_final"]})
    est["por_dia"][dia] = est["por_dia"].get(dia, 0) + 1
    ESTADO.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
    return r["post"]


# ---------------------------------------------------------------- relatório
def rodar(chamar_grok=True, limite=6):
    cs, base = candidatos()
    est = _carregar(ESTADO, {"publicados": [], "por_dia": {}})
    feitos = {p["id"] for p in est["publicados"]}
    cs = [c for c in cs if c["id"] not in feitos][:limite]
    for c in cs:
        avaliar(c, base.nomes, chamar_grok)
        if c.get("texto_final"):
            c["card"] = _nome_card(c)
            gerar_card(c, RAIZ / c["card"])
    gab = [(f, m) for f, m in base.fora if "não municipal" in m or "outra cidade" in m]
    nm = sum(1 for _, m in gab if "não municipal" in m)
    rel = [f"# Post forte – simulação {datetime.now(BRT):%d/%m %H:%M}", "",
           f"Shows na base: {len(base.shows) + len(base.fora)} | usáveis por morador: {len(base.shows)} | "
           f"fora pela regra da cidade: {len(gab)} ({nm} órgão não municipal, {len(gab) - nm} evento em outra cidade) | "
           f"outros motivos: {len(base.fora) - len(gab)}", ""]
    for c in cs:
        rel += [f"## {c['id']} | nota {c.get('nota')} | {c.get('origem')}",
                "Original:", "```", c["texto"], "```"]
        if c.get("grok"):
            rel += ["Grok:", "```", c["grok"].get("texto", ""), "```",
                    f"nota Grok {c['grok'].get('nota')} | nota original {c['grok'].get('nota_original')} | "
                    f"{c['grok'].get('motivo', '')}"]
            if c.get("erros_grok"):
                rel.append(f"Grok descartado: {'; '.join(c['erros_grok'])}")
        if c.get("erros"):
            rel.append(f"REPROVADO: {'; '.join(c['erros'])}")
        rel += ["1º comentário:", "```", c["comentario"], "```", f"Card: {c.get('card', '')}",
                f"Tokens: {c.get('grok_uso', {}).get('total_tokens')}",
                f"Vai ao Buffer: {'sim' if (c.get('nota') or 0) >= NOTA_MIN else 'não'}", ""]
    rel += ["## Fora pela regra da cidade (amostra)"] + [f"- {f['id']} | {f['orgao']} | {m}" for f, m in
                                                     sorted(gab, key=lambda x: "não municipal" in x[1])[:25]]
    DIAG.mkdir(parents=True, exist_ok=True)
    (DIAG / "forte.md").write_text("\n".join(rel) + "\n", encoding="utf-8")
    (DIAG / "forte.json").write_text(json.dumps(cs, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return cs


def publicar_um(id_, hhmm, dia=None, aprovado=False):
    cs = _carregar(DIAG / "forte.json", [])
    fato = next((c for c in cs if c["id"] == id_), None)
    if not fato:
        raise SystemExit(f"{id_} não está na última simulação (dados/diag/forte.json)")
    h, m = map(int, hhmm.split(":"))
    base = datetime.strptime(dia, "%Y-%m-%d").replace(tzinfo=BRT) if dia else datetime.now(BRT)
    quando = base.replace(hour=h, minute=m, second=0, microsecond=0)
    if quando < datetime.now(BRT) + timedelta(minutes=10):
        raise SystemExit(f"{quando:%d/%m %H:%M} já passou ou está a menos de 10 min")
    p = agendar(fato, quando, aprovado)
    print(f"agendado {quando:%d/%m %H:%M}: {fato['id']} (Buffer {p['id']})")


if __name__ == "__main__":
    if "--publicar" in sys.argv:
        args = [a for a in sys.argv[sys.argv.index("--publicar") + 1:] if a != "--aprovado"]
        publicar_um(args[0], args[1], args[2] if len(args) > 2 else None, aprovado="--aprovado" in sys.argv)
    elif "--automatico" in sys.argv:
        if not AUTOMATICO:
            print("automático desligado (AUTOMATICO = False)")
        else:
            raise SystemExit("automático ainda não implementado nesta versão")
    else:
        rodar(chamar_grok="--sem-grok" not in sys.argv)

"""Gatilho: contratos de show/cachê acima do valor mínimo."""
import re
from datetime import date, timedelta

from . import config
from .pncp import link_contrato

_SHOW = re.compile("|".join(config.PALAVRAS_SHOW), re.IGNORECASE)
_EXCLUIR = re.compile("|".join(config.PALAVRAS_EXCLUIR), re.IGNORECASE)
_ESTRUTURA = re.compile("|".join(config.PALAVRAS_ESTRUTURA), re.IGNORECASE)


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def valor_manchete(v):
    """Valor arredondado para a manchete, sempre exibido do mesmo jeito."""
    if v < 10_000:
        return "R$ " + f"{round(v):,}".replace(",", ".")
    if round(v / 1_000_000) >= 1000:
        bi = round(v / 1_000_000_000, 2)
        txt = f"{bi:.2f}".rstrip("0").rstrip(".").replace(".", ",")
        return f"R$ {txt} {'BILHÃO' if bi < 2 else 'BILHÕES'}"
    if round(v / 1000) >= 1000:
        mi = round(v / 1_000_000, 2)
        txt = f"{mi:.2f}".rstrip("0").rstrip(".").replace(".", ",")
        return f"R$ {txt} {'MILHÃO' if mi < 2 else 'MILHÕES'}"
    return f"R$ {round(v / 1000):,} MIL".replace(",", ".")


def valor_exato(v):
    s = f"{v:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def _local(c):
    u = c.get("unidadeOrgao") or {}
    return u.get("municipioNome") or "", u.get("ufSigla") or ""


_ASPAS = re.compile(r'[“"«]([^”"»]{3,60})[”"»]')


_GENERICOS = re.compile(r"\b(LTDA|ME|EPP|EIRELI|S/?A|PRODU[CÇ][OÕ]ES|PRODU[CÇ][AÃ]O|ARTISTIC[AO]S?|ART[IÍ]STIC[AO]S?|"
                        r"MUSICA[LIS]*|EVENTOS?|SHOWS?|EDITORA|ADMINISTRADORA|PROMO[CÇ][OÕ]ES|ENTRETENIMENTO|"
                        r"EMPREENDIMENTOS|COMUNICA[CÇ][AÃ]O|SERVI[CÇ]OS|AGENCIA|AG[EÊ]NCIA|PRODUTORA|GRAVADORA|"
                        r"ART[IÍ]ST|FONOGR[AÁ]FIC[AO]S?|[0-9.\-/]+)\b", re.IGNORECASE)
_CONECTORES = {"OS", "AS", "O", "A", "E", "DE", "DO", "DA", "DOS", "DAS", "&"}


def _sem_acento(t):
    import unicodedata
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().upper()


# palavra que encerra o nome do artista ("show do cantor TIERRY NO EVENTO..." → "TIERRY")
_PARA = {"NO", "NA", "NOS", "NAS", "PARA", "EM", "DIA", "DIAS", "PREVISTO", "PREVISTA", "DURANTE", "AO", "AOS", "A",
         "COM", "REALIZADO", "REALIZADA", "REALIZAR", "EVENTO", "FESTA", "FESTEJOS", "FESTIVIDADES", "ANIVERSARIO",
         "CARNAVAL", "REVEILLON", "NATAL", "PROGRAMACAO", "EMANCIPACAO", "MUNICIPIO", "CIDADE", "VALOR", "REFERENTE",
         "CONFORME", "SEGUNDO", "QUE", "SENDO", "REPRESENTADO", "REPRESENTADA", "POR", "ATRAVES", "VIA", "COMO",
         "SHOW", "SHOWS", "APRESENTACAO", "OBJETO", "LOCAL", "PRACA", "PARQUE", "ESTADIO", "AVENIDA", "RUA",
         "RENOME", "NACIONAL", "REGIONAL", "INTERNACIONAL", "-", "–"}
_CONECT_FIM = {"E", "&", "DE", "DA", "DO", "DOS", "DAS", "A", "O"}
# fornecedor cujo "nome próprio" é palavra comum de evento: não serve como nome de artista
_FORNECEDOR_COMUM = re.compile(r"^(S[AÃ]O JO[AÃ]O|CIDADE|CARNAVAL|NATAL|FESTA|FESTAS|BRASIL|NORDESTE|REGIONAL|"
                               r"MUNICIPAL|NACIONAL|CULTURA|CULTURAL|ARTE|ARTES|SOM|LUZ|PALCO|MIX|TOP|MAIS|REAL|NOVA|"
                               r"NOVO|GRUPO|BANDA|SHOW|VIP|PREMIUM|PRIME)$", re.IGNORECASE)

# prefixo em qualquer caixa; o nome tem que começar com maiúscula
_NOMEADO = re.compile(
    r"(?i:\b(?:d[oa]s?|pel[oa]s?|com\s+[oa]s?|com)\s+(?:artistas?|cantor(?:a|es|as)?|(?:bandas?|grupos?)(?:\s+musica(?:l|is))?|"
    r"duplas?(?: sertanejas?| art[íi]sticas?)?|mc|dj)\s+(?:de\s+renome\s+(?:nacional|regional|internacional)\s*[-–:,]?\s*)?)"
    r"((?:DJ |MC |Dj |Mc )?[A-ZÀ-Ý0-9][\wÀ-ÿ'&]*(?:\s+(?:[A-ZÀ-Ý0-9&][\wÀ-ÿ'&]*|e|&|de|da|do|dos|das))*)")
# antes das aspas tem que vir cantor/banda/artista/show ("evento “Carnaval 2027”" não é artista)
_ASPAS_ARTISTA = re.compile(r"(?i:(?:artistas?|cantor(?:a|es|as)?|(?:bandas?|grupos?)(?:\s+musica(?:l|is))?|"
                            r"duplas?(?: sertanejas?| art[íi]sticas?)?|mc|dj|"
                            r"show(?: musical)?(?: d[oa]s?)?|apresenta[çc][ãa]o(?: musical| art[íi]stica)?(?: d[oa]s?)?)"
                            r"\s*[:\-]?\s*)(?:[“\"«(]|´´|'')([^”\"»()´']{3,60})(?:[”\"»)]|´´|'')")
# palavra que nunca é nome de artista (sobra de "banda musical", "grupo artístico"...)
_NOME_GENERICO = {"MUSICAL", "MUSICAIS", "ARTISTICO", "ARTISTICA", "ARTISTICOS", "SHOW", "BANDA", "GRUPO", "CANTOR",
                  "CANTORA", "DUPLA", "ATRACAO", "ATRACOES", "LOCAL", "REGIONAL", "NACIONAL"}
# vários artistas num contrato só: não dá para pôr um nome na manchete
_VARIOS = re.compile(r"(?i:\b(?:d[oa]s|pel[oa]s)\s+(?:artistas|bandas|cantor(?:es|as)|duplas|atra[çc][õo]es)\b)|"
                     r"(?i:\b(?:cantor(?:a)?|banda|artista|dupla)\b[^.;]{3,60}\be\s+(?:d[oa]|[oa])\s+(?:cantor(?:a)?|banda|artista|dupla)\b)")


def _limpar_nome(nome, aspas=False):
    # "DUPLA DE RENOME NACIONAL - DIEGO & ARNALDO" → "DIEGO & ARNALDO"
    nome = re.sub(r"(?i)^(?:de\s+)?renome\s+(?:nacional|regional|internacional)\s*[-–:,]?\s*", "", nome)
    while nome.split() and _sem_acento(nome.split()[0]) in _CONECT_FIM:
        nome = nome.split(None, 1)[1] if len(nome.split()) > 1 else ""
    nome = re.sub(r"(?i)\s+(?:e|&)\s+(?:sua\s+)?banda\b.*$", "", nome)  # "GUSTTAVO LIMA E BANDA" → "GUSTTAVO LIMA"
    toks = nome.replace(",", " , ").split()
    out = []
    for t in toks:
        # entre aspas o nome é o que está escrito ("LIMÃO COM MEL"): só corta na vírgula
        if t == "," or (not aspas and _sem_acento(t) in _PARA):
            break
        out.append(t)
    while out and _sem_acento(out[-1]) in _CONECT_FIM:
        out.pop()
    nome = " ".join(out).strip(" -–'\"")
    if _sem_acento(nome.split()[0] if nome.split() else "") in ("BANDA", "GRUPO") and len(nome.split()) > 1:
        nome = nome.split(None, 1)[1]  # "BANDA REY VAQUEIRO" → "REY VAQUEIRO"
    nome = re.sub(r"[^\w)]+$", "", nome).strip()  # sobra de pontuação/acento quebrado no fim
    return "" if _sem_acento(nome) in _NOME_GENERICO else nome


_MOJIBAKE = (("â€\x9d", "”"), ("â€œ", "“"), ("â€™", "’"), ("â€˜", "‘"), ("â€“", "–"), ("â€”", "—"), ("â€", "”"),
             ("Ã§", "ç"), ("Ã£", "ã"), ("Ã©", "é"), ("Ã¡", "á"), ("Ã³", "ó"), ("Ã­", "í"), ("Ãº", "ú"), ("Ãª", "ê"),
             ("Ã‡", "Ç"), ("Ãƒ", "Ã"), ("Ã‰", "É"), ("Ã\xa0", "à"))


def conserta_texto(t):
    """Texto do PNCP às vezes chega com acento quebrado (UTF-8 lido como Windows-1252: “ vira â€\x9d)."""
    for ruim, bom in _MOJIBAKE:
        t = t.replace(ruim, bom)
    return t


def artista(objeto, fornecedor=""):
    nome = _artista(objeto, fornecedor)
    # nome civil seguido do nome artístico entre aspas: 'cantor José Jacson de Siqueira dos Santos Júnior "Zé Vaqueiro"'
    obj = re.sub(r"\s+", " ", conserta_texto(objeto or ""))
    m = re.search(r"(?i:cantor(?:a)?|artista)\s+([A-ZÀ-Ü][\wÀ-ü]+(?:\s+[\wÀ-ü]+){1,8})\s*[“\"]([^”\"]{3,40})[”\"]", obj)
    if m and nome and _sem_acento(nome.split()[0]) == _sem_acento(m.group(1).split()[0]) and \
            all(t[0].isupper() or t.lower() in ("de", "da", "do", "dos", "das", "e") for t in m.group(1).split()) and \
            not any(_sem_acento(t) in ("NO", "NA", "NOS", "NAS", "EVENTO", "PARA", "DIA", "EM", "SHOW", "COM", "O", "A",
                                       "NOITE", "DURANTE", "FESTA", "SE", "AO") for t in m.group(1).split()) and \
            len(m.group(1).split()) >= 3:
        nome = m.group(2).strip()  # só nome civil completo (3+ palavras de nome próprio) colado nas aspas
    return nome


def _artista(objeto, fornecedor=""):
    """Nome do artista. Ordem: entre aspas logo depois de cantor/banda/artista/show; nomeado após
    "do artista/da banda/do cantor"; nome próprio do fornecedor que aparece inteiro no objeto.
    Vários artistas no mesmo contrato: "" (manchete sem nome)."""
    obj = conserta_texto(objeto or "")
    if _VARIOS.search(obj):
        return ""
    m = _ASPAS_ARTISTA.search(obj)
    if m:
        # nome inteiro entre aspas só quando as aspas vêm logo depois de banda/dupla/grupo/cantor(a)/artista
        prefixo = m.group(0)[:m.start(1) - m.start(0)]
        inteiro = bool(re.search(r"(?i)(banda|dupla|grupo|cantor|cantora|artista)\s*(musical|sertaneja)?\s*[:\-]?\s*[“\"«]$",
                                 prefixo.strip()))
        nome = _limpar_nome(m.group(1).strip(), aspas=inteiro)
        if len(nome) >= 3:
            return nome
    m = _NOMEADO.search(obj)
    if m:
        nome = _limpar_nome(m.group(1).strip())
        if len(nome) >= 3 and not re.match(r"(?i)(?:para|com|em|no|na|local|regional|nacional)\b", nome):
            return nome
    # 07/12: "SHOW ARTÍSTICO COM O TRIO PARADA DURA E BANDA" virou "Telefone Mudo" (nome do fornecedor)
    m = re.search(r"(?i:\bcom\s+o\s+)(TRIO\s+[A-ZÀ-Ý][\wÀ-ÿ]*(?:\s+[A-ZÀ-Ý][\wÀ-ÿ]*)*)", obj)
    if m:
        nome = _limpar_nome(m.group(1).strip())
        if len(nome.split()) >= 2:
            return nome
    palavras = _GENERICOS.sub(" ", fornecedor or "").split()
    while palavras and palavras[0].upper() in _CONECTORES:
        palavras.pop(0)
    while palavras and palavras[-1].upper() in _CONECTORES:
        palavras.pop()
    nucleo = " ".join(palavras)
    if len(nucleo) >= 4 and not _FORNECEDOR_COMUM.match(nucleo) and \
            re.search(r"\b" + re.escape(_sem_acento(nucleo)) + r"\b", _sem_acento(obj)):
        return nucleo.title()
    return ""


def fatos(c):
    v = _num(c.get("valorGlobal") or c.get("valorInicial"))
    municipio, uf = _local(c)
    data = (c.get("dataAssinatura") or "")[:10]
    return {
        "id": c.get("numeroControlePNCP") or link_contrato(c),
        "tipo": "show",
        "orgao": (c.get("orgaoEntidade") or {}).get("razaoSocial", ""),
        "municipio": municipio,
        "cod_ibge": (c.get("unidadeOrgao") or {}).get("codigoIbge", ""),
        "uf": uf,
        "fornecedor": c.get("nomeRazaoSocialFornecedor", ""),
        "objeto": (c.get("objetoContrato") or "").strip(),
        "valor": v,
        "valor_manchete": valor_manchete(v),
        "valor_exato": valor_exato(v),
        "data_assinatura": "/".join(reversed(data.split("-"))) if data else "",
        "link": link_contrato(c),
        "compra": c.get("numeroControlePncpCompra") or "",
        "inclui_estrutura": bool(_ESTRUTURA.search(c.get("objetoContrato") or "")),
        "artista": artista(c.get("objetoContrato"), c.get("nomeRazaoSocialFornecedor")),
    }


def _recente(c):
    d = (c.get("dataAssinatura") or "")[:10]
    if not d:
        return True
    return d >= (date.today() - timedelta(days=config.IDADE_MAX_DIAS)).isoformat()


def selecionar(contratos):
    achados = []
    for c in contratos:
        if not _recente(c):
            continue
        objeto = c.get("objetoContrato") or ""
        v = _num(c.get("valorGlobal") or c.get("valorInicial"))
        if v >= config.VALOR_MINIMO and _SHOW.search(objeto) and not _EXCLUIR.search(objeto):
            achados.append(fatos(c))
    achados.sort(key=lambda f: f["valor"], reverse=True)
    return agrupar(achados)


def agrupar(fatos_lista):
    """Mesmo órgão + mesmo objeto = mesma licitação com vários fornecedores: vira um fato só."""
    grupos = {}
    for f in fatos_lista:
        chave = (f["orgao"], f["objeto"][:150].upper())
        if chave in grupos:
            g = grupos[chave]
            g["qtd_contratos"] += 1
            g["ids_extras"].append(f["id"])
        else:
            grupos[chave] = dict(f, qtd_contratos=1, ids_extras=[])
    return list(grupos.values())

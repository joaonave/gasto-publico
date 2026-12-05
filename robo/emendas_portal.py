"""Emendas parlamentares pelo arquivo oficial de download do Portal da Transparência (sem chave).

Arquivo "por favorecido": autor, tipo de emenda (ex.: transferência especial = "emenda Pix"), favorecido,
natureza jurídica, município/UF e valor recebido, por mês. Usado no ranking e no cruzamento Pix × prefeitura.
"""
import csv
import io
import unicodedata
import zipfile

import requests

URL = "https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares/UNICO"


def _n(txt):
    t = unicodedata.normalize("NFKD", txt or "").encode("ascii", "ignore").decode()
    return " ".join(t.upper().replace(".", " ").split())


def _num(t):
    t = str(t or "").strip().replace(".", "").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return 0.0


def _col(cab, *trechos, evitar=()):
    """Acha a coluna cujo nome normalizado contém todos os trechos."""
    for c in cab:
        nc = _n(c)
        if all(t in nc for t in trechos) and not any(e in nc for e in evitar):
            return c
    return None


_ZIP = []


def _zip():
    """Zip do Portal baixado uma vez por execução (favorecidos e funções saem do mesmo arquivo)."""
    if not _ZIP:
        r = requests.get(URL, timeout=600, allow_redirects=True)
        r.raise_for_status()
        _ZIP.append(zipfile.ZipFile(io.BytesIO(r.content)))
    return _ZIP[0]


def _texto(z, nome):
    bruto = z.read(nome)
    try:
        return bruto.decode("utf-8-sig")
    except UnicodeDecodeError:
        return bruto.decode("latin-1")


def esfera(natureza):
    """Quem recebeu, pela natureza jurídica do favorecido (arquivo por favorecido do Portal).
    'municipal' = prefeitura, fundos e órgãos municipais; 'estadual'; 'estatal' = empresa pública ou de
    economia mista; 'privado' = empresa, associação, fundação privada, cooperativa, OS etc."""
    n = _n(natureza)
    if n in ("MUNICIPIO",) or ("MUNICIPAL" in n and any(t in n for t in ("PUBLIC", "AUTARQUIA", "ORGAO", "CONSORCIO"))):
        return "municipal"
    if "EMPRESA PUBLICA" in n or "ECONOMIA MISTA" in n:
        return "estatal"
    if n.startswith("ESTADO") or ("ESTADUAL" in n and any(t in n for t in ("PUBLIC", "AUTARQUIA", "ORGAO"))):
        return "estadual"
    if "CONSORCIO PUBLICO" in n or "FEDERAL" in n:
        return "outro_publico"
    if not n or n == "SEM INFORMACAO":
        return "sem_informacao"
    if "SERVICO SOCIAL AUTONOMO" in n or "ORGANIZACAO INTERNACIONAL" in n:
        return "outro"
    return "privado"


def baixar_funcoes(desde=2020):
    """Arquivo principal (uma linha por emenda × localidade × ação): função e subfunção do gasto.
    Valor pago = pago no ano + restos a pagar pagos. Localidade é onde o recurso foi aplicado (não
    necessariamente a prefeitura)."""
    leitor = csv.DictReader(io.StringIO(_texto(_zip(), "EmendasParlamentares.csv")), delimiter=";")
    out = []
    for ln in leitor:
        ano = "".join(ch for ch in (ln.get("Ano da Emenda") or "") if ch.isdigit())[:4]
        if not ano or int(ano) < desde:
            continue
        cod = (ln.get("Código Município IBGE") or "").strip()
        out.append({
            "ano": ano, "tipo": (ln.get("Tipo de Emenda") or "").strip(),
            "autor": (ln.get("Nome do Autor da Emenda") or "").strip(),
            "cod_ibge": cod if len(cod) == 7 and cod.isdigit() else "",
            "localidade": (ln.get("Localidade de aplicação do recurso") or "").strip(),
            "funcao": (ln.get("Nome Função") or "").strip(), "subfuncao": (ln.get("Nome Subfunção") or "").strip(),
            "codigo": (ln.get("Código da Emenda") or "").strip(), "acao": (ln.get("Nome Ação") or "").strip(),
            "empenhado": _num(ln.get("Valor Empenhado")),
            "pago": _num(ln.get("Valor Pago")) + _num(ln.get("Valor Restos A Pagar Pagos")),
        })
    print(f"  emendas com função ({desde}+): {len(out)}")
    return out


def baixar():
    z = _zip()
    nomes = [n for n in z.namelist() if n.lower().endswith(".csv")]
    print(f"  arquivos no zip: {nomes}")
    principal = next((n for n in nomes if "PorFavorecido" in n), max(nomes, key=lambda n: z.getinfo(n).file_size))
    print(f"  usando: {principal}")
    leitor = csv.DictReader(io.StringIO(_texto(z, principal)), delimiter=";")
    cab = leitor.fieldnames or []
    print(f"  colunas emendas: {cab}")
    c = {
        "codigo": _col(cab, "CODIGO", "EMENDA"),
        "ano": _col(cab, "ANO"),
        "tipo": _col(cab, "TIPO", "EMENDA"),
        "autor": _col(cab, "NOME", "AUTOR"),
        "municipio": _col(cab, "MUNICIPIO", evitar=("CODIGO",)),
        "uf": _col(cab, "UF", evitar=("CODIGO", "FAVORECIDO")) or _col(cab, "UF", evitar=("CODIGO",)),
        "localidade": _col(cab, "LOCALIDADE"),
        "funcao": _col(cab, "NOME", "FUNCAO", evitar=("SUB",)),
        "pago": _col(cab, "VALOR", "RECEBIDO") or _col(cab, "VALOR", "PAGO", evitar=("RESTOS",)),
        "favorecido": _col(cab, "FAVORECIDO", evitar=("CODIGO", "TIPO", "UF", "MUNICIPIO")),
        "cod_favorecido": _col(cab, "CODIGO", "FAVORECIDO"),
        "empenhado": _col(cab, "VALOR", "EMPENHADO"),
        "natureza": _col(cab, "NATUREZA"),
        "tipo_favorecido": _col(cab, "TIPO", "FAVORECIDO"),
    }
    print(f"  mapeamento: {c}")
    linhas = []
    for ln in leitor:
        reg = {k: (ln.get(v) or "").strip() if v else "" for k, v in c.items()}
        reg["pago"] = _num(reg["pago"])
        reg["empenhado"] = _num(reg["empenhado"])
        reg["ano_mes"] = reg["ano"]
        reg["ano"] = "".join(ch for ch in reg["ano"] if ch.isdigit())[:4]
        if reg["codigo"]:
            linhas.append(reg)
    print(f"  emendas no arquivo: {len(linhas)}")
    return linhas

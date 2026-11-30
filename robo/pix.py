"""Emenda Pix (transferência especial: dinheiro no caixa da prefeitura sem finalidade definida) × gasto da prefeitura.

Narrativa: prefeitura recebeu Pix de emenda e contratou show/publicidade/compra inusitada, numa cidade sem esgoto.
São dois fatos oficiais lado a lado; o post não afirma que o mesmo dinheiro pagou o show.
"""
import re
import unicodedata
from datetime import datetime

MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
JANELA_MESES = 11  # índice guarda 12 meses; o post usa só a janela curta abaixo
ANTES_MESES = 2  # Pix pago no mês do contrato ou até 2 meses antes (12 meses era longe demais p/ ligar ao gasto)
PIX_MIN = 100_000


def _n(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s.upper()).strip()


def _mes_menos(am, k):
    a, m = int(am[:4]), int(am[4:6])
    t = a * 12 + (m - 1) - k
    return f"{t // 12}{t % 12 + 1:02d}"


def indice(linhas, hoje=None):
    """{(MUNICIPIO, UF): {autor: {"AAAAMM": pago}}} dos Pix pagos nos últimos 12 meses a municípios."""
    hoje = hoje or datetime.now()
    desde = _mes_menos(hoje.strftime("%Y%m"), JANELA_MESES)
    idx = {}
    for r in linhas:
        if "ESPECIA" not in (r.get("tipo") or "").upper() or (r.get("natureza") or "") != "Município":
            continue
        am = str(r.get("ano_mes") or "")
        if len(am) < 6 or am < desde or not (r.get("pago") or 0) > 0:
            continue
        k = (_n(r.get("municipio")), r.get("uf"))
        a = idx.setdefault(k, {}).setdefault(r["autor"], {})
        a[am[:6]] = a.get(am[:6], 0.0) + r["pago"]
    return idx


def anexar(f, idx, cadastro):
    """Anexa o maior Pix pago à cidade no mês do contrato ou até ANTES_MESES antes (Pix depois do contrato não conta)."""
    from .emendas import norm
    if not re.match(r"^(MUNIC[IÍ]PIO|PREFEITURA)( MUNICIPAL)? D[EOA]S? ", (f.get("orgao") or "").upper()):
        return  # só prefeitura: câmara/consórcio não recebem a emenda Pix
    m = re.match(r"\d{2}/(\d{2})/(\d{4})", f.get("data_assinatura") or "")
    autores = idx.get((_n(f.get("municipio")), f.get("uf")))
    if not m or not autores:
        return
    cm = m.group(2) + m.group(1)
    janela = {_mes_menos(cm, k) for k in range(ANTES_MESES + 1)}
    perto = {}
    for autor, meses in autores.items():
        ms = {am: v for am, v in meses.items() if am in janela and v > 0}
        if ms:
            perto[autor] = ms
    if not perto:
        return
    autor, ms = max(perto.items(), key=lambda kv: sum(kv[1].values()))
    total = sum(ms.values())
    if total < PIX_MIN:
        return
    cad = cadastro.get(norm(autor))
    if not cad:
        return
    f["pix"] = {"autor": f"{cad.get('cargo', '')} {cad.get('nome', autor)} ({cad.get('partido', '')}-{cad.get('uf', '')})".strip(),
                "total": total, "mes_ini": min(ms), "mes": max(ms), "mes_contrato": cm}


def mes_extenso(am, ano_atual):
    m = MESES[int(am[4:6]) - 1]
    return m if int(am[:4]) == ano_atual else f"{m} de {am[:4]}"

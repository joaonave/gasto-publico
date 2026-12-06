"""Dados oficiais do município para o 1º comentário: IDHM (PNUD via IBGE Cidades) e saneamento (IBGE, Censo 2022).

Consulta por município, só para os posts do dia, com cache em dados/municipios.json.
Tabelas verificadas em 26/11/2026: SIDRA 6909 (água), 7555 (esgoto), IBGE Cidades pesquisa 10111 (IDHM).
"""
import json
from pathlib import Path

import requests

SIDRA = "https://apisidra.ibge.gov.br/values"
CIDADES = "https://servicodados.ibge.gov.br/api/v1/pesquisas/10111/resultados/{cod}"
IDHM_IND = 329756
# % dos moradores (variável 1000382), total de idade (c58/95253) e cor (c86/95251)
AGUA = "/t/6909/n6/{cod}/v/1000382/p/2022/c301/31471/c1817/72125/c58/95253/c86/95251"  # rede geral de distribuição
ESGOTO = "/t/7555/n6/{cod}/v/1000382/p/2022/c11558/46290/c58/95253/c86/95251"           # rede geral, pluvial ou fossa ligada à rede
# fossa rudimentar ou buraco, vala, rio/lago/córrego/mar, sem banheiro nem sanitário
PRECARIO = "/t/7555/n6/{cod}/v/1000382/p/2022/c11558/72113,92858,72114,92861/c58/95253/c86/95251"


def faixa_idhm(v):
    # faixas do PNUD/Atlas Brasil
    return ("muito baixo" if v < 0.5 else "baixo" if v < 0.6 else "médio" if v < 0.7
            else "alto" if v < 0.8 else "muito alto")


def _num(t):
    t = str(t).strip().replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None  # "-", "X" (sigilo), "..."


def _sidra(caminho, cod):
    """Soma as linhas de valor (uma por categoria pedida)."""
    r = requests.get(SIDRA + caminho.format(cod=cod), timeout=60)
    r.raise_for_status()
    vals = [_num(l["V"]) for l in r.json()[1:]]
    vals = [v for v in vals if v is not None]
    return round(sum(vals), 2) if vals else None


def _idhm(cod):
    r = requests.get(CIDADES.format(cod=cod), timeout=60)
    r.raise_for_status()
    for ind in r.json():
        if ind.get("id") == IDHM_IND and ind.get("res"):
            return _num(ind["res"][0]["res"].get("2010"))
    return None


class Municipios:
    def __init__(self, arq: Path):
        self.arq = arq
        self.cache = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}

    def dados(self, cod):
        cod = str(cod or "")[:7]
        if len(cod) != 7:
            return {}
        if cod in self.cache and "precario" in self.cache[cod]:
            return self.cache[cod]
        d = {}
        for chave, fn in (("idhm", lambda: _idhm(cod)), ("agua", lambda: _sidra(AGUA, cod)),
                          ("esgoto", lambda: _sidra(ESGOTO, cod)), ("precario", lambda: _sidra(PRECARIO, cod))):
            try:
                v = fn()
                if v is not None:
                    d[chave] = v
            except Exception as e:  # noqa: BLE001
                print(f"  município {cod}: {chave} indisponível ({str(e)[:80]})")
        if d:
            self.cache[cod] = d
        return d

    def salvar(self):
        self.arq.parent.mkdir(parents=True, exist_ok=True)
        self.arq.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")


def _pct(v):
    return f"{v:.1f}".replace(".", ",") + "%"


# Censo 2022, Brasil (SIDRA 7555 e 6909): % dos moradores
BRASIL = {"sem_esgoto": 37.5, "precario": 23.5, "sem_agua": 17.1}
# só entra no post o que é bem pior que o país
CORTE = {"esgoto": 50, "precario": 35, "agua": 30}


def comentario(f, d, populacao=None, hom=None, anos_hom=""):
    """Texto do 1º comentário (sem o link): o dado que choca primeiro. Vazio se não houver dado.
    hom = (taxa por 100 mil/ano, vezes a média do país, óbitos no período)."""
    if not f.get("municipio") or not (d or hom):
        return ""
    d = d or {}
    choque = []  # (gravidade, linha)
    # cidade pequena oscila: exige 15+ óbitos no período e mostra o número absoluto
    if hom and hom[1] >= 1.5 and hom[2] >= 15:
        vezes = f"{hom[1]:.1f}".replace(".", ",")
        choque.append((hom[1] * 40, f"🔪 {hom[2]} homicídios em {anos_hom}: {hom[0]:.0f} por 100 mil hab./ano, "
                       f"{vezes}x a média do país (DataSUS)"))
    # só o que é pior que o Brasil, com a média nacional ao lado (nunca dado positivo como se fosse grave)
    if "esgoto" in d:
        sem = 100 - d["esgoto"]
        if sem >= CORTE["esgoto"] and not (f.get("pix") and f.get("sem_esgoto", 0) >= CORTE["esgoto"]):  # já está no post
            choque.append((sem, f"🚽 {_pct(sem)} dos moradores sem rede de esgoto (Brasil: {_pct(BRASIL['sem_esgoto'])})"))
    if d.get("precario", 0) >= CORTE["precario"]:
        choque.append((d["precario"], f"💩 {_pct(d['precario'])} em fossa rudimentar, vala, rio ou sem banheiro "
                                      f"(Brasil: {_pct(BRASIL['precario'])})"))
    if "agua" in d:
        sem = 100 - d["agua"]
        if sem >= CORTE["agua"]:
            choque.append((sem, f"🚱 {_pct(sem)} sem água da rede geral (Brasil: {_pct(BRASIL['sem_agua'])})"))
    linhas = [f"📊 {f['municipio'].upper()} ({f.get('uf', '')})"]
    linhas += [l for _, l in sorted(choque, key=lambda x: -x[0])]
    if any(("🚽" in l or "💩" in l or "🚱" in l) for _, l in choque):
        linhas.append("(IBGE, Censo 2022)")
    if "idhm" in d:
        linhas.append(f"IDHM {d['idhm']:.3f}".replace(".", ",") + f", {faixa_idhm(d['idhm'])} (PNUD, 2010)")
    if populacao:
        linhas.append(f"População: {populacao:,}".replace(",", ".") + " (IBGE)")
    return "\n".join(linhas) if len(linhas) > 1 else ""


def _sidra_todos(caminho):
    """Uma chamada para os 5.570 municípios (n6/all). Soma as categorias pedidas por município."""
    r = requests.get(SIDRA + caminho.replace("/n6/{cod}", "/n6/all"), timeout=600)
    r.raise_for_status()
    linhas = r.json()[1:]
    out = {}
    for l in linhas:
        v = _num(l["V"])
        if v is not None:
            out[l["D1C"]] = round(out.get(l["D1C"], 0) + v, 2)
    return out


def preencher_tudo(arq=None):
    """Censo 2022 (água, esgoto, precário) e IDHM para TODAS as cidades, no mesmo cache que os posts usam.
    QA: as cidades que já estavam no cache (buscadas uma a uma) têm de bater com a busca em lote."""
    from pathlib import Path as _P
    raiz = _P(__file__).resolve().parent.parent
    arq = arq or raiz / "dados" / "municipios.json"
    m = Municipios(arq)
    lote = {k: _sidra_todos(c) for k, c in (("agua", AGUA), ("esgoto", ESGOTO), ("precario", PRECARIO))}
    idhm = json.loads((raiz / "dados" / "indicadores" / "idhm.json").read_text(encoding="utf-8"))["idhm"]
    diverg, novos = [], 0
    for chave, d in lote.items():
        for cod, v in d.items():
            antigo = m.cache.get(cod, {}).get(chave)
            if antigo is not None and abs(antigo - v) > 0.05:
                diverg.append((cod, chave, antigo, v))
    if diverg:
        print(f"QA FALHOU: {len(diverg)} divergências entre busca individual e em lote, ex.: {diverg[:5]}. Nada gravado.")
        return False
    for cod in set().union(*lote.values()):
        c = m.cache.setdefault(cod, {})
        novos += "esgoto" not in c
        for chave in lote:
            if cod in lote[chave] and 0 <= lote[chave][cod] <= 100.5:
                c[chave] = lote[chave][cod]
        if "idhm" not in c and idhm.get(cod):
            c["idhm"] = idhm[cod]
    m.salvar()
    print(f"Saneamento Censo 2022: {len(m.cache)} cidades no cache ({novos} novas); "
          + ", ".join(f"{k}: {len(v)}" for k, v in lote.items()) + "; QA: 0 divergências", flush=True)
    return True

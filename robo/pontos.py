"""Sistema de pontos: decide o que vira post no dia.

Nota = tamanho relativo + indício + interesse do público.
- Tamanho relativo: R$ por habitante do município (IBGE). Contrato de R$ 400 mil em cidade de
  8 mil habitantes pesa mais que em BH.
- Indício: sinais que se somam (sem licitação, prefeitura que recebeu emenda Pix, cidade sem esgoto...).
- Interesse: peso por categoria. Começa igual para todas; depois é ajustado pelo engajamento (Buffer).
Depois da nota, valem os limites por categoria e o teto do dia.
"""
import json
import re
import unicodedata
from pathlib import Path

import requests

# mix (05/12/2026): show não dá audiência → no máximo 1 por dia; substância: quem recebe e para que área
LIMITE_DIA = {"show": 1, "midia": 3, "inusitada": 3, "ranking": 1, "favorecido": 2, "area": 1, "consolidado": 1}
TETO_DIA = 2   # 27/12 (João): 2 por dia no automático (antes 6, desde 07/12); o resto ele posta à mão
INTERESSE = {"show": 1, "midia": 1, "inusitada": 1, "ranking": 99, "favorecido": 50, "area": 50, "consolidado": 60}
SEM_COMPLEMENTO = {"show", "consolidado"}  # categoria que não completa vaga além do limite
# PROPOSTA (aguarda o ok do João): com teto 2, ranking/área/quem recebe (nota 50–99) sempre venciam show e
# publicidade (nota até ~15). Reserva 1 vaga do dia para contrato de prefeitura, com emenda Pix na frente.
CONTRATOS = {"show", "midia", "inusitada"}
VAGAS_CONTRATO = 1

IBGE_MUN = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"
IBGE_POP = ("https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos/-1/variaveis/9324"
            "?localidades=N6[all]")
_SEM_LICITACAO = re.compile(r"inexigibilidade|inexig[íi]vel|dispensa de licita", re.IGNORECASE)


def _n(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return " ".join(t.upper().split())


def categoria(f):
    t = f.get("tipo", "")
    return next((c for c in LIMITE_DIA if t.startswith(c)), "show")


class Populacao:
    def __init__(self, arq: Path):
        self.por_cod, self.por_nome = {}, {}
        try:
            if arq.exists():
                d = json.loads(arq.read_text(encoding="utf-8"))
            else:
                d = self._baixar()
                arq.parent.mkdir(parents=True, exist_ok=True)
                arq.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            self.por_cod = d["por_cod"]
            self.por_nome = d["por_nome"]
            print(f"  população IBGE: {len(self.por_cod)} municípios")
        except Exception as e:  # noqa: BLE001
            print(f"  população IBGE indisponível: {e}")

    @staticmethod
    def _baixar():
        pop = {}
        dados = requests.get(IBGE_POP, timeout=120).json()
        for serie in dados[0]["resultados"][0]["series"]:
            valores = [v for v in serie["serie"].values() if str(v).isdigit()]
            if valores:
                pop[str(serie["localidade"]["id"])] = int(valores[-1])
        nomes = {}
        for m in requests.get(IBGE_MUN, timeout=120).json():
            try:
                uf = (m.get("microrregiao") or {})["mesorregiao"]["UF"]["sigla"]
            except (KeyError, TypeError):
                uf = m["regiao-imediata"]["regiao-intermediaria"]["UF"]["sigla"]
            nomes[f"{_n(m['nome'])}|{uf}"] = str(m["id"])
        return {"por_cod": pop, "por_nome": nomes}

    def cod(self, f):
        cod = str(f.get("cod_ibge") or "")[:7]
        if not cod and f.get("municipio") and f.get("uf"):
            cod = self.por_nome.get(f"{_n(f['municipio'])}|{f['uf']}", "")
        return cod

    def de(self, f):
        return self.por_cod.get(self.cod(f))


def nota(f, pop):
    cat = categoria(f)
    pontos = INTERESSE.get(cat, 1)
    # tamanho relativo
    hab = pop.de(f) if pop else None
    if hab:
        por_hab = f["valor"] / hab
        f["por_habitante"] = por_hab
        pontos += 3 if por_hab >= 10 else 2 if por_hab >= 2 else 1 if por_hab >= 0.5 else 0
    # indícios
    if _SEM_LICITACAO.search(f.get("objeto", "")):
        pontos += 1
    if f.get("qtd_contratos", 1) > 1:
        pontos += 1
    # público: artista identificado dá busca e engajamento; MC (funk) mais ainda
    if f.get("artista"):
        pontos += 2
        if re.search(r"\bMC\b", f["artista"], re.IGNORECASE):
            pontos += 2
    elif categoria(f) == "show" and re.search(r"\bMC\b", f.get("fornecedor", ""), re.IGNORECASE):
        pontos += 3
    if f.get("pix"):  # prefeitura recebeu emenda Pix e gastou nisso
        pontos += 3
        if f.get("sem_esgoto", 0) >= 50:
            pontos += 2
    f["nota"] = pontos
    return pontos


def escolher(candidatos, estado, hoje, pop):
    """Aplica a nota, os limites por categoria e o teto do dia (somando as execuções do dia)."""
    if estado.get("pub_dia") != hoje:
        estado["pub_dia"], estado["pub_qtd"], estado["pub_cat"] = hoje, 0, {}
    usados = estado.setdefault("pub_cat", {})
    for f in candidatos:
        nota(f, pop)
    # vaga reservada para contrato (show/publicidade/compra), Pix primeiro; sem contrato, a vaga volta ao resto
    reserva = []
    falta = min(VAGAS_CONTRATO - sum(usados.get(c, 0) for c in CONTRATOS), TETO_DIA - estado["pub_qtd"])
    contratos = [f for f in candidatos if categoria(f) in CONTRATOS and f["nota"] > 0]
    for f in sorted(contratos, key=lambda f: (not f.get("pix"), -f["nota"], -f["valor"])):
        if len(reserva) >= falta:
            break
        cat = categoria(f)
        if usados.get(cat, 0) + sum(1 for e in reserva if categoria(e) == cat) < LIMITE_DIA.get(cat, 2):
            reserva.append(f)
    teto = TETO_DIA - len(reserva)
    escolhidos = []
    for f in sorted(candidatos, key=lambda f: (-f["nota"], -f["valor"])):
        cat = categoria(f)
        if estado["pub_qtd"] + len(escolhidos) >= teto:
            break
        if f in reserva:
            continue
        ja = usados.get(cat, 0) + sum(1 for e in escolhidos + reserva if categoria(e) == cat)
        if ja < LIMITE_DIA.get(cat, 2):
            escolhidos.append(f)
    # volume: se os limites por categoria deixaram vaga no teto, completa com as maiores notas restantes
    for f in sorted(candidatos, key=lambda f: (-f["nota"], -f["valor"])):
        if estado["pub_qtd"] + len(escolhidos) >= teto:
            break
        cat = categoria(f)
        ja = usados.get(cat, 0) + sum(1 for e in escolhidos + reserva if categoria(e) == cat)
        if cat in SEM_COMPLEMENTO:
            continue
        if f not in escolhidos and f not in reserva and f["nota"] > 0 and ja < 2 * LIMITE_DIA.get(cat, 2):
            escolhidos.append(f)  # completa, até o dobro do limite
    escolhidos += reserva
    # intercala categorias na ordem de publicação
    fila, restantes = [], list(escolhidos)
    while restantes:
        vistos_cat = set()
        for f in list(restantes):
            c = categoria(f)
            if c not in vistos_cat:
                fila.append(f)
                vistos_cat.add(c)
                restantes.remove(f)
    return fila


def registrar(estado, publicados):
    for f in publicados:
        c = categoria(f)
        estado["pub_cat"][c] = estado["pub_cat"].get(c, 0) + 1
        estado["pub_qtd"] += 1

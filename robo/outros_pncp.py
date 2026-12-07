"""Outros gatilhos do PNCP (mesma coleta dos shows): publicidade/mídia e compras inusitadas."""
import re

from .shows import _num, _recente, agrupar, fatos as fatos_base, valor_manchete

MIDIA = re.compile(r"publicidade|propaganda|veicula[çc][ãa]o|divulga[çc][ãa]o institucional|"
                   r"ag[êe]ncia de (publicidade|propaganda|comunica)|m[íi]dia (digital|impressa|televisiva)|"
                   r"impulsionamento|inser[çc][õo]es (em|na|no) (r[áa]dio|tv|televis)", re.IGNORECASE)
MIDIA_EXCLUIR = re.compile(r"publica[çc][ãa]o (de|em) (atos|editais|extratos)|di[áa]rio oficial|"
                           r"imprensa oficial|publica[çc][õo]es legais|diagrama[çc]|publica[çc][ãa]o de textos|avisos?\b|licita[çc]|"
                           r"publica[çc][ãa]o legal|editais|balan[çc]o", re.IGNORECASE)
MIDIA_MIN = 300_000

INUSITADAS = {
    "LAGOSTA": r"lagosta", "CAMARÃO": r"camar[ãa]o", "VINHO": r"\bvinhos?\b", "ESPUMANTE": r"espumante|champanhe",
    "UÍSQUE": r"whisk(e)?y|u[íi]sque", "CAVIAR": r"caviar", "PICANHA": r"picanha", "FILÉ MIGNON": r"fil[ée] mignon",
    "BACALHAU": r"bacalhau", "JOIAS": r"\bjoias?\b", "CARRO BLINDADO": r"(ve[íi]culo|carro|autom[óo]vel|caminhonete|suv)s? blindad", "HELICÓPTERO": r"helic[óo]ptero",
    "IATE": r"\biate\b", "JATINHO": r"jatinho|aeronave executiva",
}
INUSITADA_MIN = 20_000
INUSITADA_EXCLUIR = re.compile(r"seguran[çc]a p[úu]blica|pol[íi]cia|resgate|samu|bombeiro|"
                               r"merenda|alimenta[çc][ãa]o escolar|PNAE|hospital|\bobras?\b|reforma|engenharia|clube|constru[çc]|"
                               r"passeio|roteiro|tur[íi]stic|excurs|viagem|vinagre|cor vinho|vinho \(cor\)|detergente|"
                               r"aerom[ée]dic|defesa civil|alisadora|brinquedo|g[êe]neros aliment|cesta b[áa]sica|"
                               r"uniforme|tecido|cadeira|poltrona|tinta|"
                               # casos reais (semana 23-29/11): covo para pescar lagosta (Conde-BA), "Festa da Lagosta"
                               # (Marataízes), evento "Uma Joia de Natal" e produtora "Joia Rara" (Guaporé, Catanduvas),
                               # banda "Brega & Vinho" (Araci), "Estrada do Vinho" (Bento Gonçalves), IG de vinhos
                               # (Encruzilhada do Sul), antiespumante (SAAE), bateria/treino de helicóptero, "região do Iate"
                               r"armadilha|\bcovos?\b|pesqueir|\bpesca|captura|festa|festival|apresenta[çc][ãa]o art|"
                               r"apresenta[çc][ãa]o music|\bbandas?\b|cantor|\bdupla\b|\bshows?\b|produ[çc][õo]es musica|"
                               r"joia de natal|estrada|rodovia|recapeamento|pavimenta|indica[çc][ãa]o geogr|antiespumante|"
                               r"bateria|treinamento|\bpilotos?\b|apoio t[ée]cnico|regi[ãa]o do iate|cercamento|"
                               r"suco|n[ée]ctar", re.IGNORECASE)  # "Roteiro do Vinho" é passeio, não compra de vinho
# No item basta citar a coisa: "Locação de veículo esportivo (SUV)... blindado" (Macaíba) é carro blindado
# (locação mensal conta: unidade "mês" não descarta carro blindado)
ITEM_RX = {"CARRO BLINDADO": r"^(?=.*\b(ve[íi]culo|carro|suv|caminhonete|autom[óo]vel|sedan|pick.?up)).*blindad"}


def _orgao(f):
    o = f["orgao"].upper()
    if o.startswith("MUNICIPIO DE "):
        return f"PREFEITURA DE {o[len('MUNICIPIO DE '):]} ({f['uf']})"
    # 07/12: "SECRETARIA MUNICIPAL DE COMUNICACAO SOCIAL FECHA..." saiu sem a cidade (QA segurou Mossoró).
    # Órgão municipal que não traz o nome da cidade ganha "DE CIDADE (UF)"; quem traz ganha só a UF.
    from .redacao import _sem_acento, eh_municipal
    cidade = (f.get("municipio") or "").upper()
    uf = f" ({f['uf']})" if f.get("uf") else ""
    if cidade and eh_municipal(o) and _sem_acento(cidade) not in _sem_acento(o):
        return f"{o} DE {cidade}{uf}"
    return f"{o}{uf}" if eh_municipal(o) else o


def selecionar(contratos):
    saida = []
    for c in contratos:
        if not _recente(c):
            continue
        obj = c.get("objetoContrato") or ""
        v = _num(c.get("valorGlobal") or c.get("valorInicial"))
        if v >= MIDIA_MIN and MIDIA.search(obj) and not MIDIA_EXCLUIR.search(obj):
            f = fatos_base(c)
            f.update(tipo="midia", contexto="Contrato de publicidade/propaganda do poder público (valor é o teto).")
            saida.append(f)
            continue
        if v >= INUSITADA_MIN and not INUSITADA_EXCLUIR.search(obj):
            for item, rx in INUSITADAS.items():
                if re.search(rx, obj, re.IGNORECASE):
                    f = fatos_base(c)
                    f.update(tipo="inusitada", item=item, item_rx=rx,
                             manchete_padrao=f"CONTRATO DE {valor_manchete(v)} DA {_orgao(f)} INCLUI {item}",
                             contexto=f"Contrato cujo objeto inclui {item.lower()}.")
                    saida.append(f)
                    break
    saida.sort(key=lambda f: f["valor"], reverse=True)
    saida = agrupar(saida)
    for f in saida:
        remanchetar(f)
    return saida


def remanchetar(f):
    """Manchete de mídia/inusitada a partir do fato (o acervo guarda a manchete antiga; refaz com a regra atual)."""
    if f.get("tipo") == "midia":
        n = f.get("qtd_contratos", 1)
        vm = valor_manchete(f["valor"])
        f["manchete_padrao"] = (f"{_orgao(f)} FECHA {n} CONTRATOS DE PUBLICIDADE DE ATÉ {vm} CADA" if n > 1
                                else f"{_orgao(f)} FECHA CONTRATO DE PUBLICIDADE DE ATÉ {vm}")
    elif f.get("tipo") == "inusitada" and f.get("item"):
        f["manchete_padrao"] = f"CONTRATO DE {valor_manchete(f['valor'])} DA {_orgao(f)} INCLUI {f['item']}"
    return f

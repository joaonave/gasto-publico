"""Verificador das respostas do Grok: cada regra do canal vira teste."""
from collections import Counter

from robo import grok, verificar

SHOW = grok._fato("pncp:x-1", "contrato_show", "MUNICIPIO DE VICOSA (RN) – show de Leo Magalhães", 500_000,
                  "contratado", "https://pncp.gov.br/app/contratos/1/2026/42", "PNCP", data="24/11/2026",
                  partido="MDB", numeros={"por_morador": 59.17, "populacao": 8450})
MIDIA = grok._fato("pncp:x-2", "contrato_midia", "Publicidade", 1_500_000, "contratado", "", "PNCP",
                   partido="PL", valor_e_teto=True)
MUN = grok._fato("mun:2414902", "indicador_municipio", "Indicadores", None, "indicador", "", "IBGE",
                 numeros={"pct_sem_esgoto": 80.4, "br_pct_sem_esgoto": 37.5})
EMENDA = grok._fato("emenda:autor:FULANO:2026", "emenda_autor", "Dep. Fulano", 36_123_456.78, "pago", "", "Portal",
                    partido="PT")
BASE = {f["id"]: f for f in (SHOW, MIDIA, MUN, EMENDA)}


def motivos(texto, fatos, contagem=None):
    return verificar.verificar({"texto": texto, "fatos": fatos}, BASE, contagem if contagem is not None else Counter())


def test_resposta_correta_passa():
    assert motivos("Viçosa (RN) contratou show de R$ 500 mil. Dá R$ 59,17 por morador, numa cidade "
                   "onde 80,4% não têm esgoto (Brasil: 37,5%).", ["pncp:x-1", "mun:2414902"]) == []


def test_contrato_nao_e_pagamento():
    assert any("pagou" in m for m in motivos("A prefeitura pagou R$ 500 mil no show.", ["pncp:x-1"]))


def test_emenda_paga_pode_dizer_pagou():
    assert motivos("Foram pagos R$ 36,1 milhões em emendas dele este ano.", ["emenda:autor:FULANO:2026"]) == []


def test_numero_inventado_reprova():
    assert any("número sem fato" in m for m in motivos("Show de R$ 600 mil.", ["pncp:x-1"]))
    assert any("número sem fato" in m for m in motivos("Show de R$ 500 mil e 90% sem esgoto.", ["pncp:x-1", "mun:2414902"]))


def test_arredondamento_honesto_passa():
    assert motivos("Emendas pagas: R$ 36 milhões.", ["emenda:autor:FULANO:2026"]) == []
    assert motivos("Emendas pagas: R$ 36.123.456,78.", ["emenda:autor:FULANO:2026"]) == []


def test_forma():
    assert any("@" in m for m in motivos("@prefeitura contratou R$ 500 mil.", ["pncp:x-1"]))
    assert any("CAIXA ALTA" in m for m in motivos("PREFEITURA CONTRATA SHOW DE R$ 500 MIL", ["pncp:x-1"]))
    assert any("280" in m for m in motivos("Contratou R$ 500 mil. " + "a" * 280, ["pncp:x-1"]))
    assert any("link" in m for m in motivos("Contratou R$ 500 mil https://pncp.gov.br", ["pncp:x-1"]))
    assert any("acusação" in m for m in motivos("Contratou R$ 500 mil, um esquema.", ["pncp:x-1"]))
    assert any("sem fato" in m for m in motivos("Texto qualquer.", []))
    assert any("não está na base" in m for m in motivos("Texto.", ["pncp:inventado"]))


def test_publicidade_e_teto():
    assert any("até" in m for m in motivos("Contrato de publicidade de R$ 1,5 milhão.", ["pncp:x-2"]))
    assert motivos("Contrato de publicidade de até R$ 1,5 milhão.", ["pncp:x-2"]) == []


def test_equilibrio_entre_partidos():
    c = Counter({"MDB": 3, "PL": 1, "PT": 1})
    assert any("equilíbrio" in m for m in motivos("Contratou R$ 500 mil.", ["pncp:x-1"], c))
    c = Counter({"MDB": 1, "PL": 2, "PT": 2})
    assert motivos("Contratou R$ 500 mil.", ["pncp:x-1"], c) == []
    assert c["MDB"] == 2  # aprovada entra na contagem


def test_ano_e_data_nao_sao_numeros_de_valor():
    assert motivos("Em 2026, contrato de R$ 500 mil assinado em 24/11/2026.", ["pncp:x-1"]) == []


def post(texto, fatos, publicados=frozenset()):
    return verificar.verificar({"texto": texto, "fatos": fatos}, BASE, Counter(), "post", publicados)


def test_post_do_canal_correto_passa():
    assert post("PREFEITURA DE VIÇOSA (RN) CONTRATA SHOW DE R$ 500 MIL\n\nDá R$ 59,17 por morador.\n\n#GastoPublico",
                ["pncp:x-1"]) == []


def test_post_do_canal_regras():
    assert any("manchete" in m for m in post("Prefeitura contrata show de R$ 500 mil\n\nOk.\n\n#GastoPublico", ["pncp:x-1"]))
    assert any("comentário em CAIXA ALTA" in m for m in post("SHOW DE R$ 500 MIL\n\nDÁ PRA ACREDITAR?\n#GastoPublico", ["pncp:x-1"]))
    assert any("#GastoPublico" in m for m in post("SHOW DE R$ 500 MIL\n\nPrioridades.", ["pncp:x-1"]))
    assert any("já publicado" in m for m in post("SHOW DE R$ 500 MIL\n\nPrioridades.\n#GastoPublico", ["pncp:x-1"], {"pncp:x-1"}))
    assert any("pagou" in m for m in post("PREFEITURA PAGA R$ 500 MIL EM SHOW\n\nPrioridades.\n#GastoPublico", ["pncp:x-1"]))


def test_busca_sem_abrir_a_base():
    from robo import buscar
    assert [f["id"] for f in buscar.buscar(BASE, "vicosa")] == ["pncp:x-1"]
    assert buscar.buscar(BASE, "fulano", "emenda")[0]["id"] == "emenda:autor:FULANO:2026"


def test_localidade_e_favorecido_nao_viram_prefeitura():
    from robo import verificar
    base = {"emenda:local-funcao:1:SAUDE": {"id": "emenda:local-funcao:1:SAUDE", "tipo": "emenda_local_funcao",
                                            "situacao": "pago", "partido": "", "numeros": {"valor": 1_000_000.0}},
            "emenda:favorecido:9": {"id": "emenda:favorecido:9", "tipo": "emenda_favorecido", "situacao": "pago",
                                    "partido": "", "numeros": {"valor": 2_000_000.0}}}
    r = {"texto": "A prefeitura recebeu R$ 1 milhão para saúde.", "fatos": ["emenda:local-funcao:1:SAUDE"]}
    assert any("prefeitura" in m for m in verificar.verificar(r, base, verificar.Counter()))
    r = {"texto": "Empresa ligada ao deputado recebeu R$ 2 milhões.", "fatos": ["emenda:favorecido:9"]}
    assert any("insinuar" in m for m in verificar.verificar(r, base, verificar.Counter()))

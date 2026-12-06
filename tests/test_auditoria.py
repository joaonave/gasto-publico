"""QA independente: post que não bate com a fonte original é segurado (fontes simuladas)."""
import pytest

from robo import auditoria as A

LINK = "https://pncp.gov.br/app/contratos/11097359000145/2026/79"
POST = {"corpo_sem_link": 'PREFEITURA DE JOAO ALFREDO (PE) CONTRATA SHOW DE ESPORA DE OURO POR R$ 1 MILHÃO\n\n'
                          'Em novembro, a prefeitura recebeu R$ 995 mil em "emenda Pix" de Dep. Pastor Eurico (PSDB-PE). '
                          'No mesmo mês, contratou o show.', "link": LINK}


@pytest.fixture(autouse=True)
def fontes(monkeypatch):
    monkeypatch.setattr(A, "_CACHE", {LINK: {"valorGlobal": 1_000_000, "objetoContrato": "Contratação do artista ESPORA DE OURO",
                                             "unidadeOrgao": {"municipioNome": "João Alfredo", "ufSigla": "PE"},
                                             "orgaoEntidade": {"razaoSocial": "MUNICIPIO DE JOAO ALFREDO"}}})
    monkeypatch.setattr(A, "_PIX", [{("JOAO ALFREDO", "PE"): {"PASTOR EURICO": {"202611": 995_000.0}}}])


def _segura(post, shows=None):
    return [m for g, m in A.conferir(post, shows or {}) if g == "segurar"]


def test_post_certo_passa():
    assert _segura(POST) == []


@pytest.mark.parametrize("de,para,motivo", [
    ("R$ 1 MILHÃO", "R$ 900 MIL", "valor da manchete"),
    ("ESPORA DE OURO", "WESLEY SAFADAO", "artista"),
    ("Em novembro", "Em maio", "Pix"),
    ("R$ 995 mil", "R$ 895 mil", "Pix"),
    ("CONTRATA SHOW DE ESPORA DE OURO POR R$ 1 MILHÃO", "PAGA R$ 1 MILHÃO EM SHOW DE ESPORA DE OURO", "pagou"),
])
def test_divergencia_segura(de, para, motivo):
    assert any(motivo in m for m in _segura(dict(POST, corpo_sem_link=POST["corpo_sem_link"].replace(de, para))))


def test_valor_fora_do_padrao_do_artista_segura():
    assert any("mediana" in m for m in _segura(POST, {"ESPORA DE OURO": [200_000, 250_000, 300_000]}))


def test_fonte_fora_do_ar_nao_segura_mas_avisa(monkeypatch):
    monkeypatch.setattr(A, "_CACHE", {LINK: None})
    res = A.conferir(POST, {})
    assert ("nao_conferido", "PNCP indisponível") in res and not any(g == "segurar" for g, _ in res)


@pytest.mark.parametrize("coisa,objeto,itens,segura", [
    ("CARRO BLINDADO", "Aquisição de equipamentos", [{"descricao": "COMPRESSOR ODONTOLÓGICO ISENTO DE ÓLEO"}], True),
    ("VINHO", "Passeio Turístico ao Roteiro do Vinho", [{"descricao": "Roteiro Turístico para Passeio Roteiro do Vinho"}], True),
    ("JOIAS", "Som para o evento Uma Joia de Natal", [{"descricao": "SONORIZACAO ILUMINACAO PAINEL DE LED"}], True),
    ("CARRO BLINDADO", "Locação de veículos", [{"descricao": "Locação de veículo SUV blindado nível III-A"}], False),
])
def test_compra_inusitada_exige_item(monkeypatch, coisa, objeto, itens, segura):
    from robo import itens as it
    link = "https://pncp.gov.br/app/contratos/07663917000115/2026/553"
    monkeypatch.setattr(A, "_CACHE", {link: {"valorGlobal": 226_000, "objetoContrato": objeto,
                                             "numeroControlePncpCompra": "07663917000115-1-000001/2026",
                                             "unidadeOrgao": {"municipioNome": "Cruz", "ufSigla": "CE"},
                                             "orgaoEntidade": {"razaoSocial": "MUNICIPIO DE CRUZ"}}})
    monkeypatch.setattr(it, "buscar", lambda c: itens)
    post = {"corpo_sem_link": f"CONTRATO DE R$ 226 MIL DA PREFEITURA DE CRUZ (CE) INCLUI {coisa}", "link": link}
    assert bool(_segura(post)) is segura


def test_formato_fora_do_estado_aposentado():
    post = {"corpo_sem_link": "SEN. ANGELO CORONEL TEM R$ 465 MIL PAGOS EM EMENDA PARA PORTO REAL (RJ). ELE É DE BA"}
    assert any("aposentado" in m for m in _segura(post))


def test_joias_em_servico_longo_segura(monkeypatch):
    """05/12: 'PRESTAÇÃO DE SERVIÇO… micro e pequenas empresas' passou como INCLUI JOIAS no robô e na auditoria."""
    from robo import itens as it
    link = "https://pncp.gov.br/app/contratos/76968627000100/2026/146"
    monkeypatch.setattr(A, "_CACHE", {link: {"valorGlobal": 60_000, "objetoContrato": "apoio a micro e pequenas empresas",
                                             "numeroControlePncpCompra": "76968627000100-1-000001/2026",
                                             "unidadeOrgao": {"municipioNome": "Santo Antônio da Platina", "ufSigla": "PR"},
                                             "orgaoEntidade": {"razaoSocial": "MUNICIPIO"}}})
    monkeypatch.setattr(it, "buscar", lambda c: [{"materialOuServico": "S", "descricao":
        "PRESTAÇÃO DE SERVIÇO <p>Contratação de empresa especializada em apoio a micro e pequenas empresas, "
        "feiras de artesanato, joias e bijuterias regionais</p>"}])
    post = {"corpo_sem_link": "CONTRATO DE R$ 60 MIL DA PREFEITURA DE SANTO ANTONIO DA PLATINA (PR) INCLUI JOIAS",
            "link": link}
    assert _segura(post)


def test_formato2_auditor_bate_manchete_com_numeros(monkeypatch):
    from robo import auditoria
    txt = ("IGARAPÉ-AÇU (PA): IMPOSTO CAIU 24%, EMENDAS SUBIRAM QUASE 14 VEZES\n\n"
           "Arrecadação própria: R$ 6,3 mi (média 22-23) → R$ 4,8 mi em 2025\nISS: R$ 3,0 mi → R$ 2,0 mi\n"
           "Emendas: R$ 0,7 mi → R$ 9,7 mi\n\nCorrigido pelo IPCA. Siconfi e Portal da Transparência.\n#GastoPublico")
    assert auditoria._f2_mi("Emendas", txt) == (0.7, 9.7)
    assert auditoria._f2_mi("Arrecadação própria", txt) == (6.3, 4.8)
    assert auditoria.conferir_formato2({"texto": txt, "formato2_cod": "4117305"})[0][0] == "segurar"  # fim de obra
    assert auditoria.conferir_formato2({"texto": "outro post"}) == []


def test_sancao_texto_e_cnpj():
    from robo import auditoria
    from robo.sancoes_posts import checar, cnpj_ok
    assert cnpj_ok("40376139000159", "40376139000159")
    assert cnpj_ok("40376139000240", "40376139000159")  # sanção na matriz vale para a filial
    assert not cnpj_ok("40376139000159", "40376139000240")  # sanção só na filial: conferir à mão
    assert "palavra proibida" in checar("EMPRESA INIDÔNEA ... contratou ... não anula contrato anterior")
    p = {"texto": "EMPRESA INIDÔNEA RECEBEU R$ 396 MIL DE EMENDA EM NOVEMBRO\nSanção não anula contrato anterior."}
    assert auditoria.conferir_sancao(p) == [("segurar", "sanção: post sem CNPJ, autor ou mês")]


def test_sancao_rodizio_de_partido_e_orgao_curto():
    from robo.sancoes_posts import _orgao, escolher
    s = {"orgao": "Fundo Municipal de Assistência Social de Nova Iguaçu (RJ)", "esfera": "MUNICIPAL", "uf_orgao": "RJ"}
    assert _orgao(s, curto=True) == "órgão municipal, RJ"
    assert _orgao({"orgao": "Controladoria-Geral da União"}) == "CGU"
    cs = [{"cnpj": "1" * 14, "partido": "PL", "pago": 9e5, "erros": []},
          {"cnpj": "2" * 14, "partido": "PT", "pago": 1e5, "erros": []}]
    assert escolher(cs, {"x": {"partido": "PL"}})["partido"] == "PT"  # rodízio
    assert escolher(cs, {})["partido"] == "PL"  # empate → maior valor
    feitos = {"a": {"partido": "PL"}, "b": {"partido": "PL"}, "c": {"partido": "PT"}}
    assert escolher([cs[0]], feitos) is None  # PL passaria de 40%

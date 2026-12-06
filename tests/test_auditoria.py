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


def test_sancao_regras_grok():
    from robo import auditoria
    from robo.sancoes_posts import alcanca_federal, cnpj_ok, posterior
    base = {"categoria": "Declaração de Inidoneidade com prazo determinado", "abrangencia": "Todas as Esferas em todos os Poderes",
            "fundamento": "LEI 14133 - ART. 156, IV - DECLARAÇÃO DE INIDONEIDADE", "observacoes": "", "inicio": "06/06/2025", "fim": "05/06/2027"}
    assert alcanca_federal(base)
    assert not alcanca_federal({**base, "fundamento": "LEI 9433 (BA) - ART. 186, III - AO CANDIDATO"})  # GRAFICA 3
    assert not alcanca_federal({**base, "observacoes": "EFEITOS NO ÂMBITO DO ESTADO DA BAHIA"})
    assert not alcanca_federal({**base, "abrangencia": "Na Esfera e no Poder do órgão sancionador"})
    import robo.sancoes_posts as sp
    sp._PNCP.clear()
    sp._PNCP["1" * 14] = ["2025-01-08"]                                         # Lafaeng: contrato antes da sanção
    assert not posterior({"sancao": base, "ano_emenda": "2026", "convenios": [], "cnpj": "1" * 14, "favorecido": "X"})
    sp._PNCP["2" * 14] = ["2025-08-01"]
    assert posterior({"sancao": base, "ano_emenda": "2026", "convenios": [], "cnpj": "2" * 14, "favorecido": "X"})
    sp._PNCP["3" * 14] = None                                                    # PNCP fora do ar: segura
    assert not posterior({"sancao": base, "ano_emenda": "2026", "convenios": [], "cnpj": "3" * 14, "favorecido": "X"})
    ica = {"sancao": {**base, "inicio": "18/11/2025"}, "ano_emenda": "2025", "cnpj": "4" * 14,
           "favorecido": "INSTITUTO CHRISTIANE ANDRADE",
           "convenios": [{"convenente": "INSTITUTO CHRISTIANE ANDRADE", "publicado": "2025-12-26"},
                         {"convenente": "OUTRA ENTIDADE", "publicado": "2025-10-07"}]}  # convênio de outro: ignora
    assert posterior(ica)
    assert cnpj_ok("40376139000240", "40376139000159") and not cnpj_ok("40376139000159", "40376139000240")
    # auditor: dispara pelos campos e segura texto fora do formato (não aprova por omissão)
    assert auditoria.conferir_sancao({"texto": "QUALQUER COISA", "sancao_cnpj_pago": "1" * 14})[0][1] == \
        "sanção: texto fora do formato aprovado"
    assert auditoria.conferir_sancao({"texto": "X COM SANÇÃO NO CEIS"})[0][0] == "segurar"


def test_vigencia_mes_inteiro_e_prazo_vazio():
    from datetime import date
    from robo.bases2 import vigente
    s = {"inicio": "01/01/2026", "fim": "05/03/2026", "categoria": "Impedimento com prazo determinado"}
    assert vigente(s, date(2026, 2, 1), date(2026, 2, 28))
    assert not vigente(s, date(2026, 3, 1), date(2026, 3, 31))  # termina dia 5: não cobre o mês
    assert not vigente({**s, "fim": ""}, date(2026, 2, 1), date(2026, 2, 28))  # com prazo e fim vazio
    assert vigente({**s, "fim": "", "categoria": "Declaração de Inidoneidade sem prazo determinado"},
                   date(2026, 2, 1), date(2026, 2, 28))


def test_auditor_orgao_coluna_exata():
    import inspect
    from robo import auditoria
    assert 'sancao.get("ÓRGÃO SANCIONADOR")' in inspect.getsource(auditoria.conferir_sancao)


def test_fundamento_infracao_ou_sancao():
    from robo.sancoes_posts import fundamento_ok as f
    assert f("LEI 14133 - ART. 155, VIII - ART. 155. O LICITANTE")          # AF Empreendimentos
    assert f("LEI 8666 - ART. 88, III - AS SANÇÕES; LEI 8666 - ART. 87, IV - PELA")  # JDS
    assert not f("LEI 8666 - ART. 87, III - PELA INEXECUÇÃO ... INCISOS III E IV")
    assert not f("LEI 9433 (BA) - ART. 186, III - AO CANDIDATO")


def test_despesa_texto_e_verificador():
    from robo import auditoria, verificar
    from robo.despesa_posts import post_de, texto
    x = {"cod": "1302603", "nome": "Manaus", "uf": "AM", "pop": 2327101, "com": 174854421, "san": 27604666,
         "com_hab": 75, "san_hab": 12}
    x["texto"] = texto(x)
    x["fato"] = {"id": "despesa:1302603:2025", "tipo": "despesa_area", "situacao": "liquidado", "valor": x["com"],
                 "partido": "", "numeros": {k: x[k] for k in ("com_hab", "san_hab", "com", "san", "pop")}}
    assert len(x["texto"]) <= 280
    assert verificar.verificar({"texto": x["texto"], "fatos": [x["fato"]["id"]]}, {x["fato"]["id"]: x["fato"]}, {},
                               "post", set()) == []
    p = post_de(x)
    assert auditoria.conferir_despesa({**p, "texto": p["texto"].replace("LIQUIDOU", "GASTOU")})[0][1] == \
        "despesa: texto fora do formato aprovado"

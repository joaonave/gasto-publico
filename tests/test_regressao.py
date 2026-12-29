"""Erros que já aconteceram de verdade. Cada um vira teste: se voltar, o robô não publica.

Rodar: python -m pytest -q tests
"""
import re
from datetime import date, timedelta

import pytest

from datetime import datetime

from robo import pix, card, fila, itens, main, municipio, outros_pncp, publicar, qa, ranking, redacao, shows

HOJE = date.today()


def contrato(objeto, valor=500_000, dias=5, orgao="MUNICIPIO DE CIDADE X", fornecedor="FULANO PRODUCOES LTDA",
             seq=1, compra="11111111000111-1-000001/2026"):
    return {"objetoContrato": objeto, "valorGlobal": valor, "dataAssinatura": (HOJE - timedelta(days=dias)).isoformat(),
            "orgaoEntidade": {"razaoSocial": orgao, "cnpj": "11111111000111"},
            "unidadeOrgao": {"municipioNome": "Cidade X", "ufSigla": "MG", "codigoIbge": "3106200"},
            "nomeRazaoSocialFornecedor": fornecedor, "anoContrato": 2026, "sequencialContrato": seq,
            "numeroControlePNCP": f"11111111000111-2-{seq:06d}/2026", "numeroControlePncpCompra": compra}


def tipos(objeto, **kw):
    c = [contrato(objeto, **kw)]
    return [f["tipo"] for f in shows.selecionar(c)] + [f["tipo"] for f in outros_pncp.selecionar(c)]


# ---------- classificação pelo objeto ----------

def test_ouro_preto_restauracao_de_igreja_nao_e_show():
    assert "show" not in tipos("Restauração dos bens artísticos e integrados da Igreja Matriz de Ouro Preto", valor=900_000)


def test_contrato_antigo_teresopolis_fica_fora():
    assert tipos("Contratação de show artístico da banda Fulano", dias=400) == []


def test_credenciamento_santa_barbara_fica_fora():
    assert "show" not in tipos("Credenciamento de artistas e bandas para shows no carnaval")


def test_patrocinio_boat_show_salvador_nao_e_show():
    assert "show" not in tipos('Concessão de patrocínio para execução do evento "BOAT SHOW 2026"', valor=800_000)


def test_iate_clube_nao_e_compra_inusitada():
    assert "inusitada" not in tipos("Reforma da sede do Iate Clube municipal")


def test_diagramacao_de_diario_oficial_nao_e_publicidade():
    assert "midia" not in tipos("Serviços de diagramação e publicação de atos no Diário Oficial", valor=900_000)


def test_roteiro_do_vinho_itapecerica_nao_e_compra_de_vinho():
    assert "inusitada" not in tipos("Contratação de empresa especializada para Passeio Turístico ao Roteiro do Vinho, "
                                    "no Município de São Roque - SP", valor=117_000)


def test_compressor_odontologico_cruz_nao_e_carro_blindado():
    assert "inusitada" not in tipos("COMPRESSOR ODONTOLÓGICO ISENTO DE ÓLEO; MOTOR BLINDADO; SILENCIOSO", valor=226_000)


def test_natal_cinco_agencias_vira_um_post_so_com_teto():
    c = [contrato("Contratação de serviços de publicidade por intermédio de agência de propaganda", valor=1_500_000,
                  seq=i, fornecedor=f"AGENCIA {i}") for i in range(5)]
    fs = outros_pncp.selecionar(c)
    assert len(fs) == 1 and fs[0]["qtd_contratos"] == 5
    assert "ATÉ" in fs[0]["manchete_padrao"] and "CADA" in fs[0]["manchete_padrao"]


# ---------- artista ----------

def test_angra_artista_e_dj_alok_nao_a_produtora_alive():
    obj = ("Contratação direta, por inexigibilidade de licitação, do artista DJ Alok, representado exclusivamente "
           "pela empresa ALIVE PRODUÇÕES ARTÍSTICAS LTDA, para realização de apresentação musical")
    assert shows.artista(obj, "ALIVE PRODUCOES ARTISTICAS LTDA") == "DJ Alok"


# ---------- itens do contrato ----------

ROTEIRO = [{"descricao": "Roteiro Turístico para Passeio Turístico Roteiro do Vinho no Município de São Roque – Sp.",
            "quantidade": 675, "unidadeMedida": "Pessoa", "valorUnitarioEstimado": 284.33, "valorTotal": 191922.75}]


def test_item_roteiro_do_vinho_nao_confirma_vinho():
    f = {"tipo": "inusitada", "item": "VINHO", "item_rx": outros_pncp.INUSITADAS["VINHO"]}
    assert itens.verificar(f, ROTEIRO)[0] is False


def test_inusitada_sem_itens_nao_sai():
    f = {"tipo": "inusitada", "item": "VINHO", "item_rx": outros_pncp.INUSITADAS["VINHO"], "compra": ""}
    assert itens.verificar(f)[0] is False


def test_item_garrafa_de_vinho_confirma_e_vai_pro_comentario():
    vinho = [{"descricao": "Vinho tinto seco 750ml", "quantidade": 120, "unidadeMedida": "Garrafa",
              "valorUnitarioEstimado": 180, "valorTotal": 21600}]
    ok, _, item = itens.verificar({"tipo": "inusitada", "item_rx": outros_pncp.INUSITADAS["VINHO"]}, vinho)
    assert ok and "120 garrafas a R$ 180,00" in itens.linha(item)


def test_show_cujo_item_e_so_palco_nao_sai():
    palco = [{"descricao": "Locação de palco, som e iluminação", "quantidade": 1, "unidadeMedida": "Serviço",
              "valorUnitarioEstimado": 400000, "valorTotal": 400000}]
    assert itens.verificar({"tipo": "show", "artista": "Fulano"}, palco)[0] is False


# ---------- texto ----------

def _show():
    return {"tipo": "show", "id": "x", "valor_manchete": "R$ 500 MIL", "link": "https://pncp.gov.br/app/contratos/1/2026/1",
            "orgao": "MUNICIPIO DE CIDADE X", "municipio": "Cidade X", "uf": "MG", "valor": 500000,
            "valor_exato": "R$ 500.000,00", "fornecedor": "F", "data_assinatura": "20/11/2026", "artista": "Fulano",
            "objeto": "show", "inclui_estrutura": False}


def test_contrato_nao_e_pagamento():
    p = redacao.montar(_show(), True)
    assert " PAGA " not in p["corpo_sem_link"] and "CONTRATA" in p["corpo_sem_link"]


def test_link_vai_no_primeiro_comentario_e_marca_nunca_some():
    p = redacao.montar(_show(), True)
    assert p["variante_link"] == "resposta" and "http" not in p["corpo_sem_link"]
    longo = dict(_show(), sem_esgoto=97, orgao="MUNICIPIO DE SAO JOAO DAS DUAS PONTES", municipio="São João das Duas Pontes",
                 pix={"autor": "Dep. Fulano de Tal Sobrenome (REPUBLICANOS-SP)", "total": 1_398_000, "mes": "202606"})
    assert "#GastoPublico" in redacao.montar(longo, True)["corpo_sem_link"]


def test_rankings_cabem_em_280_e_nao_quebram():
    cad, linhas = {}, []
    for i in range(80):
        k = f"P{i}"
        cad[k] = {"nome": "Fulano de Tal Sobrenome", "cargo": "Dep." if i < 60 else "Sen.",
                  "partido": ["REPUBLICANOS", "SOLIDARIEDADE", "UNIÃO", "PL", "PT"][i % 5], "uf": ["MG", "SP", "BA", "RJ"][i % 4]}
        linhas.append({"autor": k, "ano_mes": f"{HOJE.year}06", "pago": 1e6 * (i + 1), "tipo": ranking.PIX})
    linhas.append({"autor": "BANCADA DE MINAS", "ano_mes": f"{HOJE.year}06", "pago": 1.8e10, "tipo": "Bancada"})
    for v in ranking.VARIANTES:
        f = ranking.fato(v, linhas, cad)
        assert f, v
        f["nota"] = 99
        p = redacao.montar(f, True)
        assert not p["erros"], (v, p["erros"])
        assert redacao._tam(p["corpo_sem_link"]) <= 280, v


def test_ironia_dinamarca_nunca_em_emenda_recebida():
    d = {"idhm": 0.76, "agua": 99, "esgoto": 94.7}
    txt = municipio.comentario({"municipio": "Sete Lagoas", "uf": "MG", "tipo": "emenda_pagamento", "id": "x"}, d, 239833)
    assert "Dinamarca" not in txt and "gastar" not in txt


def test_bancos_de_comentario_sem_acusacao_nem_numero_nem_servidor():
    proibidas = re.compile(r"corrup|desvi|roub|superfatur|propina|ladr|crime|fraud|servidor", re.IGNORECASE)
    for tipo, frases in redacao.COMENTARIOS.items():
        for fr in frases:
            assert not proibidas.search(fr), (tipo, fr)
            assert not re.search(r"\d", fr), (tipo, fr)


def test_primeiro_comentario_cabe_e_mantem_fonte():
    t = municipio.comentario({"municipio": "Santo Antônio dos Lopes", "uf": "MA", "tipo": "show", "id": "a"},
                             {"idhm": 0.566, "agua": 78.38, "esgoto": 12.66, "precario": 66.33}, 14632, (58.2, 2.6, 57), "2022–2024")
    item = "🧾 Item: Contratação de show do artista Fulano. 1 unidade a R$ 500.000,00 cada (estimado)"
    sufixo = "\n\nFonte oficial:\nhttps://pncp.gov.br/app/contratos/12356879000198/2026/111"
    r = publicar._caber(item + "\n" + t, sufixo)
    assert publicar._tam_x(r + sufixo) <= 280
    assert r.startswith("🧾") and ("(IBGE, Censo 2022)" in r) == any(s in r for s in ("🚽", "💩", "🚱"))


# ---------- fila do Buffer ----------

def test_post_de_formato_antigo_na_fila_e_removido():
    assert fila.antigo({"status": "scheduled", "text": "PREFEITURA X PAGA R$ 1 MI EM SHOW\n#política"})
    assert not fila.antigo({"status": "scheduled", "text": "X CONTRATA SHOW\n#GastoPublico"})
    assert not fila.antigo({"status": "sent", "text": "antigo sem marca"})


# ---------- revisão independente (27/11) ----------

@pytest.mark.parametrize("obj,forn,esperado", [
    ("show do cantor Wesley Safadão para o evento “Carnaval 2027”", "", "Wesley Safadão"),
    ("internet banda larga para o programa “Conecta Escola”", "", ""),
    ("festejos de São João com atrações", "SAO JOAO EVENTOS LTDA", ""),
    ("Festa da Cidade com show", "CIDADE EVENTOS LTDA", ""),
    ("show do cantor TIERRY NO EVENTO DO ANIVERSÁRIO DE 50 ANOS DO MUNICÍPIO", "", "TIERRY"),
    ("APRESENTAÇÃO MUSICAL DO ARTISTA GUSTTAVO LIMA E BANDA, PARA O ANIVERSÁRIO", "", "GUSTTAVO LIMA"),
    ("show da banda Roupa Nova e do cantor Zé Neto", "", ""),
    ("Show do cantor Xand Avião. Valor: R$ 500 mil", "", "Xand Avião"),
    ("shows das bandas Calcinha Preta, Mastruz com Leite e Limão com Mel", "", ""),
    ("SHOW ARTÍSTICO COM A DUPLA “DIEGO E ARNALDO”, ARTISTAS DE RENOME NACIONAL", "", "DIEGO E ARNALDO"),
])
def test_artista(obj, forn, esperado):
    assert shows.artista(obj, forn) == esperado


@pytest.mark.parametrize("obj", ["Contratação de internet banda larga", "Show pirotécnico de fogos no réveillon",
                                 "Uniformes para banda marcial", "Cachê para palestrantes do seminário"])
def test_falsos_shows(obj):
    assert "show" not in tipos(obj)


def test_aviso_de_licitacao_nao_e_publicidade():
    assert "midia" not in tipos("Veiculação de avisos de licitação em jornais de grande circulação", valor=400_000)


@pytest.mark.parametrize("obj", ["Gêneros alimentícios: vinagre de vinho, camarão seco", "Detergente neutro espumante",
                                 "Locação de helicóptero para transporte aeromédico", "Cadeiras cor vinho para o auditório"])
def test_falsas_inusitadas(obj):
    assert "inusitada" not in tipos(obj, valor=300_000)


def test_pix_so_perto_do_contrato_e_com_datas():
    # Esperança Nova: "Em 12 meses... recebeu Pix" era longe demais para ligar ao show
    idx = pix.indice([{"tipo": "Emenda Individual - Transferências Especiais", "natureza": "Município", "municipio": "Esperança Nova",
                       "uf": "PR", "autor": "FULANO", "ano_mes": am, "pago": 150_000} for am in ("202601", "202609")],
                     hoje=datetime(2026, 11, 30))
    cad = {"FULANO": {"cargo": "Dep.", "nome": "Fulano", "partido": "PX", "uf": "PR"}}
    f = dict(_show(), orgao="MUNICIPIO DE ESPERANCA NOVA", municipio="Esperança Nova", uf="PR", data_assinatura="10/11/2026")
    pix.anexar(f, idx, cad)
    assert f["pix"]["total"] == 150_000  # janeiro fica de fora
    t = redacao._linha_pix(f)
    assert t.startswith("Em setembro,") and "Em novembro, contratou o show." in t and "12 meses" not in t
    g = dict(f, data_assinatura="10/07/2026"); g.pop("pix")
    pix.anexar(g, idx, cad)
    assert "pix" not in g  # Pix depois do contrato não conta


def test_card_nao_corta_a_manchete():
    from PIL import Image
    f = {"valor_manchete": "R$ 250 MIL", "manchete_padrao": "PREFEITURA DE ESPERANCA NOVA (PR) CONTRATA SHOW DE US AGROBOY POR R$ 250 MIL"}
    linhas = card._linhas(card._fonte(52), "PREFEITURA DE ESPERANCA NOVA (PR) CONTRATA SHOW DE US AGROBOY POR", 1200 - 140)
    assert all(card._fonte(52).getlength(l) <= 1060 for l in linhas) and " ".join(linhas).endswith("POR")


def test_camara_municipal_nao_e_prefeitura():
    assert not redacao.eh_prefeitura("CAMARA MUNICIPAL DE PARANAIBA")
    assert not redacao.eh_prefeitura("CONSORCIO INTERMUNICIPAL DE SAUDE")
    assert redacao.eh_prefeitura("MUNICIPIO DE SERTAOZINHO") and redacao.eh_prefeitura("PREFEITURA MUNICIPAL DE X")
    f = dict(_show(), tipo="midia", orgao="CAMARA MUNICIPAL DE X", por_habitante=50)
    assert redacao._ingresso(f) == ""


def test_comentario_de_show_nao_fala_de_prefeitura_quando_nao_e():
    for i in range(40):
        f = dict(_show(), orgao="GOVERNO DO ESTADO DE X", id=f"id{i}")
        assert "prefeitura" not in redacao._comentario_banco(f).lower()


def test_manchete_com_paga_e_bloqueada():
    f = _show()
    assert redacao.checar(f, "PREFEITURA DE X (MG) PAGA R$ 500 MIL EM SHOW DE FULANO", "")


def test_bancos_sem_pagou():
    for frases in list(redacao.COMENTARIOS.values()) + list(redacao.INGRESSO.values()):
        for fr in frases:
            assert not re.search(r"\bpagou\b|paga a entrada|j[áa] pag", fr, re.IGNORECASE), fr


def test_sem_dono_e_so_bancada_comissao_relator():
    cad = {f"P{i}": {"nome": "X", "cargo": "Dep.", "partido": "PL", "uf": "MG"} for i in range(5)}
    linhas = [{"autor": "P1", "ano_mes": "202606", "pago": 1e6, "tipo": "Emenda Individual"},
              {"autor": "EX DEPUTADO FORA DO CADASTRO", "ano_mes": "202606", "pago": 5e9, "tipo": "Emenda Individual"},
              {"autor": "BANCADA DE MG", "ano_mes": "202606", "pago": 2e9, "tipo": "Emenda de Bancada"}]
    _, _, sem_dono, _ = ranking._somas(linhas, cad, "2026")
    assert sem_dono == 2e9


def test_homicidio_cidade_pequena_nao_aparece():
    t = municipio.comentario({"municipio": "Vilarejo", "uf": "MG", "tipo": "show", "id": "a"}, {}, 2000,
                             (83.0, 4.0, 5), "2022–2024")
    assert "🔪" not in t


def test_dado_positivo_de_saneamento_nunca_aparece():
    # "Esgoto na rede para 96,9%... Palco também" (Bauru) e "25% sem esgoto", melhor que o Brasil, como se fosse grave
    for d in ({"esgoto": 96.9, "agua": 99, "idhm": 0.8}, {"esgoto": 75, "agua": 85, "precario": 20}):
        t = municipio.comentario({"municipio": "X", "uf": "SP", "tipo": "show", "id": "a",
                                  "orgao": "MUNICIPIO DE X"}, d, 394028)
        assert not any(s in t for s in ("🚽", "💩", "🚱", "Dinamarca", "Palco", "Esgoto na rede"))
    t = municipio.comentario({"municipio": "Y", "uf": "MA", "tipo": "show", "id": "a"}, {"esgoto": 12, "agua": 60}, 9000)
    assert "🚽 88,0% dos moradores sem rede de esgoto (Brasil: 37,5%)" in t and "(Brasil: 17,1%)" in t


def test_post_novo_sem_hashtag_nao_e_apagado_da_fila():
    assert not fila.antigo({"status": "scheduled", "text": "X CONTRATA SHOW", "createdAt": "2026-12-01T10:00:00Z"})


def test_valor_da_manchete_do_ranking():
    assert ranking._vm(300_000) == "R$ 300 MIL" and ranking._vm(1.5e6) == "R$ 1,5 MILHÃO"


# ---------- teste integrado (27/11): casos reais ----------

def test_post_com_pix_nao_e_bloqueado_pelo_numero_12():
    f = dict(_show(), artista="Encantus", orgao="MUNICIPIO DE CORONEL JOAO PESSOA", municipio="Coronel João Pessoa",
             uf="RN", sem_esgoto=96.6,
             pix={"autor": "Dep. Robinson Faria (PP-RN)", "total": 398_000, "mes": "202606"})
    p = redacao.montar(f, True)
    assert not p["erros"], p["erros"]
    assert "emenda Pix" in p["corpo_sem_link"] and redacao._tam(p["corpo_sem_link"]) <= 280


def test_floreal_dupla_de_renome_nacional():
    obj = ("Contratação de Empresa especializada na realização de SHOW MUSICAL - ARTÍSTICO – COM A DUPLA DE RENOME "
           "NACIONAL - DIEGO & ARNALDO, que acontecerá no dia 28 de Novembro de 2026")
    assert shows.artista(obj, "") == "DIEGO & ARNALDO"


def test_linha_do_item_sem_palavra_cortada_nem_unidade_abreviada():
    it = itens._resumo({"descricao": "Serviços artísticos, de Atração Musical para apresentação durante os festejos da "
                                     "Emancipação Política", "quantidade": 1, "unidadeMedida": "ser",
                        "valorUnitarioEstimado": 750000, "valorTotal": 750000})
    t = itens.linha(it)
    assert "1 ser " not in t and t.endswith("(estimado: R$ 750.000,00)") and " os f." not in t


def test_esgoto_nao_repete_no_comentario_quando_esta_no_post():
    f = {"municipio": "Coronel João Pessoa", "uf": "RN", "tipo": "show", "id": "a", "orgao": "MUNICIPIO DE X",
         "pix": {"total": 1}, "sem_esgoto": 96.6}
    t = municipio.comentario(f, {"idhm": 0.578, "agua": 32.6, "esgoto": 3.4, "precario": 82.9}, 4279)
    assert "🚽" not in t and "💩" in t and "(Brasil:" in t


# ---------- portão final e agendamento da véspera ----------

def _show_real():
    f = shows.fatos(contrato("Contratação da Banda Barões da Pisadinha, para apresentação musical", valor=400_000,
                             fornecedor="BAROES DA PISADINHA PRODUCAO MUSICAL LTDA"))
    f["orgao"] = "MUNICIPIO DE CIDADE X"
    return f


def test_portao_final_aprova_post_correto():
    f = _show_real()
    assert f["artista"] and qa.conferencia_final(f, redacao.montar(f)) == []


def test_portao_final_barra_valor_link_artista_e_data_errados():
    f = _show_real()
    post = redacao.montar(f)
    assert "link não corresponde ao contrato" in qa.conferencia_final(f, dict(post, link="https://pncp.gov.br/app/contratos/99999999000199/2026/7"))
    assert "valor da manchete não confere com o contrato" in qa.conferencia_final(dict(f, valor=900_000), post)
    assert "artista não aparece no contrato" in qa.conferencia_final(dict(f, artista="Wesley Safadão"), post)
    assert any("data" in e for e in qa.conferencia_final(dict(f, data_assinatura="01/01/2024"), post))
    assert "item da compra não confirmado no PNCP" in qa.conferencia_final(dict(f, tipo="inusitada"), post)


def test_rodada_da_noite_prepara_o_dia_seguinte():
    brt = main.BRT
    assert main.dia_de_publicacao(datetime(2026, 11, 27, 21, 30, tzinfo=brt)) == "2026-11-28"
    assert main.dia_de_publicacao(datetime(2026, 11, 28, 7, 7, tzinfo=brt)) == "2026-11-28"
    slots = publicar.horarios(10, agora=datetime(2026, 11, 27, 21, 40, tzinfo=brt), dia="2026-11-28")
    assert slots[0].strftime("%d %H:%M") == "28 08:00" and all(s.day == 28 and s.hour <= 21 for s in slots)


def test_buffer_recusou_post_volta_a_concorrer(tmp_path, monkeypatch):
    import json
    from robo import publicar_pendentes as pp
    est = tmp_path / "dados" / "estado.json"
    est.parent.mkdir()
    est.write_text(json.dumps({"vistos": ["a", "b"], "pub_qtd": 2, "pub_cat": {"show": 2}, "shows_vistos": ["k"]}))
    monkeypatch.setattr(pp, "RAIZ", tmp_path)
    pp._devolver_falhas([{"id": "a", "categoria": "show", "chave_show": "k"}, {"id": "b", "categoria": "show"}],
                        [("t", "erro: limit"), ("t", "agendado 28/11 08:00")])
    e = json.loads(est.read_text())
    assert e["vistos"] == ["b"] and e["pub_qtd"] == 1 and e["pub_cat"]["show"] == 1 and e["shows_vistos"] == []


def test_oeiras_primeiro_comentario_cabe_contando_o_link_inteiro():
    # Buffer recusou: "Thread item 2 exceeds the 280 character limit" (link contado pelo tamanho real)
    dados = ("🧾 Item: CONTRATAÇÃO DA APRESENTAÇÃO ARTÍSTICA DA CANTORA MARA PAVANELLY, PARA… (estimado: R$ 200.000,00)\n"
             "📊 OEIRAS (PI)\n💩 51,6% despejam em fossa rudimentar, vala, rio ou não têm banheiro\n"
             "🚱 11,2% sem água da rede geral\n(IBGE, Censo 2022)\nIDHM 0,634, médio (PNUD, 2010)\nPopulação: 39.275 (IBGE)")
    fonte = "\n\nFonte oficial:\nhttps://pncp.gov.br/app/contratos/06553937000170/2026/96"
    r = publicar._caber(dados, fonte)
    assert len(r + fonte) + sum(1 for c in r if ord(c) > 0xFFFF) <= 280


def test_orgao_sem_nome_da_cidade_ganha_cidade_na_manchete():
    # "FUNDO MUNICIPAL DE DESENVOLVIMENTO CULTURAL CONTRATA SHOW..." saiu sem dizer de qual cidade
    f = dict(_show(), orgao="FUNDO MUNICIPAL DE DESENVOLVIMENTO CULTURAL", municipio="Pirenópolis", uf="GO")
    m = redacao.montar(f)["corpo_sem_link"].split("\n")[0]
    assert "PIRENÓPOLIS (GO)" in m


def test_portao_final_barra_manchete_sem_cidade():
    f = _show_real()
    post = redacao.montar(f)
    ruim = dict(post, corpo_sem_link=post["corpo_sem_link"].replace("CIDADE X", "ORGAO"))
    assert "manchete sem a cidade do órgão" in qa.conferencia_final(f, ruim)


def test_rodada_extra_nao_agenda_em_cima_de_post_existente(monkeypatch):
    brt = main.BRT
    ocupado = datetime(2026, 11, 28, 8, 0, tzinfo=brt)

    def gql(q, v=None):
        if "organizations" in q:
            return {"account": {"organizations": [{"id": "o"}]}}
        return {"posts": {"edges": [{"node": {"status": "scheduled", "dueAt": ocupado.astimezone(_utc()).isoformat()}}]}}
    monkeypatch.setattr(publicar, "_gql", gql)
    livres = publicar._sem_colisao([datetime(2026, 11, 28, 8, 0, tzinfo=brt)], {"id": "c"})
    assert (livres[0] - ocupado).total_seconds() >= 40 * 60


def _utc():
    from datetime import timezone
    return timezone.utc


def test_bauru_show_de_r_0_91_por_morador_nao_e_noticia():
    f = dict(_show(), por_habitante=0.91, pix={"total": 396_000, "autor": "Dep. X"}, sem_esgoto=3.1)
    assert any("irrelevante" in m for m in qa.revisar(f, set()))
    assert not any("irrelevante" in m for m in qa.revisar(dict(f, por_habitante=8.0), set()))
    assert not any("irrelevante" in m for m in qa.revisar(dict(f, sem_esgoto=97), set()))


def test_imagem_vai_no_primeiro_item_da_thread():
    # os posts saíam sem card: com thread, o Buffer ignora "assets" do nível de cima
    m = publicar._mutacao({"texto_final": "A", "resposta": "B", "card": "cards/x.png"}, "c", "2026-11-29T11:00:00Z")
    thread = m[m.index("thread:"):]
    assert "assets: [{ image: { url:" in thread.split("}, {")[0]


def test_orgao_estadual_nao_ganha_cidade_e_nao_e_postado():
    f = dict(_show(), orgao="ESTADO DO CEARA", municipio="Fortaleza", uf="CE")
    assert "DE FORTALEZA" not in redacao._manchete_padrao(f)
    assert any("não municipal" in m for m in qa.revisar(f, set()))
    assert any("não municipal" in m for m in qa.revisar(dict(f, orgao="SECRETARIA DO TURISMO"), set()))


def test_acervo_respeita_janela_de_6_meses():
    from robo import acervo, config
    assert config.IDADE_MAX_DIAS == 180 and acervo._iso("12/08/2026") == "2026-08-12"
    assert not shows._recente({"dataAssinatura": (HOJE - timedelta(days=200)).isoformat()})
    assert shows._recente({"dataAssinatura": (HOJE - timedelta(days=150)).isoformat()})


# ---------- semana 23-29/11/2026 (revisão semanal) ----------
@pytest.mark.parametrize("obj", [
    "Contratação de empresa especializada para o fornecimento de armadilhas pesqueiras artesanais (covos), destinadas à "
    "captura seletiva e sustentável de recursos pesqueiros, incluindo peixes, lagostas, siris, camarões",  # Conde-BA
    "CONTRATACAO DA BANDA UAU PARA UMA APRESENTACAO MUSICAL NA PRACA DE PONTAL - PROGRAMACAO DA FESTA DA LAGOSTA 2026",
    "CONTRATACAO DE EMPRESA PARA PRESTACAO DOS SERVICOS PARA A REALIZACAO DAS COMEMORACOES DO EVENTO UMA JOIA DE NATAL 2026",
    "contratação de show com os artistas FELIPE & FALCÃO, por intermédio da empresa JOIA RARA PRODUÇÕES MUSICAIS LTDA",
    "Contratação de empresa do ramo pertinente, para apresentação artística da banda BREGA & VINHO",
    "ABERTURA DE CONCORRÊNCIA ELETRÔNICA PARA RECAPEAMENTO ASFÁLTICO DA ESTRADA DO VINHO (ERS 444).",
    "execucao do PROJETO DE INDICACAO GEOGRAFICA IG DE VINHOS E ESPUMANTES DE ENCRUZILHADA DO SUL",
    "AQUISIÇÃO DE FORMA PARCELADA DE ANTIESPUMANTE E HIPOCLORITO DE SÓDIO",
    "BATERIA PARA HELICÓPTERO",
    "AQUISIÇÃO DE MOURÕES PARA CERCAMENTO DA ÁREA DE PRESERVAÇÃO NA REGIÃO DO IATE, NO CORUMBAZU",
])
def test_falsas_inusitadas_da_semana(obj):
    assert "inusitada" not in tipos(obj, valor=300_000)


def test_item_covo_de_lagosta_nao_confirma_lagosta():
    covo = [{"descricao": "Armadilha pesqueira artesanal do tipo covo, para captura de lagosta", "quantidade": 200,
             "unidadeMedida": "Dúzia", "valorUnitarioEstimado": 188.81, "valorTotal": 37762}]
    f = {"tipo": "inusitada", "item": "LAGOSTA", "item_rx": outros_pncp.INUSITADAS["LAGOSTA"]}
    assert itens.verificar(f, covo)[0] is False


def test_macaiba_carro_blindado_do_prefeito_continua_entrando_e_item_confirma():
    assert "inusitada" in tipos("Locação de veículo blindado para uso do Chefe do Poder Executivo.", valor=234_000)
    suv = [{"descricao": "Locação de veículo esportivo (SUV), ano/modelo novo, com blindagem nível III-A, blindado",
            "quantidade": 12, "unidadeMedida": "Mês", "valorUnitarioEstimado": 19500, "valorTotal": 234000}]
    f = {"tipo": "inusitada", "item": "CARRO BLINDADO", "item_rx": outros_pncp.INUSITADAS["CARRO BLINDADO"]}
    assert itens.verificar(f, suv)[0] is True
    motor = [{"descricao": "COMPRESSOR ODONTOLÓGICO; MOTOR BLINDADO", "quantidade": 1, "unidadeMedida": "Unidade",
              "valorUnitarioEstimado": 9000, "valorTotal": 9000}]
    assert itens.verificar(f, motor)[0] is False


def test_vinho_e_lagosta_de_verdade_continuam_entrando():
    assert "inusitada" in tipos("Aquisição de vinhos finos para recepção oficial do gabinete", valor=60_000)
    assert "inusitada" in tipos("Aquisição de lagosta e camarão para coquetel da posse", valor=60_000)


# 05/12: "banda musical", "grupo musical ´´X´´" e "dupla artística “X”" viravam artista "MUSICAL"/"ARTÍSTICA"
@pytest.mark.parametrize("obj,forn,esperado", [
    ("CONTRATAÇÃO DE SHOW ARTÍSTICO DA BANDA MUSICAL  “BONDE DO BRASIL” COM DURAÇÃO MÍNIMA DE 1H30MIN",
     "BONDE DO BRASIL PROMOCOES E EDICOES MUSICAIS LTDA", "BONDE DO BRASIL"),
    ("APRESENTAÇÃO DE SHOW ARTÍSTICO DO GRUPO MUSICAL ´´BANDA REY VAQUEIRO´´, AO VIVO EM EVENTO",
     "REY VAQUEIRO PRODUCOES ARTISTICAS LTDA", "REY VAQUEIRO"),
    ("CONTRATAÇÃO DE SHOW DA BANDA MUSICAL (LAGOSTA BRONZEADA), QUE SE REALIZARÁ NO DIA 15",
     "CERTUS PROJETOS EVENTOS E PUBLICIDADES LTDA", "LAGOSTA BRONZEADA"),
    ("CONTRATAÇÃO DA DUPLA ARTÍSTICA “IGUINHO E LULINHA” PARA REALIZAÇÃO DE APRESENTAÇÃO ARTÍSTICA",
     "IL SHOWS LTDA", "IGUINHO E LULINHA"),
])
def test_artista_nao_e_palavra_generica(obj, forn, esperado):
    assert shows.artista(obj, forn) == esperado


# 05/12: retry do Buffer não pode repetir criação de post (duplicaria); só 429 ou leitura
def test_buffer_nao_repete_mutacao_apos_erro_de_conexao(monkeypatch):
    import requests
    from robo import publicar
    chamadas = []

    def falha(*a, **k):
        chamadas.append(1)
        raise requests.ConnectionError("caiu")
    monkeypatch.setenv("BUFFER_KEY", "x")
    monkeypatch.setattr(publicar.requests, "post", falha)
    monkeypatch.setattr(publicar.time, "sleep", lambda s: None)
    with pytest.raises(requests.ConnectionError), publicar.liberar_forte():
        publicar._gql("mutation { createPost }")
    assert len(chamadas) == 1
    chamadas.clear()
    with pytest.raises(requests.ConnectionError):
        publicar._gql("query { posts }")
    assert len(chamadas) == 3


# 05/12: Vila Maria-RS aparecia com R$ 36 mi "recebidos" — R$ 34 mi eram de uma revenda de máquinas com sede lá.
# Cidade/prefeitura só conta favorecido municipal; o resto vira fato próprio (emenda_favorecido).
@pytest.mark.parametrize("natureza,esperado", [
    ("Município", "municipal"), ("Fundo Público da Administração Direta Municipal", "municipal"),
    ("Sociedade Empresária Limitada", "privado"), ("Associação Privada", "privado"),
    ("Empresa Pública", "estatal"), ("Sociedade de Economia Mista", "estatal"),
    ("Estado ou Distrito Federal", "estadual"), ("Sem informação", "sem_informacao"),
])
def test_esfera_do_favorecido(natureza, esperado):
    from robo import emendas_portal
    assert emendas_portal.esfera(natureza) == esperado


def test_empresa_com_sede_na_cidade_nao_conta_como_prefeitura():
    from robo import grok
    cad = {"FULANO": {"cargo": "Dep.", "nome": "Fulano", "partido": "XX", "uf": "RS"}}
    base = dict(ano="2026", autor="FULANO", empenhado=0, tipo="Emenda de Comissão", municipio="VILA MARIA", uf="RS")
    linhas = [dict(base, pago=34e6, natureza="Sociedade Empresária Limitada", favorecido="MPM LTDA", cod_favorecido="1"),
              dict(base, pago=1e6, natureza="Município", favorecido="MUNICIPIO DE VILA MARIA", cod_favorecido="2")]
    fatos = {f["tipo"]: f for f in grok.fatos_emendas(linhas, cad, "2026")}
    assert fatos["emenda_municipio"]["valor"] == 1e6
    assert fatos["emenda_favorecido"]["valor"] == 34e6 and "MPM LTDA" in fatos["emenda_favorecido"]["texto"]


# 06/12: objeto do PNCP com acento quebrado ("Ana Castelaâ€\x9d") virou "ANA CASTELAÂ" na manchete
def test_artista_com_acento_quebrado():
    assert shows.artista("Contratacao de apresentacao musical da cantora Ana Castelaâ€\x9d no dia 12 (doze) de "
                         "setembro de 2026", "") == "Ana Castela"


# 06/12: nome civil do cantor ia para o post ("José Jacson de Siqueira") em vez do nome artístico
def test_artista_prefere_nome_artistico_entre_aspas():
    assert shows.artista('Contratação de serviços artísticos destinados à apresentação do cantor José Jacson de\r\n'
                         'Siqueira dos Santos Júnior "Zé Vaqueiro", no dia 07/09/2026',
                         "ZE VAQUEIRO ORIGINAL MUSIC LTDA") == "Zé Vaqueiro"


# 06/12: "LIMÃO COM MEL" entre aspas virava "LIMÃO" (cortava no "COM")
def test_artista_entre_aspas_nao_corta_no_com():
    assert shows.artista("Contratação do Show Artístico da banda “LIMÃO COM MEL” a se realizar no evento",
                         "DAE GRAVAÇÕES E EDIÇÕES MUSICAIS LTDA") == "LIMÃO COM MEL"


def test_sancao_so_conta_se_alcanca_o_contratante():
    from robo.bases2 import alcanca
    base = {"categoria": "Impedimento/proibição de contratar com prazo determinado", "esfera": "MUNICIPAL",
            "uf_orgao": "MG", "orgao": "Prefeitura Municipal de Monte Carmelo (MG)",
            "abrangencia": "Em todos os Poderes da Esfera do órgão sancionador"}
    granja = {"esfera": "MUNICIPAL", "uf": "CE", "cidade": "Granja"}
    assert not alcanca(base, granja)  # sanção de Monte Carmelo não vale em Granja
    assert alcanca(base, {"esfera": "MUNICIPAL", "uf": "MG", "cidade": "Monte Carmelo"})
    assert not alcanca({**base, "categoria": "Multa"}, {"esfera": "MUNICIPAL", "uf": "MG", "cidade": "Monte Carmelo"})
    assert not alcanca({**base, "abrangencia": "No órgão sancionador"}, {"esfera": "MUNICIPAL", "uf": "MG", "cidade": "Monte Carmelo"})
    assert alcanca({**base, "categoria": "Declaração de Inidoneidade"}, granja)
    assert alcanca({**base, "abrangencia": "Todas as Esferas em todos os Poderes"}, granja)
    assert not alcanca({**base, "esfera": "FEDERAL"}, granja)


def test_aditivo_rescisao_e_mudanca_de_data_nao_sao_acrescimo():
    from robo.bases2 import acrescimo_real
    assert acrescimo_real({"tipoTermoContratoNome": "Termo de Rescisão", "valorAcrescido": 483000,
                           "qualificacaoAcrescimoSupressao": True}, 483000) == 0  # Japurá
    assert acrescimo_real({"tipoTermoContratoNome": "Termo Aditivo", "valorAcrescido": 200000,
                           "objetoTermoContrato": "ALTERAÇÃO DATA APRESENTAÇO"}, 200000) == 0  # Jaguariúna, 1º termo
    assert acrescimo_real({"tipoTermoContratoNome": "Termo Aditivo", "valorAcrescido": 30773.55,
                           "objetoTermoContrato": "ACRÉSCIMO DE VALOR EM RAZÃO DE REAGENDAMENTO"}, 200000) == 30773.55


def test_consorcio_e_credenciamento_misto_nao_viram_publicidade():
    """07/12: Consórcio de Saúde de Salinas saiu 3x como 'PUBLICIDADE DE ATÉ R$ 19,56 MI' (propaganda era R$ 501 mil)."""
    from robo import itens, qa
    f = {"tipo": "midia", "orgao": "CONSORCIO INTERMUNICIPAL DE SAUDE DO ENTORNO DE SALINAS", "uf": "MG",
         "municipio": "Salinas", "valor": 19556828.77, "objeto": "CREDENCIAMENTO ... PROPAGANDA VOLANTE"}
    assert "órgão não municipal: o post é sobre gasto da cidade" in qa.revisar(f, set())
    it = lambda d, q, u: {"descricao": d, "quantidade": q, "valorUnitarioEstimado": u, "valorTotal": q * u,
                          "unidadeMedida": "un", "materialOuServico": "S"}
    ok, motivo, _ = itens.verificar(f, [it("LOCAÇÃO DE PALCO E SONORIZAÇÃO", 100, 150000),
                                        it("SERVIÇO DE PROPAGANDA VOLANTE", 3760, 133.33)])
    assert not ok and "valor diferente do objeto" in motivo
    assert itens.verificar({"tipo": "midia", "valor": 55e6}, [it("SERVICO DE PUBLICIDADE E PROPAGANDA", 1, 55e6)])[0]


def test_manchete_de_secretaria_municipal_traz_a_cidade():
    """07/12: 'SECRETARIA MUNICIPAL DE COMUNICACAO SOCIAL FECHA...' segurado por não citar Mossoró."""
    from robo import outros_pncp
    f = outros_pncp.remanchetar({"tipo": "midia", "orgao": "SECRETARIA MUNICIPAL DE COMUNICACAO SOCIAL",
                                 "municipio": "Mossoró", "uf": "RN", "valor": 3150000.0, "qtd_contratos": 2})
    assert f["manchete_padrao"].startswith("SECRETARIA MUNICIPAL DE COMUNICACAO SOCIAL DE MOSSORÓ (RN) FECHA 2")


def test_congelamento_bloqueia_buffer_quando_ligado(monkeypatch):
    """07/12: com CONGELADO, só o post forte cria post no Buffer (07/12 noite: religado, CONGELADO = False)."""
    from robo import publicar
    monkeypatch.setenv("BUFFER_KEY", "x")
    monkeypatch.setattr(publicar, "CONGELADO", True)
    monkeypatch.setattr(publicar.requests, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("chamou o Buffer")))
    with pytest.raises(publicar.Congelado):
        publicar._gql("mutation { createPost(input: {}) { x } }")
    with pytest.raises(publicar.Congelado):
        publicar.criar_fio(["a"], None, "2026-12-08T10:00:00.000Z")
    assert publicar.agendar([{"texto": "x"}])[0][1].startswith("congelado")


def test_teto_dois_por_dia():
    """27/12 (João): 2 posts por dia em todos os caminhos (robô diário, post forte, posts do Grok)."""
    from robo import forte, pontos, publicar, verificar
    assert pontos.TETO_DIA == 2 and publicar.MAX_POR_DIA == 2 and not publicar.CONGELADO
    assert forte.MAX_DIA == 2 and verificar.MAX_POSTS_RODADA == 2


def test_artista_trio_nao_vira_nome_do_fornecedor():
    """07/12: Campinaçu, 'SHOW ARTÍSTICO COM O TRIO PARADA DURA E BANDA' saiu como 'Telefone Mudo'."""
    obj = ("CONTRATAÇÃO DA EMPRESA TELEFONE MUDO SHOWS E PROMOÇÕES ARTÍSTICAS LTDA, PELA REALIZAÇÃO DE SHOW ARTÍSTICO "
           "COM O TRIO PARADA DURA E BANDA COMO PARTE DA PROGRAMAÇÃO DO FESTEJO DA “15° FESTA DO PEÃO DE CAMPINAÇU")
    assert shows.artista(obj, "TELEFONE MUDO SHOWS E PROMOCOES ARTISTICAS LTDA") == "TRIO PARADA DURA"


# ------------------------------------------------------------------ post forte (07/12)
def test_forte_regra_cidade_gabinete_civil_de_al_nao_vale():
    """pncp 12200267000101/2026/102: Gabinete Civil de AL (sede Maceió) contratou João Gomes para Santana do Ipanema."""
    from robo import forte
    nomes = {"MACEIO|AL": "2704302", "SANTANA DO IPANEMA|AL": "2708006", "CAMPINACU|GO": "5204656"}
    f = {"orgao": "GABINETE CIVIL", "municipio": "Maceió", "cod_ibge": "2704302", "uf": "AL",
         "objeto": "serviços do cantor João Gomes para apresentação musical durante as comemorações alusivas à "
                   "emancipação política do município de Santana do Ipanema"}
    assert "não municipal" in forte.regra_cidade(f, nomes)
    f2 = dict(f, orgao="MUNICIPIO DE MACEIO")
    assert "outra cidade" in forte.regra_cidade(f2, nomes)
    g = {"orgao": "MUNICIPIO DE CAMPINACU", "municipio": "Campinaçu", "cod_ibge": "5204656", "uf": "GO",
         "objeto": "SHOW ARTÍSTICO COM O CANTOR EDUARDO COSTA NA 15° FESTA DO PEÃO DE CAMPINAÇU – GOIÁS"}
    assert forte.regra_cidade(g, nomes) == ""


def test_forte_verificador_descarta_texto_do_grok_que_muda_numero_ou_nome():
    from robo import forte
    fato = {"numeros": ["4", "413", "99,8", "2022"], "nomes": ["Campinaçu", "Eduardo Costa"]}
    ok = ("CAMPINAÇU (GO) CONTRATOU 4 SHOWS: R$ 413 POR MORADOR\n\nEduardo Costa.\n\n"
          "Na cidade, 99,8% não têm rede de esgoto (Censo 2022).\n\n#GastoPublico")
    assert forte.verificar(ok, fato) == []
    assert any("número" in e for e in forte.verificar(ok.replace("413", "415"), fato))
    assert any("nome" in e for e in forte.verificar(ok.replace("Eduardo Costa", "Gusttavo Lima"), fato))
    assert any("verbo" in e for e in forte.verificar(ok.replace("CONTRATOU", "PAGOU"), fato))
    assert any("@" in e for e in forte.verificar(ok + " @prefeitura", fato))


def test_dom_basilio_show_com_pix_nao_e_segurado_por_tamanho():
    """14/12: show real (Dom Basílio-BA, Desejo de Menina, R$ 250 mil, Pix + 97% sem esgoto + 91% repasse) saiu com
    327 caracteres e o QA segurou. Sem espaço, cai a linha do repasse; Pix e esgoto ficam."""
    f = dict(_show(), artista="Desejo de Menina", orgao="MUNICIPIO DE DOM BASILIO", municipio="Dom Basílio", uf="BA",
             valor=250000.0, valor_manchete="R$ 250 MIL", valor_exato="R$ 250.000,00", sem_esgoto=97.0, repasse_pct=91,
             pix={"autor": "Dep. Waldenor Pereira (PT-BA)", "total": 398_000, "mes": "202605", "mes_contrato": "202606"})
    p = redacao.montar(f, True)
    assert not p["erros"], p["erros"]
    c = p["corpo_sem_link"]
    assert redacao._tam(c) <= 280 and "emenda Pix" in c and "sem rede de esgoto" in c


def test_repasse_fica_quando_cabe():
    f = dict(_show(), artista="Encantus", orgao="MUNICIPIO DE X", municipio="X", uf="RN", repasse_pct=95)
    p = redacao.montar(f, True)
    assert "95% da receita" in p["corpo_sem_link"]


def test_cota_30d_do_buffer_bloqueia_sem_chamar(monkeypatch, tmp_path):
    """14/12: cota de 30 dias esgotada → nenhuma chamada até o reset; agendar devolve erro (post volta a concorrer)."""
    from robo import publicar
    # 27/12: o reset era fixo (26/12 09:24 UTC); depois dessa data o teste passou a falhar e derrubava a rodada
    RESET = int(datetime.now(publicar.timezone.utc).timestamp()) + 3 * 86400

    class R:
        status_code = 429
        text = '{"errors":[{"extensions":{"code":"RATE_LIMIT_EXCEEDED","window":"30d"}}]}'
        headers = {"x-ratelimit-reset": str(RESET), "Retry-After": "1118032"}
    chamadas = []
    monkeypatch.setenv("BUFFER_KEY", "x")
    monkeypatch.setattr(publicar, "COTA_ARQ", str(tmp_path / "cota.json"))
    monkeypatch.setattr(publicar.requests, "post", lambda *a, **k: chamadas.append(1) or R())
    with pytest.raises(publicar.BufferSemCota):
        publicar._gql("query { x }")
    assert len(chamadas) == 1  # não repete na cota de 30 dias
    with pytest.raises(publicar.BufferSemCota):
        publicar._gql("query { x }")
    assert len(chamadas) == 1  # bloqueio guardado em disco
    assert publicar.bloqueado_ate() == datetime.fromtimestamp(RESET, publicar.timezone.utc)
    assert publicar.agendar([{"texto": "x"}])[0][1].startswith("erro: cota")
    assert len(chamadas) == 1
    assert publicar.bloqueado_ate(datetime.fromtimestamp(RESET + 60, publicar.timezone.utc)) is None


def test_canal_do_buffer_em_cache(monkeypatch, tmp_path):
    from robo import publicar
    arq = tmp_path / "canal.json"
    arq.write_text('{"id": "c1", "name": "ImpostoFoiPra", "service": "twitter", "org": "o1"}')
    monkeypatch.setattr(publicar, "CANAL_ARQ", str(arq))
    monkeypatch.setattr(publicar, "_CANAL", {})
    monkeypatch.setattr(publicar, "_gql", lambda *a, **k: (_ for _ in ()).throw(AssertionError("chamou o Buffer")))
    assert publicar.canal_x()["id"] == "c1" and publicar.org_ids() == [{"id": "o1"}]


def test_buffer_recusou_libera_nova_tentativa_do_dia(monkeypatch, tmp_path):
    """28/12: cota do Buffer recusou os posts de 26/12 na 1ª tentativa e o dia ficou 'preparado' (ultima_rodada);
    as tentativas seguintes, já com a cota liberada, foram ignoradas. Falha no Buffer reabre o dia."""
    import json as _j
    from robo import publicar_pendentes as pp
    (tmp_path / "dados").mkdir()
    est = tmp_path / "dados" / "estado.json"
    est.write_text(_j.dumps({"ultima_rodada": "2026-12-26", "pub_dia": "2026-12-26", "pub_qtd": 2,
                             "pub_cat": {"ranking": 1, "area": 1}, "vistos": ["a", "b"],
                             "manchetes_dia": {"2026-12-26": ["M1", "M2"]}}))
    monkeypatch.setattr(pp, "RAIZ", tmp_path)
    posts = [{"id": "a", "categoria": "ranking", "manchete": "M1"}, {"id": "b", "categoria": "area", "manchete": "M2"}]
    res = [("x", "erro: cota de 30 dias do Buffer esgotada"), ("y", "erro: cota de 30 dias do Buffer esgotada")]
    pp._devolver_falhas(posts, res, "2026-12-26")
    e = _j.loads(est.read_text())
    assert e["ultima_rodada"] is None and e["pub_qtd"] == 0 and e["vistos"] == []
    assert e["manchetes_dia"]["2026-12-26"] == []


def test_auditoria_retroativa_acumulado_que_cresceu_nao_diverge():
    """28/12: 'XCMG recebeu R$ 288,67 mi em 2026' com o Portal hoje em R$ 294,45 mi é pagamento novo, não erro
    (abria issue de DIVERGE toda semana pedindo para apagar post certo). Portal com menos continua segurando."""
    from robo import auditoria as a
    p = {"corpo_sem_link": "XCMG BRASIL INDUSTRIA RECEBEU R$ 288,67 MILHÕES EM EMENDAS EM 2026\n\nPara quê: x"}
    cresceu = a._acumulou(p, [("segurar", "quem recebe: Portal mostra R$ 294,45 MILHÕES em 2026")])
    assert cresceu[0][0] == "aviso"
    caiu = a._acumulou(p, [("segurar", "quem recebe: Portal mostra R$ 280,1 MILHÕES em 2026")])
    assert caiu[0][0] == "segurar"


def test_duas_vagas_uma_para_contrato_com_pix():
    """Proposta 29/12: com teto 2, 1 vaga vai para ranking/temas e 1 para contrato (show com Pix na frente)."""
    from robo import pontos
    def c(tipo, valor, **k):
        return dict(id=f"{tipo}{valor}", tipo=tipo, valor=valor, objeto="", **k)
    cands = [c("ranking_uf", 1), c("area_x", 2), c("favorecido_y", 3),
             c("show", 900_000, artista="X"), c("show", 500_000, artista="Y", pix=True), c("midia", 2_000_000)]
    estado = {}
    esc = pontos.escolher(cands, estado, "2026-12-29", None)
    assert len(esc) == 2
    assert {pontos.categoria(f) for f in esc} == {"ranking", "show"}
    assert next(f for f in esc if f["tipo"] == "show").get("pix")


def test_sem_contrato_a_vaga_volta_para_temas():
    from robo import pontos
    cands = [dict(id="r", tipo="ranking_uf", valor=1, objeto=""), dict(id="a", tipo="area_x", valor=2, objeto="")]
    esc = pontos.escolher(cands, {}, "2026-12-29", None)
    assert [pontos.categoria(f) for f in esc] == ["ranking", "area"]

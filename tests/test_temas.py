"""Posts de substância: quem recebe (com porquê) e área (anos fechados, sem relator)."""
from robo import auditoria as A
from robo import redacao, temas

CAD = {}


def _linha(fav, cod, v, codigo, nat="Sociedade Empresária Limitada", ano="2026", autor="BANCADA DE MINAS GERAIS"):
    return dict(ano=ano, pago=v, natureza=nat, favorecido=fav, cod_favorecido=cod, codigo=codigo, autor=autor,
                municipio="BRASILIA", uf="DF", tipo="Emenda de Bancada")


def test_quem_recebe_tem_porque_e_nome_unico():
    linhas = [_linha("GENERAL MOTORS DO BRASIL LTDA", "1", 71e6, "E1"),
              _linha("GENERAL MOTORS DO NORDESTE LTDA", "2", 1e6, "E2")]
    funcoes = [dict(codigo="E1", acao="AQUISICAO DE VIATURAS", empenhado=71e6, ano="2025", funcao="Segurança pública")]
    f = temas.favorecidos(linhas, funcoes, CAD, "2026")[0]
    assert f["manchete_padrao"].startswith("GENERAL MOTORS DO BRASIL RECEBEU R$ 71 MILHÕES EM EMENDAS EM 2026")
    post = redacao.montar(f, True)
    assert "Para quê: Aquisicao de viaturas" in post["corpo_sem_link"] and not post["erros"]


def test_quem_recebe_sem_porque_nao_vira_post():
    linhas = [_linha("XYZ MAQUINAS LTDA", "9", 50e6, "SEM")]
    assert temas.favorecidos(linhas, [], CAD, "2026") == []


def test_area_exclui_relator_e_ano_aberto():
    f = [dict(ano="2024", tipo="Emenda de Bancada", funcao="Segurança pública", empenhado=500e6),
         dict(ano="2025", tipo="Emenda de Bancada", funcao="Segurança pública", empenhado=200e6),
         dict(ano="2025", tipo="Emenda de Relator", funcao="Segurança pública", empenhado=900e6)]
    r = temas.areas(f, 2025)[0]
    assert r["manchete_padrao"] == "EMENDAS PARA SEGURANÇA PÚBLICA CAÍRAM 60% EM 2025: R$ 200 MILHÕES"
    assert "sem emenda de relator" in r["linha_fato"] and "Pix" in r["linha_fato"]


def test_auditoria_area_recalcula_no_portal(monkeypatch):
    monkeypatch.setattr(A, "_PRINC", [[
        {"Tipo de Emenda": "Emenda de Bancada", "Nome Função": "Segurança pública", "Ano da Emenda": "2024",
         "Valor Empenhado": "500.000.000,00"},
        {"Tipo de Emenda": "Emenda de Bancada", "Nome Função": "Segurança pública", "Ano da Emenda": "2025",
         "Valor Empenhado": "200.000.000,00"}]])
    ok = {"corpo_sem_link": "EMENDAS PARA SEGURANÇA PÚBLICA CAÍRAM 60% EM 2025: R$ 200 MILHÕES"}
    assert A.conferir_area(ok) == []
    errado = {"corpo_sem_link": "EMENDAS PARA SEGURANÇA PÚBLICA CAÍRAM 70% EM 2025: R$ 200 MILHÕES"}
    assert any(g == "segurar" for g, _ in A.conferir_area(errado))


def test_area_que_so_mudou_de_classificacao_nao_vira_post():
    """Mesma ação saindo de Agricultura e entrando em Urbanismo: não é dinheiro novo."""
    base = dict(tipo="Emenda de Comissão", acao="APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL")
    f = [dict(base, ano="2024", funcao="Urbanismo", empenhado=1.0e9),
         dict(base, ano="2024", funcao="Agricultura", empenhado=2.5e9),
         dict(base, ano="2025", funcao="Urbanismo", empenhado=3.5e9),
         dict(base, ano="2025", funcao="Agricultura", empenhado=0.0)]
    assert [x for x in temas.areas(f, 2025) if x["funcao"] == "Urbanismo"] == []


def test_area_nao_compara_com_ano_cheio_de_multiplo():
    """2024 teve R$ 2,8 bi de comissão sem função ('Múltiplo'): compara 2025 com 2023."""
    b = dict(tipo="Emenda de Comissão", acao="X")
    f = [dict(b, ano="2023", funcao="Urbanismo", empenhado=2.0e9), dict(b, ano="2023", funcao="Saúde", empenhado=20e9),
         dict(b, ano="2024", funcao="Urbanismo", empenhado=1.7e9), dict(b, ano="2024", funcao="Múltiplo", empenhado=2.8e9),
         dict(b, ano="2024", funcao="Saúde", empenhado=20e9),
         dict(b, ano="2025", funcao="Urbanismo", empenhado=4.7e9), dict(b, ano="2025", funcao="Saúde", empenhado=20e9)]
    r = [x for x in temas.areas(f, 2025) if x["funcao"] == "Urbanismo"][0]
    assert "DE 2023 A 2025" in r["manchete_padrao"] and r["base"] == "2023"


def test_consolidados_batem_com_recalculo_independente():
    """Robô e auditoria (código próprio) chegam ao mesmo número; número adulterado é segurado."""
    import pytest
    cons = temas.consolidados(2025)
    if not cons:
        pytest.skip("bases do Siconfi/Bolsa Família ainda não baixadas")
    for f in cons:
        p = redacao.montar(f, True)
        assert not p["erros"] and A.conferir_consolidado(p) == []
        errado = dict(p, corpo_sem_link=p["corpo_sem_link"].replace(f["valor_manchete"], "99%", 1))
        assert any(g == "segurar" for g, _ in A.conferir_consolidado(errado))


def test_shows_consolidados_batem_com_auditoria_e_excluem_fora_do_padrao():
    import pytest
    from robo import acervo
    fs = list(acervo.carregar()["fatos"].values())
    cons = temas.shows_consolidados(fs)
    if not cons:
        pytest.skip("acervo vazio")
    for f in cons:
        p = redacao.montar(f, True)
        assert not p["erros"], p["erros"]
        assert not [m for g, m in A.conferir_shows_consolidados(p) if g == "segurar"]
    validos = temas.shows_validos(fs)
    assert all(f["valor"] < temas.OUTLIER_ABS for f in validos)  # o de R$ 5 mi (Toque Dez) nunca entra


def test_nome_de_artista_junta_variacoes():
    assert temas.norm_artista("Toque Dez") == temas.norm_artista("TOQUE DEZ E BANDA") == temas.norm_artista("Banda Toque Dez")

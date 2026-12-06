from robo.formato2 import candidatos, fator


def _v(trib, iss, pop=50000):
    return {"trib": trib, "iss": iss, "iptu": 1.0, "itbi": 1.0, "irrf": 1.0, "repasses": 100.0, "pop": pop}


def test_queda_real_com_iss_puxando():
    sic = {2022: {"1": _v(100, 50)}, 2023: {"1": _v(100, 50)}, 2024: {"1": _v(90, 40)}, 2025: {"1": _v(70, 20)}}
    c = candidatos(sic, set(), {"1": {2022: 1e6, 2025: 3e6}})
    assert len(c) == 1 and c[0]["motor"] == "iss" and c[0]["queda"] > 0.3


def test_pico_na_base_ou_implausivel_ou_pequena_fica_fora():
    sic = {2022: {"1": _v(50, 10)}, 2023: {"1": _v(100, 50)}, 2024: {"1": _v(90, 40)}, 2025: {"1": _v(40, 5)}}
    assert candidatos(sic, set(), {}) == []  # 2023 foi pico
    sic[2022]["1"] = _v(100, 50)
    assert candidatos(sic, {("1", 2023)}, {}) == []
    sic2 = {a: {"1": {**v["1"], "pop": 5000}} for a, v in sic.items()}
    assert candidatos(sic2, set(), {}) == []


def test_imposto_zerado_em_algum_ano_nao_e_motor():
    sic = {2022: {"1": _v(100, 0)}, 2023: {"1": _v(100, 50)}, 2024: {"1": _v(90, 40)}, 2025: {"1": _v(70, 20)}}
    assert candidatos(sic, set(), {}) == []


def test_fator_ipca():
    assert round(fator(2022), 4) == round(1.0462 * 1.0483 * 1.0426, 4)


def test_vezes_nunca_arredonda_para_cima_sem_quase():
    from robo.formato2 import vezes
    assert vezes(1.5, 16.4) == "QUASE 11 VEZES"
    assert vezes(1, 3.2) == "MAIS DE 3 VEZES"
    assert vezes(1, 1.45) == "45%"


def test_post_sem_causalidade_e_ate_280():
    from robo.formato2 import checar_post, montar_post
    c = dict(motor="iss", queda=.226, trib_base=27.4e6, trib_2025=21.2e6, motor_base=14.9e6, motor_2025=5.7e6,
             emendas_base=1.5e6, emendas_2025=16.4e6)
    show = {"artista": "Artista Com Nome Bem Comprido Demais", "valor_manchete": "R$ 650 MIL", "data_curta": "contrato 12/10/26"}
    t = montar_post(c, "Novo Repartimento", "PA", show)
    assert checar_post(t) == [] and len(t) <= 280
    assert "liga uma coisa à outra" in checar_post(t.replace("Emendas:", "Emendas compensaram:"))


def test_reclassificacao_detectada():
    from robo.formato2 import reclassificou
    antes = {"RO1.1.1.8.02.3.0": ("ISS", 15e6)}
    depois_troca = {"RO1.1.1.4.51.1.0": ("ISS", 5e6), "RO1.1.1.4.51.2.0": ("ISS - Dívida Ativa", 10e6)}
    assert reclassificou({2022: antes, 2023: antes, 2024: antes, 2025: depois_troca}) is True
    assert reclassificou({2022: antes, 2023: antes, 2024: antes, 2025: {"RO1.1.1.4.51.1.0": ("ISS", 5e6)}}) is False

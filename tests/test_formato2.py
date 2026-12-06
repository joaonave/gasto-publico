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

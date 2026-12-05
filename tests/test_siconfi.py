"""Siconfi: valores líquidos, sem intraorçamentária (números reais de BH 2024, sonda de 05/12/2026)."""
from robo import siconfi

B, F, O = "Receitas Brutas Realizadas", "Deduções - FUNDEB", "Outras Deduções da Receita"
BH = [("RO1.0.0.0.00.0.0", B, 18588628556.05), ("RO1.0.0.0.00.0.0", F, 707217237.76), ("RO1.0.0.0.00.0.0", O, 22391013.52),
      ("RO1.1.0.0.00.0.0", B, 7324260742.48), ("RO1.1.0.0.00.0.0", O, 11112423.97),
      ("RO1.7.0.0.00.0.0", B, 9014204596.28), ("RO1.7.0.0.00.0.0", F, 707217237.76), ("RO1.7.0.0.00.0.0", O, 1169912.13),
      ("RO2.0.0.0.00.0.0", B, 701467036.61), ("RO2.0.0.0.00.0.0", O, 11242709.82), ("RO2.4.0.0.00.0.0", B, 34126936.92),
      ("RI7.0.0.0.00.0.0", B, 1182686444.4), ("TotalReceitas", B, 20481942816.59)]


def test_resumo_bh_2024():
    r = siconfi.resumo([{"cod_conta": c, "coluna": col, "valor": v, "populacao": 2315560} for c, col, v in BH])
    assert r["trib"] == 7313148318.51
    assert r["repasses"] == 8339944383.31
    assert r["total"] == 18549244631.56  # sem intraorçamentária (RI7) e sem deduções
    assert r["alertas"] == []


def test_sem_dca_nao_vira_zero():
    assert siconfi.resumo([]) is None

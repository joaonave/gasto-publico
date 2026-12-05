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

import pytest


@pytest.fixture(autouse=True)
def _buffer_isolado(monkeypatch, tmp_path):
    """Testes não leem o bloqueio de cota nem o cache de canal reais (dados/buffer_*.json)."""
    from robo import publicar
    monkeypatch.setattr(publicar, "COTA_ARQ", str(tmp_path / "buffer_cota.json"))
    monkeypatch.setattr(publicar, "CANAL_ARQ", str(tmp_path / "buffer_canal.json"))
    monkeypatch.setattr(publicar, "_CANAL", {})

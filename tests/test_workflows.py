"""Workflow com YAML inválido falha sem rodar nada (aconteceu em 06/12 com o de bases 2)."""
from pathlib import Path

import yaml


def test_workflows_sao_yaml_valido():
    for arq in (Path(__file__).resolve().parent.parent / ".github" / "workflows").glob("*.yml"):
        assert isinstance(yaml.safe_load(arq.read_text(encoding="utf-8")), dict), arq.name

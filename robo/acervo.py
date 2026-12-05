"""Acervo de contratos candidatos dos últimos 6 meses (PNCP), montado aos poucos.

A rodada diária só lia o dia anterior (e no máximo 7 dias para trás). O acervo guarda os candidatos
(show com artista, publicidade, compra inusitada) de até 180 dias, para o robô escolher o mais relevante do período.

Cada execução avança alguns dias para trás até cobrir a janela, e depois só completa os dias que faltam.
Uso: python -m robo.acervo [minutos]
"""
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

from . import config, outros_pncp, pncp, shows

RAIZ = Path(__file__).resolve().parent.parent
ARQ = RAIZ / "dados" / "acervo.json"


def carregar():
    if not ARQ.exists():
        return {"dias": [], "fatos": {}}
    a = json.loads(ARQ.read_text(encoding="utf-8"))
    # o nome do artista é recalculado com a regra atual (corrige o que entrou com regra antiga, ex.: "MUSICAL")
    for f in a["fatos"].values():
        if f.get("tipo") == "show" and f.get("objeto"):
            f["artista"] = shows.artista(f["objeto"], f.get("fornecedor", ""))
    return a


def salvar(a):
    limite = (date.today() - timedelta(days=config.IDADE_MAX_DIAS + 5)).isoformat()
    # tira o que saiu da janela (pela data de assinatura)
    a["fatos"] = {k: f for k, f in a["fatos"].items() if _iso(f.get("data_assinatura")) >= limite}
    a["dias"] = sorted(set(a["dias"]))[-(config.IDADE_MAX_DIAS + 10):]
    ARQ.parent.mkdir(exist_ok=True)
    ARQ.write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")


def _iso(dmy):
    try:
        d, m, y = (dmy or "").split("/")
        return f"{y}-{m}-{d}"
    except ValueError:
        return ""


def candidatos_do_dia(dia):
    contratos = pncp.contratos_do_dia(dia)
    c = [f for f in shows.selecionar(contratos) if f.get("artista")] + outros_pncp.selecionar(contratos)
    for f in c:
        f.pop("nota", None)
    return c


def atualizar(minutos=40):
    """Completa os dias que faltam na janela, do mais recente para o mais antigo, dentro do tempo."""
    a = carregar()
    feitos = set(a["dias"])
    fim = time.time() + minutos * 60
    hoje = date.today()
    novos = 0
    for k in range(1, config.IDADE_MAX_DIAS + 1):
        if time.time() > fim:
            break
        dia = (hoje - timedelta(days=k)).strftime("%Y%m%d")
        if dia in feitos:
            continue
        try:
            for f in candidatos_do_dia(dia):
                a["fatos"][f["id"]] = f
                novos += 1
            a["dias"].append(dia)
        except Exception as e:  # noqa: BLE001
            print(f"  acervo {dia}: {str(e)[:120]}")
            break  # PNCP instável: para e tenta na próxima execução
        salvar(a)  # grava a cada dia (execução pode ser interrompida)
    salvar(a)
    print(f"Acervo: {len(a['dias'])} dias, {len(a['fatos'])} candidatos (+{novos} nesta execução)")
    return a


if __name__ == "__main__":
    atualizar(int(sys.argv[1]) if len(sys.argv) > 1 else 40)

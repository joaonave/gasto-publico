"""Busca na base de fatos sem abrir o arquivo inteiro (economiza tokens do Grok).

Uso: python -m robo.buscar "Viçosa RN"        (cidade, parlamentar, artista, fornecedor ou partido)
     python -m robo.buscar "Weverton" --tipo emenda_autor --max 5
Mostra id, situação, valor, números e link de cada fato encontrado, em poucas linhas.
"""
import sys

from .verificar import _sa, carregar_base


def buscar(base, termo, tipo=None, maximo=8):
    palavras = _sa(termo).split()
    achados = []
    for f in base.values():
        if tipo and not f["tipo"].startswith(tipo):
            continue
        alvo = _sa(" ".join(str(f.get(k) or "") for k in
                            ("texto", "municipio", "uf", "parlamentar", "partido", "artista", "fornecedor", "prefeito", "favorecido",
                             "funcao")))
        if all(p in alvo.split() or p in alvo for p in palavras):
            achados.append(f)
    achados.sort(key=lambda f: (f["tipo"] != "indicador_municipio", -(f.get("valor") or 0)))
    return achados[:maximo]


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    opc = {argv[i]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith("--")}
    termo = " ".join(a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or not argv[i - 1].startswith("--")))
    base = carregar_base(opc.get("--base"))
    achados = buscar(base, termo, opc.get("--tipo"), int(opc.get("--max", 8)))
    for f in achados:
        nums = ", ".join(f"{k}={v}" for k, v in f["numeros"].items() if v is not None)
        print(f"{f['id']} | {f['situacao']} | {f['valor_txt']} | {f['texto'][:120]}")
        print(f"    números: {nums} | partido: {f.get('partido') or '-'} | {f.get('link') or ''}")
    print(f"{len(achados)} fato(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

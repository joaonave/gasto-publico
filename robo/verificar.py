"""Verificador das respostas escritas pelo Grok. Sem IA: regras fixas contra a base de fatos.

Entrada (JSON): [{"alvo": "link do post", "texto": "...", "fatos": ["pncp:...", "mun:3106200"]}, ...]
Uso: python -m robo.verificar respostas.json [--base fatos.json|URL, padrão: a do dia no GitHub] [--historico historico.jsonl] [--registrar]
Saída: cada resposta com APROVADA ou REPROVADA e os motivos. Código de saída 1 se alguma for reprovada.
--registrar grava as aprovadas no histórico (usado no equilíbrio entre partidos da semana).
"""
import json
import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE_PADRAO = RAIZ / "saida" / "grok" / "fatos.json"
LIMITE = 280
PARTIDO_MAX = 0.40     # nenhum partido acima de 40% das respostas da semana...
PARTIDO_MIN_N = 5      # ...quando já há pelo menos 5 respostas com partido
_ACUSACAO = re.compile(r"corrup|desvi|roub|superfatur|propina|ladr|crime|crimin|fraud|il[ée]gal|esquema|mamata|"
                       r"bandid|quadrilha|lavagem|rachadinha|safad|vagabund", re.IGNORECASE)
_PAGO = re.compile(r"\bPAG(A|AM|OU|ARAM|O|OS|AR|ANDO)\b|\bDESEMBOLS", re.IGNORECASE)
_EMPENHO = re.compile(r"\bEMPENH", re.IGNORECASE)
_MULT = {"mil": 1e3, "mi": 1e6, "milhao": 1e6, "milhoes": 1e6, "bi": 1e9, "bilhao": 1e9, "bilhoes": 1e9}
_DINHEIRO = re.compile(r"R\$\s*([\d.]+(?:,\d+)?)\s*(mil|mi|milh[ãa]o|milh[õo]es|bi|bilh[ãa]o|bilh[õo]es)?\b",
                       re.IGNORECASE)
_PCT = re.compile(r"(\d+(?:,\d+)?)\s*%")
_DATA = re.compile(r"\b\d{1,2}/\d{1,2}(/\d{2,4})?\b")
_NUM = re.compile(r"\b\d[\d.]*(?:,\d+)?\b")


def _sa(t):
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def _tam(texto):
    t = re.sub(r"https?://\S+", "x" * 23, texto)
    return len(t) + sum(1 for c in t if ord(c) > 0xFFFF)


def _valor(txt):
    """'1.500.000,00' -> (1500000.0, casas decimais escritas)."""
    inteiro, _, dec = txt.partition(",")
    return float(inteiro.replace(".", "") + ("." + dec if dec else "")), len(dec)


def _bate(escrito, casas, mult, alvo):
    """O número escrito é o valor do fato arredondado na precisão em que foi escrito?"""
    tol = 0.5 * 10 ** (-casas) * mult + 0.01
    return abs(escrito * mult - alvo) <= tol


def numeros_do_texto(texto):
    """[(tipo, valor, casas, mult, trecho)] — dinheiro, porcentagem e números soltos (sem datas e anos)."""
    achados, resto = [], _DATA.sub(" ", texto)
    for m in _DINHEIRO.finditer(resto):
        v, casas = _valor(m.group(1))
        mult = _MULT.get(_sa(m.group(2) or ""), 1)
        achados.append(("dinheiro", v, casas, mult, m.group(0)))
    resto = _DINHEIRO.sub(" ", resto)
    for m in _PCT.finditer(resto):
        v, casas = _valor(m.group(1))
        achados.append(("pct", v, casas, 1, m.group(0)))
    resto = _PCT.sub(" ", resto)
    for m in _NUM.finditer(resto):
        v, casas = _valor(m.group(0))
        if casas == 0 and (v < 10 or 1990 <= v <= 2035):
            continue  # contagem pequena ou ano
        palavra = (_sa(resto[m.end():m.end() + 12]).split() or [""])[0].strip(".,;:!?")
        mult = _MULT.get(palavra, 1)
        achados.append(("numero", v, casas, mult, m.group(0)))
    return achados


BASE_URL = "https://github.com/joaonave/gasto-publico/releases/download/grok/fatos.json"


def carregar_base(origem=None):
    origem = str(origem or (BASE_PADRAO if BASE_PADRAO.exists() else BASE_URL))
    if origem.startswith("http"):
        import requests
        d = requests.get(origem, timeout=120).json()
    else:
        d = json.loads(Path(origem).read_text(encoding="utf-8"))
    return {f["id"]: f for f in d["fatos"]}


def _partidos_semana(historico):
    limite = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    c = Counter()
    for r in historico:
        if r.get("quando", "") >= limite:
            for p in set(r.get("partidos") or []):
                c[p] += 1
    return c


def verificar(resp, base, contagem):
    """Motivos de reprovação (vazia = aprovada). contagem = partidos já usados na semana (é atualizada)."""
    texto = resp.get("texto") or ""
    ids = resp.get("fatos") or []
    motivos = []
    if not texto.strip():
        return ["texto vazio"]
    if _tam(texto) > LIMITE:
        motivos.append(f"passa de {LIMITE} caracteres ({_tam(texto)})")
    if "@" in texto:
        motivos.append("tem @ (robô não pode mencionar)")
    if re.search(r"https?://", texto):
        motivos.append("link no texto")
    letras = [c for c in texto if c.isalpha()]
    if letras and sum(c.isupper() for c in letras) / len(letras) > 0.5:
        motivos.append("texto em CAIXA ALTA (resposta vai em texto normal)")
    if _ACUSACAO.search(texto):
        motivos.append(f"palavra de acusação ({_ACUSACAO.search(texto).group(0)})")
    if not ids:
        motivos.append("sem fato citado")
    faltam = [i for i in ids if i not in base]
    if faltam:
        motivos.append(f"fato não está na base: {', '.join(faltam[:3])}")
    fatos = [base[i] for i in ids if i in base]
    sit = {f["situacao"] for f in fatos if f["situacao"] != "indicador"}
    if _PAGO.search(texto) and (not sit or sit != {"pago"}):
        motivos.append(f"diz que pagou, mas o fato está como {', '.join(sorted(sit)) or 'sem situação'}")
    if _EMPENHO.search(texto) and "empenhado" not in sit:
        motivos.append("diz empenho, mas nenhum fato citado está empenhado")
    if any(f.get("valor_e_teto") for f in fatos) and not re.search(r"\bat[ée]\b", _sa(texto)):
        motivos.append("valor de publicidade é teto: escreva 'de até'")
    # todo número do texto tem que sair dos fatos citados
    disponiveis = [v for f in fatos for v in f.get("numeros", {}).values() if isinstance(v, (int, float))]
    for tipo, v, casas, mult, trecho in numeros_do_texto(texto):
        if not any(_bate(v, casas, mult, alvo) for alvo in disponiveis):
            motivos.append(f"número sem fato: {trecho}")
    # equilíbrio entre partidos na semana
    partidos = sorted({f["partido"] for f in fatos if f.get("partido")})
    total = sum(contagem.values())
    for p in partidos:
        if total + 1 >= PARTIDO_MIN_N and (contagem[p] + 1) / (total + 1) > PARTIDO_MAX:
            motivos.append(f"equilíbrio: {p} passaria de {int(PARTIDO_MAX * 100)}% das respostas da semana "
                           f"({contagem[p] + 1} de {total + 1})")
    if not motivos:
        contagem.update(partidos)
        resp["partidos"] = partidos
    return motivos


def main(argv):
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    opc = {argv[i]: argv[i + 1] for i in range(1, len(argv) - 1) if argv[i].startswith("--") and argv[i] != "--registrar"}
    respostas = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    base = carregar_base(opc.get("--base"))
    hist_arq = Path(opc["--historico"]) if "--historico" in opc else None
    historico = []
    if hist_arq and hist_arq.exists():
        historico = [json.loads(l) for l in hist_arq.read_text(encoding="utf-8").splitlines() if l.strip()]
    contagem = _partidos_semana(historico)
    aprovadas, reprovadas = [], 0
    for i, r in enumerate(respostas, 1):
        motivos = verificar(r, base, contagem)
        print(f"[{i}] {'APROVADA' if not motivos else 'REPROVADA'} | {r.get('alvo', '')}")
        print("    " + (r.get("texto") or "").replace("\n", "\n    "))
        for m in motivos:
            print(f"    - {m}")
        if motivos:
            reprovadas += 1
        else:
            aprovadas.append(r)
    if hist_arq and "--registrar" in argv and aprovadas:
        agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with hist_arq.open("a", encoding="utf-8") as fh:
            for r in aprovadas:
                fh.write(json.dumps({"quando": agora, "alvo": r.get("alvo"), "fatos": r.get("fatos"),
                                     "partidos": r.get("partidos", [])}, ensure_ascii=False) + "\n")
    print(f"\n{len(aprovadas)} aprovadas, {reprovadas} reprovadas")
    return 1 if reprovadas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

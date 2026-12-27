"""Verificador das respostas escritas pelo Grok. Sem IA: regras fixas contra a base de fatos.

Entrada (JSON): [{"alvo": "link do post", "texto": "...", "fatos": ["pncp:...", "mun:3106200"]}, ...]
Uso: python -m robo.verificar textos.json [--modo resposta|post] [--base fatos.json|URL] [--historico historico.jsonl]
                              [--registrar] [--publicar]
- modo resposta (padrão): resposta a post de outra conta. Texto normal, sem hashtag obrigatória. Não publica.
- modo post: post do próprio canal. 1ª linha = manchete em CAIXA ALTA; o resto em texto normal; #GastoPublico
  obrigatória; sem link (o link oficial do 1º fato vai no 1º comentário, montado pelo código). Fato que o robô ou
  o Grok já publicou (30 dias) reprova.
- --publicar (só modo post, precisa de BUFFER_KEY no ambiente): agenda no Buffer as aprovadas, no máximo 3 por vez.
Saída: cada texto com APROVADO ou REPROVADO e os motivos. Código de saída 1 se algum for reprovado.
--registrar grava os aprovados no histórico (equilíbrio entre partidos e repetição).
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
MAX_POSTS_RODADA = 2   # posts do canal que o Grok agenda por vez (27/12: 2 por dia; antes 3)
REPETIR_DIAS = 30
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
        for i in range(3):  # download da base: leitura, pode repetir
            try:
                d = requests.get(origem, timeout=120).json()
                break
            except (requests.RequestException, ValueError):
                if i == 2:
                    raise
                import time
                time.sleep(10 * (i + 1))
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


def ja_publicados(historico):
    """ids de fatos já publicados: pelo robô (dados/estado.json) e pelo Grok (histórico, 30 dias)."""
    ids = set()
    est = RAIZ / "dados" / "estado.json"
    if est.exists():
        ids |= {f"pncp:{v}" for v in json.loads(est.read_text(encoding="utf-8")).get("vistos", [])}
    limite = (datetime.now(timezone.utc) - timedelta(days=REPETIR_DIAS)).isoformat()
    ids |= {i for r in historico if r.get("modo") == "post" and r.get("quando", "") >= limite
            for i in r.get("fatos") or [] if not i.startswith("mun:")}
    return ids


def _forma_post(texto, publicados, ids):
    motivos = []
    linhas = [l for l in texto.split("\n") if l.strip()]
    manchete = linhas[0] if linhas else ""
    letras = [c for c in manchete if c.isalpha()]
    if not letras or sum(c.isupper() for c in letras) / len(letras) < 0.8:
        motivos.append("1ª linha tem que ser a manchete em CAIXA ALTA")
    resto = " ".join(l for l in linhas[1:] if not l.strip().startswith("#"))
    letras = [c for c in resto if c.isalpha()]
    if not letras:
        motivos.append("falta o comentário embaixo da manchete")
    elif sum(c.isupper() for c in letras) / len(letras) > 0.5:
        motivos.append("comentário em CAIXA ALTA (só a manchete vai em caixa alta)")
    if "#GastoPublico" not in texto:
        motivos.append("falta #GastoPublico")
    repetidos = [i for i in ids if i in publicados]
    if repetidos:
        motivos.append(f"fato já publicado: {', '.join(repetidos[:2])}")
    return motivos


def verificar(resp, base, contagem, modo="resposta", publicados=frozenset()):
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
    if modo == "post":
        motivos += _forma_post(texto, publicados, ids)
    else:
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
    tipos = {f.get("tipo") for f in fatos}
    # emenda aplicada na cidade (inclui gasto federal) ou paga a empresa/entidade não é dinheiro da prefeitura
    if tipos & {"emenda_local_funcao", "emenda_favorecido"} and re.search(r"\bprefeitura\b", _sa(texto)) and \
            "emenda_municipio" not in tipos and "emenda_destino" not in tipos:
        motivos.append("fato de localidade/favorecido não é verba da prefeitura: não escreva 'prefeitura'")
    if "emenda_favorecido" in tipos and re.search(r"\b(dono|socio|amigo|parente|ligad|favoreceu|favorecimento)", _sa(texto)):
        motivos.append("favorecido: só o fato (recebeu pagamentos de emendas), sem insinuar relação com o autor")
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


def publicar_posts(aprovadas, base):
    """Agenda no Buffer (post do canal + 1º comentário com a fonte oficial). Devolve só os agendados."""
    import os
    from . import publicar
    if not os.environ.get("BUFFER_KEY"):
        print("\nsem BUFFER_KEY no ambiente: nada publicado")
        return []
    from . import auditoria
    posts, conferidas = [], []
    for r in aprovadas:
        # QA independente: contrato citado é reconferido no PNCP (valor da base = valor da fonte)
        divergente = False
        for i in r["fatos"]:
            if not i.startswith("pncp:"):
                continue
            c = auditoria.contrato(base[i].get("link"))
            if c is None:
                print(f"  aviso: PNCP indisponível, {i} não reconferido")
            elif not c or abs(auditoria._valor(c) - (base[i].get("valor") or 0)) > 0.005 * max(1, base[i].get("valor") or 0):
                print(f"  SEGURADO pela auditoria: {i} não confere com o PNCP")
                divergente = True
        if divergente:
            continue
        conferidas.append(r)
    aprovadas = conferidas
    for r in aprovadas:
        link = next((base[i]["link"] for i in r["fatos"] if base[i].get("link") and not i.startswith("mun:")), "")
        posts.append({"texto": r["texto"], "corpo_sem_link": r["texto"], "link": link,
                      "variante_link": "resposta" if link else "", "card": ""})
    ok = []
    for r, (_, res) in zip(aprovadas, publicar.agendar(posts)):
        print(f"  Buffer: {res}")
        if res.startswith("agendado"):
            ok.append(dict(r, buffer=res))
    return ok


def main(argv):
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    flags = ("--registrar", "--publicar")
    opc = {argv[i]: argv[i + 1] for i in range(1, len(argv) - 1) if argv[i].startswith("--") and argv[i] not in flags}
    modo = opc.get("--modo", "resposta")
    if modo not in ("resposta", "post"):
        print("--modo tem que ser resposta ou post")
        return 2
    respostas = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    base = carregar_base(opc.get("--base"))
    hist_arq = Path(opc["--historico"]) if "--historico" in opc else None
    historico = []
    if hist_arq and hist_arq.exists():
        historico = [json.loads(l) for l in hist_arq.read_text(encoding="utf-8").splitlines() if l.strip()]
    contagem = _partidos_semana(historico)
    publicados = ja_publicados(historico) if modo == "post" else set()
    aprovadas, reprovadas = [], 0
    for i, r in enumerate(respostas, 1):
        motivos = verificar(r, base, contagem, modo, publicados)
        if not motivos and modo == "post":
            if len(aprovadas) >= MAX_POSTS_RODADA:
                motivos = [f"passa do limite de {MAX_POSTS_RODADA} posts por rodada"]
            publicados |= set(r.get("fatos") or [])
        print(f"[{i}] {'APROVADO' if not motivos else 'REPROVADO'} | {r.get('alvo', '')}")
        print("    " + (r.get("texto") or "").replace("\n", "\n    "))
        for m in motivos:
            print(f"    - {m}")
        if motivos:
            reprovadas += 1
        else:
            aprovadas.append(r)
    if "--publicar" in argv and aprovadas:
        if modo != "post":
            print("\n--publicar só vale para --modo post (resposta automática é proibida pelo X)")
            return 2
        aprovadas = publicar_posts(aprovadas, base)
    if hist_arq and "--registrar" in argv and aprovadas:
        agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with hist_arq.open("a", encoding="utf-8") as fh:
            for r in aprovadas:
                fh.write(json.dumps({"quando": agora, "modo": modo, "alvo": r.get("alvo"), "fatos": r.get("fatos"),
                                     "partidos": r.get("partidos", []), "buffer": r.get("buffer", "")},
                                    ensure_ascii=False) + "\n")
    print(f"\n{len(aprovadas)} aprovados, {reprovadas} reprovados")
    return 1 if reprovadas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

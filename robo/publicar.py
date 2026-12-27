"""Publicação no X via API do Buffer (GraphQL). Distribui os posts ao longo do dia."""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

API = "https://api.buffer.com"
BRT = timezone(timedelta(hours=-3))

MAX_POR_DIA = 2        # teto de posts agendados por execução (27/12: 2 por dia; antes 6)
INICIO_H, FIM_H = 8, 21
INTERVALO_MIN = 75


# 07/12/2026 (João): formatos antigos CONGELADOS. Nada vai ao Buffer, exceto o "post forte" (robo/forte.py),
# que entra pelo contexto liberar_forte(). Coleta, base e auditoria continuam. Para descongelar: CONGELADO = False.
CONGELADO = False  # 07/12 noite (João): publicação automática religada; 27/12: 2 por dia
_FORTE = {"ativo": False}


class Congelado(RuntimeError):
    pass


class BufferSemCota(requests.HTTPError):
    """Cota de 30 dias da API do Buffer esgotada: nenhuma chamada até o reset (14/12: a semana inteira ficou sem post)."""


_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COTA_ARQ = os.path.join(_RAIZ, "dados", "buffer_cota.json")
CANAL_ARQ = os.path.join(_RAIZ, "dados", "buffer_canal.json")


def bloqueado_ate(agora=None):
    """Data (UTC) até a qual a cota de 30 dias está esgotada, ou None."""
    try:
        with open(COTA_ARQ, encoding="utf-8") as fh:
            ate = datetime.fromisoformat(json.load(fh)["ate"])
    except (OSError, ValueError, KeyError):
        return None
    return ate if (agora or datetime.now(timezone.utc)) < ate else None


def _marcar_sem_cota(r):
    """Guarda o reset informado pelo Buffer (x-ratelimit-reset em epoch; senão Retry-After em segundos)."""
    agora = datetime.now(timezone.utc)
    reset = str(r.headers.get("x-ratelimit-reset") or "")
    ra = str(r.headers.get("Retry-After") or r.headers.get("retry-after") or "")
    if reset.isdigit() and int(reset) > agora.timestamp():
        ate = datetime.fromtimestamp(int(reset), timezone.utc)
    elif ra.isdigit():
        ate = agora + timedelta(seconds=int(ra))
    else:
        ate = agora + timedelta(days=1)
    try:
        with open(COTA_ARQ, "w", encoding="utf-8") as fh:
            json.dump({"ate": ate.isoformat(), "motivo": "RATE_LIMIT_EXCEEDED 30d"}, fh)
    except OSError:
        pass
    return ate


class liberar_forte:
    """Único caminho para criar post no Buffer enquanto CONGELADO."""
    def __enter__(self):
        _FORTE["ativo"] = True

    def __exit__(self, *a):
        _FORTE["ativo"] = False


def _gql(query, variables=None, tentativas=3, espera=5):
    if CONGELADO and "createPost" in query and not _FORTE["ativo"]:
        raise Congelado("formatos antigos congelados (07/12): só o post forte vai ao Buffer")
    return _gql_real(query, variables, tentativas, espera)


def _gql_real(query, variables=None, tentativas=3, espera=5):
    """Chamada ao Buffer. Repete só quando é seguro: 429 (o Buffer recusou antes de processar) e, em leitura,
    erro de conexão. Mutação (criar post) nunca é repetida após timeout/5xx: poderia duplicar o post."""
    leitura = not query.lstrip().startswith("mutation")
    ate = bloqueado_ate()
    if ate:
        raise BufferSemCota(f"cota de 30 dias do Buffer esgotada até {ate.astimezone(BRT):%d/%m %H:%M} (sem chamada)")
    for i in range(1, tentativas + 1):
        try:
            r = requests.post(API, timeout=60, json={"query": query, "variables": variables or {}},
                              headers={"Authorization": f"Bearer {os.environ['BUFFER_KEY']}",
                                       "Content-Type": "application/json"})
        except requests.ConnectionError:
            if not leitura or i == tentativas:
                raise
            time.sleep(espera * i)
            continue
        if r.status_code == 429 and "RATE_LIMIT_EXCEEDED" in r.text and '"30d"' in r.text:
            ate = _marcar_sem_cota(r)  # 07/12: cota de 30 dias esgotada; esperar só queima o Actions e a cota
            raise BufferSemCota(f"cota de 30 dias do Buffer esgotada até {ate.astimezone(BRT):%d/%m %H:%M}", response=r)
        if r.status_code == 429 and i < tentativas:
            ra = r.headers.get("Retry-After") or r.headers.get("retry-after") or ""
            pausa = min(int(ra), 600) if ra.isdigit() else espera * 2 ** i
            print(f"  Buffer 429 (tentativa {i}/{tentativas}): espera {pausa}s | {r.text[:160]}", file=sys.stderr)
            time.sleep(pausa)
            continue
        break
    if r.status_code == 429:
        hdr = {k: v for k, v in r.headers.items() if "rate" in k.lower() or "retry" in k.lower()}
        raise requests.HTTPError(f"429 do Buffer: {r.text[:300]} | {hdr}", response=r)
    r.raise_for_status()
    corpo = r.json()
    if corpo.get("errors"):
        raise RuntimeError(f"Buffer: {corpo['errors']}")
    return corpo["data"]


_CANAL = {}


def canal_x():
    """Canal do X no Buffer (guardado na execução: cada consulta a mais conta no limite de requisições)."""
    if _CANAL:
        return _CANAL
    try:  # cache em disco: org e canal não mudam; poupa 2 chamadas por execução (cota de 1000 em 30 dias)
        with open(CANAL_ARQ, encoding="utf-8") as fh:
            c = json.load(fh)
        if c.get("id") and c.get("org"):
            _CANAL.update(c)
            return _CANAL
    except (OSError, ValueError):
        pass
    _CANAL.update(_canal_x())
    try:
        with open(CANAL_ARQ, "w", encoding="utf-8") as fh:
            json.dump(_CANAL, fh, ensure_ascii=False)
    except OSError:
        pass
    return _CANAL


def org_ids(canal=None):
    """Organização do canal do X (do cache): evita a consulta 'account' a cada listagem."""
    canal = canal or canal_x()
    if canal.get("org"):
        return [{"id": canal["org"]}]
    return _gql("query { account { organizations { id } } }")["account"]["organizations"]


def _canal_x():
    orgs = _gql("query { account { organizations { id name } } }")["account"]["organizations"]
    for org in orgs:
        canais = _gql('query { channels(input: { organizationId: %s }) { id name service } }'
                      % json.dumps(org["id"]))["channels"]
        for c in canais:
            if c["service"].lower() in ("twitter", "x"):
                return dict(c, org=org["id"])
    raise RuntimeError("Nenhum canal do X conectado no Buffer")


def horarios(qtd, agora=None, dia=None):
    """Horários das 8h às 21h do dia de publicação (dia = 'AAAA-MM-DD'; padrão: hoje).
    Rodada da noite agenda o dia seguinte; rodada tarde comprime o intervalo (mín. 30 min)."""
    agora = agora or datetime.now(BRT)
    base = datetime.strptime(dia, "%Y-%m-%d").replace(tzinfo=BRT) if dia else agora
    inicio = base.replace(hour=INICIO_H, minute=0, second=0, microsecond=0)
    fim = base.replace(hour=FIM_H, minute=0, second=0, microsecond=0)
    t = max(agora + timedelta(minutes=10), inicio)
    intervalo = INTERVALO_MIN
    if qtd and t < fim:
        intervalo = max(30, min(INTERVALO_MIN, int((fim - t).total_seconds() // 60 // qtd)))
    slots = []
    while len(slots) < qtd:
        if t > fim:  # passou das 21h: continua no dia seguinte
            t = (t + timedelta(days=1)).replace(hour=INICIO_H, minute=0)
            fim = fim + timedelta(days=1)
        slots.append(t)
        t += timedelta(minutes=intervalo)
    return slots


REPO_RAW = "https://raw.githubusercontent.com/joaonave/gasto-publico/main/"


def _mutacao(post, canal_id, due, com_imagem=True, com_thread=True):
    partes = [f"text: {json.dumps(post["texto_final"], ensure_ascii=False)}", f"channelId: {json.dumps(canal_id)}",
              "schedulingType: automatic", "mode: customScheduled", f"dueAt: {json.dumps(due)}"]
    img = ("assets: [{ image: { url: %s } }]" % json.dumps(REPO_RAW + post["card"])) if com_imagem and post.get("card") else ""
    if img:
        partes.append(img)
    if com_thread and post.get("resposta"):
        # numa thread o Buffer ignora a imagem do nível de cima: ela vai no 1º item (confirmado: assets [] nos enviados)
        primeiro = "{ text: %s%s }" % (json.dumps(post["texto_final"], ensure_ascii=False), (", " + img) if img else "")
        segundo = "{ text: %s }" % json.dumps(post["resposta"], ensure_ascii=False)
        partes.append("metadata: { twitter: { thread: [%s, %s] } }" % (primeiro, segundo))
    return ("mutation { createPost(input: { %s }) { ... on PostActionSuccess { post { id dueAt } } "
            "... on MutationError { message } } }" % ", ".join(partes))


def _tam_x(texto):
    """Tamanho conservador (X e Buffer): link pelo tamanho real (mín. 23), emoji conta 2."""
    import re
    # o X conta link como 23, mas o Buffer recusa a thread contando o link inteiro: usa o maior
    t = re.sub(r"https?://\S+", lambda m: "x" * max(23, len(m.group(0))), texto)
    return len(t) + sum(1 for c in t if ord(c) > 0xFFFF)  # emoji conta 2


def _caber(dados, sufixo=""):
    """Corta o 1º comentário até caber em 280: população, IDHM, depois o dado menos grave.
    A linha de fonte (IBGE) fica enquanto houver dado de saneamento."""
    linhas = dados.split("\n") if dados else []
    fonte = "(IBGE, Censo 2022)"
    while linhas and _tam_x("\n".join(linhas) + sufixo) > 280:
        tira = next((l for l in reversed(linhas) if l.startswith(("População", "IDHM"))), None)
        if tira is None:
            dados_l = [l for l in linhas[1:] if l != fonte]
            if not dados_l:
                return ""
            tira = dados_l[-1]
        linhas.remove(tira)
        if fonte in linhas and not any(l.startswith(("🚽", "💩", "🚱")) or "Dinamarca" in l or "esgoto na rede" in l
                                       for l in linhas):
            linhas.remove(fonte)
    so_cabecalho = len(linhas) == 1 and linhas[0].startswith("📊")
    return "" if not linhas or so_cabecalho else "\n".join(linhas)


def _sem_colisao(slots, canal, folga_min=40):
    """Não agenda em cima de post que já está na fila (rodada extra do mesmo dia)."""
    try:
        q = ('query { posts(first: 100, input: { organizationId: %s, filter: { channelIds: [%s] } }) '
             '{ edges { node { status dueAt } } } }')
        orgs = org_ids(canal)
        ocupados = []
        for org in orgs:
            for e in _gql(q % (json.dumps(org["id"]), json.dumps(canal["id"])))["posts"]["edges"]:
                n = e["node"]
                if str(n.get("status", "")).lower() in ("scheduled", "queued", "pending") and n.get("dueAt"):
                    ocupados.append(datetime.fromisoformat(n["dueAt"].replace("Z", "+00:00")))
    except Exception as e:  # noqa: BLE001
        print(f"  fila indisponível para checar horários ({str(e)[:80]})")
        return slots
    livres = []
    for t in slots:
        limite = t.replace(hour=FIM_H, minute=0)
        while any(abs((t - o).total_seconds()) < folga_min * 60 for o in ocupados + livres) and t < limite:
            t += timedelta(minutes=15)
        livres.append(t)
    return livres


def agendar(posts, dia=None):
    """posts: lista de dicts com texto, corpo_sem_link, link, variante_link e card (caminho no repositório).
    Tenta com imagem e com link na resposta; se o Buffer recusar, simplifica até publicar."""
    if not os.environ.get("BUFFER_KEY"):
        return [(p["texto"], "sem BUFFER_KEY: não publicado") for p in posts]
    if CONGELADO and not _FORTE["ativo"]:
        return [(p["texto"], "congelado (07/12): não publicado") for p in posts]
    posts = posts[:MAX_POR_DIA]
    ate = bloqueado_ate()
    if ate:  # sem cota: nem tenta (o post volta a concorrer)
        return [(p["texto"], f"erro: cota de 30 dias do Buffer esgotada até {ate.astimezone(BRT):%d/%m %H:%M}")
                for p in posts]
    canal = canal_x()
    print(f"  Buffer: canal {canal['name']} ({canal['service']})")
    saida = []
    for post, quando in zip(posts, _sem_colisao(horarios(len(posts), dia=dia), canal)):
        due = quando.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        tentativas = []
        dados = post.get("dados_municipio") or ""
        if post.get("variante_link") == "resposta":
            fonte = f"Fonte oficial:\n{post['link']}"
            dados_ok = _caber(dados, "\n\n" + fonte)
            resp = (dados_ok + "\n\n" if dados_ok else "") + fonte
            p2 = dict(post, texto_final=post["corpo_sem_link"], resposta=resp)
            tentativas += [(p2, True, True), (p2, False, True)]
        elif _caber(dados):
            p2 = dict(post, texto_final=post["texto"], resposta=_caber(dados))
            tentativas += [(p2, True, True), (p2, False, True)]
        p1 = dict(post, texto_final=post["texto"], resposta=None)
        if _tam_x(post["texto"]) <= 280:  # reserva (link no post) só se couber; senão o Buffer recusa
            tentativas += [(p1, True, False), (p1, False, False)]
        res = "erro"
        for p, img, th in tentativas:
            try:
                r = _gql(_mutacao(p, canal["id"], due, img, th))["createPost"]
            except Exception as e:  # noqa: BLE001
                r = {"message": str(e)[:200]}
            if "post" in r:
                res = (f"agendado {quando:%d/%m %H:%M} | imagem: {'sim' if img and p.get('card') else 'não'}"
                       f" | link: {'resposta' if th and post.get('variante_link') == 'resposta' else 'post'}"
                       f" | 1º comentário: {'sim' if th else 'não'}")
                break
            res = f"erro: {r.get('message')}"
            if "limit" in res.lower():
                break
        print(f"  {res}")
        saida.append((post["texto"], res))
    return saida


def criar_fio(textos, card, due):
    """Fio de até 5 posts no Buffer (imagem só no 1º item: limite do Buffer). Devolve o id do post no Buffer."""
    if CONGELADO and not _FORTE["ativo"]:
        raise Congelado("formatos antigos congelados (07/12): fio não vai ao Buffer")
    if len(textos) > 5:
        raise ValueError("fio com mais de 5 posts")
    for t in textos:
        if _tam_x(t) > 280:
            raise ValueError(f"post do fio com mais de 280: {t[:60]}")
    canal = canal_x()["id"]
    img = ("assets: [{ image: { url: %s } }]" % json.dumps(REPO_RAW + card)) if card else ""
    itens = ["{ text: %s%s }" % (json.dumps(t, ensure_ascii=False), (", " + img) if (img and i == 0) else "")
             for i, t in enumerate(textos)]
    partes = [f"text: {json.dumps(textos[0], ensure_ascii=False)}", f"channelId: {json.dumps(canal)}",
              "schedulingType: automatic", "mode: customScheduled", f"dueAt: {json.dumps(due)}"]
    if img:
        partes.append(img)
    if len(itens) > 1:
        partes.append("metadata: { twitter: { thread: [%s] } }" % ", ".join(itens))
    q = ("mutation { createPost(input: { %s }) { ... on PostActionSuccess { post { id dueAt } } "
         "... on MutationError { message } } }" % ", ".join(partes))
    r = _gql(q)["createPost"]
    if "post" not in r:
        raise RuntimeError(f"Buffer recusou o fio: {r}")
    return r["post"]["id"]

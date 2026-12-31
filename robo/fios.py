"""Fio semanal "procure a sua cidade" (aprovado em 06/12/2026): cidades que vivem de repasse e assinaram show.

Quarta, 19h40. Semana 0: post nacional-âncora (sozinho). Depois, um estado por semana: BA, MA, CE, RN, PE, PA, PB,
MG e um fio final com os demais. Cada fio: no máximo 5 posts —
  1) abertura com o total do estado + tabela (imagem) com TODAS as cidades + #GastoPublico;
  2–4) as 3 cidades mais fortes, cada post sozinho se sustenta ("receita de 2025", "contratos desde junho");
  5) "e mais N cidades na tabela", fontes, "procure a sua" e link do post-âncora.
O Buffer só aceita imagem no 1º item do fio (confirmado nos enviados), por isso a tabela vai na abertura.
Cada post passa pela auditoria independente. Cidade segurada é trocada pela próxima; o fio só não sai se a
abertura for segurada. Show fora do padrão (≥ R$ 2 mi ou > 3x a mediana do artista) nunca entra.
Uso: python -m robo.fios [--publicar] [--simular UF]
"""
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import auditoria, temas
from .shows import valor_manchete

RAIZ = Path(__file__).resolve().parent.parent
ESTADO = RAIZ / "dados" / "fios.json"
ORDEM = ["BA", "MA", "CE", "RN", "PE", "PA", "PB", "MG", "OUTROS"]
NOMES = {"BA": "NA BAHIA", "MA": "NO MARANHÃO", "CE": "NO CEARÁ", "RN": "NO RIO GRANDE DO NORTE", "PE": "EM PERNAMBUCO",
         "PA": "NO PARÁ", "PB": "NA PARAÍBA", "MG": "EM MINAS GERAIS", "OUTROS": "EM OUTROS 8 ESTADOS"}
LINK_PNCP = "https://pncp.gov.br/app/contratos"


def _v(v):
    return temas._v(v)


def cidades(uf):
    """[(cod, municipio, uf, pct_repasse, [shows])] da UF (ou dos estados fora da ORDEM), maior total primeiro."""
    from . import acervo
    ok = temas.shows_validos(list(acervo.carregar()["fatos"].values()))
    base = temas._base_prefeituras(2025)
    por = defaultdict(list)
    for f in ok:
        c = f.get("cod_ibge")
        if c in base and base[c]["repasses"] >= 0.9 * base[c]["total"]:
            if (uf == "OUTROS" and f["uf"] not in ORDEM) or f["uf"] == uf:
                por[c].append(f)
    out = [(c, fs[0]["municipio"], fs[0]["uf"], round(100 * base[c]["repasses"] / base[c]["total"]), fs)
           for c, fs in por.items()]
    return sorted(out, key=lambda x: -sum(f["valor"] for f in x[4]))


_NAO_ARTISTA = __import__("re").compile(
    r"(?i)\b(LTDA|EIRELI|PRODU[CÇ][OÕ]ES|GRAVA[CÇ][OÕ]ES|EDI[CÇ][OÕ]ES|ASSOCIA[CÇ][AÃ]O|COMPANHIA|UNI[AÃ]O RECREATIVA|"
    r"LIDERAD|COMPOSITOR|INSTRUMENTISTA|TURN[ÊE]|FESTIVAL|PROJETO|ORIGINAL MUSIC)\b")


def _artista_ok(f):
    """Nome que pode aparecer no fio: não é empresa, evento ou descrição, nem nome de pessoa tirado do fornecedor
    (nome civil completo de pessoa física não vai para post)."""
    a = f.get("artista") or ""
    if not a or _NAO_ARTISTA.search(a):
        return False
    forn = temas.emendas_portal._n(f.get("fornecedor"))
    if forn and temas.emendas_portal._n(a) == forn and len(a.split()) >= 3:
        return False  # veio do nome do fornecedor (pessoa física)
    return True


def post_cidade(cid):
    c, mun, uf, pct, fs = cid
    tot = sum(f["valor"] for f in fs)
    fs = sorted(fs, key=lambda f: -f["valor"])
    titulo = (f"{mun.upper()} ({uf}): {pct}% DA RECEITA DE 2025 VEIO DE REPASSE. "
              f"{len(fs)} SHOW{'S' if len(fs) > 1 else ''} DESDE JUNHO: {valor_manchete(tot)}")
    nomeados = [f for f in fs if _artista_ok(f)]
    artistas = ", ".join(f"{f['artista']} ({_v(f['valor'])})" for f in nomeados[:3])
    resto = len(fs) - min(3, len(nomeados))
    artistas = (artistas + (f" e mais {resto} show{'s' if resto > 1 else ''}." if resto else ".")) if artistas else \
        f"{len(fs)} contrato{'s' if len(fs) > 1 else ''} de show."
    texto = f"{titulo}\n\n{artistas}\nContratos assinados (PNCP); receita de 2025 (Tesouro)."
    return {"texto": texto, "cod_ibge": c, "links": [f["link"] for f in fs]}


def montar(uf, ancora_url=""):
    cs = cidades(uf)
    if not cs:
        return None
    tot = sum(f["valor"] for x in cs for f in x[4])
    n = sum(len(x[4]) for x in cs)
    abertura = (f"{NOMES[uf]}, {len(cs)} CIDADE{'S' if len(cs) > 1 else ''} QUE VIVE{'M' if len(cs) > 1 else ''} "
                f"DE REPASSE ASSINARA{'M' if len(cs) > 1 else ''} {n} CONTRATOS DE SHOW: {valor_manchete(tot)}\n\n"
                f"Prefeituras com 90% ou mais da receita de 2025 vinda de repasse (Tesouro). Contratos desde junho (PNCP). "
                f"Tabela completa na imagem. 🧵\n\n#GastoPublico")
    res = {"uf": uf, "abertura": abertura, "cidades": [], "segurados": [], "tabela": cs}
    for cid in cs:
        if len(res["cidades"]) == 3:
            break
        p = post_cidade(cid)
        motivos = [m for g, m in conferir_post(p["texto"], uf) if g == "segurar"]
        if motivos or auditoria._tam_ok(p["texto"]) is False:
            res["segurados"].append((cid[1], motivos or ["mais de 280 caracteres"]))
            continue
        res["cidades"].append(p)
    resto = len(cs) - len(res["cidades"])
    fecho = (f"E mais {resto} cidade{'s' if resto != 1 else ''} na tabela do 1º post. " if resto > 0 else "") + \
            "Receita de 2025 (Tesouro/Siconfi); contratos assinados desde junho, não pagamentos (PNCP). Procure a sua."
    if ancora_url:
        fecho += f"\nSérie completa: {ancora_url}"
    res["fecho"] = fecho
    res["abertura_motivos"] = [m for g, m in conferir_post(abertura, uf) if g == "segurar"]
    return res


def conferir_post(texto, uf):
    """Recalculo independente (auditoria.py) do total do estado ou da cidade."""
    return auditoria.conferir_fio(texto, uf)


def tabela_png(res, destino):
    from PIL import Image, ImageDraw
    from .card import AMARELO, BRANCO, VERDE, _fonte
    linhas = res["tabela"]
    alt = 170 + 44 * len(linhas)
    img = Image.new("RGB", (1200, max(675, alt)), VERDE)
    d = ImageDraw.Draw(img)
    d.text((50, 40), f"{NOMES[res['uf']].split(' ', 1)[1]}: cidades que vivem de repasse e assinaram show",
           font=_fonte(36), fill=AMARELO)
    d.text((50, 100), "Cidade                                   repasse 2025     shows     total", font=_fonte(26), fill=AMARELO)
    y = 150
    for c, mun, uf, pct, fs in linhas:
        nome = f"{mun} ({uf})" if res["uf"] == "OUTROS" else mun
        d.text((50, y), nome[:34], font=_fonte(28), fill=BRANCO)
        d.text((640, y), f"{pct}%", font=_fonte(28), fill=BRANCO)
        d.text((830, y), str(len(fs)), font=_fonte(28), fill=BRANCO)
        d.text((960, y), _v(sum(f["valor"] for f in fs)), font=_fonte(28), fill=BRANCO)
        y += 44
    d.text((50, y + 10), "Fontes: Tesouro (Siconfi, receita 2025) e PNCP (contratos desde junho). @ImpostoFoiPra",
           font=_fonte(22), fill=AMARELO)
    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino)
    return destino


def _subir_card(img, espera_seg=120):
    """30/12: o Buffer recusou o fio ("Image could not be read from its URL") porque a tabela era gerada na
    rodada e o link apontava para o main antes do push. No GitHub Actions, sobe a imagem e espera o link responder."""
    import os
    import subprocess
    import time
    import requests
    from . import publicar as pub
    rel = str(img.relative_to(RAIZ))
    if os.environ.get("GITHUB_ACTIONS") == "true":
        git = ["git", "-C", str(RAIZ)]
        subprocess.run(git + ["config", "user.name", "github-actions[bot]"], check=True)
        subprocess.run(git + ["config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], check=True)
        subprocess.run(git + ["add", rel], check=True)
        if subprocess.run(git + ["diff", "--cached", "--quiet"]).returncode:
            subprocess.run(git + ["commit", "-m", "Tabela do fio semanal"], check=True)
        subprocess.run(git + ["pull", "--rebase", "--autostash", "-X", "theirs", "origin", "main"], check=True)
        subprocess.run(git + ["push", "origin", "HEAD:main"], check=True)
    url = pub.REPO_RAW + rel
    fim = time.time() + espera_seg
    while True:
        try:
            if requests.head(url, timeout=15).status_code == 200:
                return rel
        except requests.RequestException:
            pass
        if time.time() > fim:
            raise RuntimeError(f"tabela do fio não ficou acessível em {espera_seg}s: {url}")
        time.sleep(10)


def _estado():
    return json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {"feitos": [], "ancora": None}


def proxima_quarta_1940(agora=None):
    agora = agora or datetime.now(timezone.utc)
    brt = agora - timedelta(hours=3)
    dias = (2 - brt.weekday()) % 7
    alvo = (brt + timedelta(days=dias)).replace(hour=19, minute=40, second=0, microsecond=0)
    if alvo <= brt:
        alvo += timedelta(days=7)
    return (alvo + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:00.000Z")


def rodar(publicar=False, simular=None):
    from . import publicar as pub
    from . import redacao
    if pub.CONGELADO:  # 07/12: formatos antigos congelados; o fio só gera o relatório
        publicar = False
    est = _estado()
    import os
    due = os.environ.get("FIO_DUE") or proxima_quarta_1940()  # FIO_DUE: antecipar (ex.: âncora no domingo)
    quando = datetime.strptime(due[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    if quando <= datetime.now(timezone.utc):
        raise SystemExit(f"FIO_DUE no passado: {due}")
    brt = (quando - timedelta(hours=3)).strftime("%d/%m %H:%M")
    rel = ["# Fio semanal", f"Gerado em {datetime.now():%d/%m/%Y %H:%M} UTC; publicação: {brt} (Brasília)", ""]
    if simular:
        uf = simular
    elif not est.get("ancora"):
        uf = None
    else:
        uf = next((u for u in ORDEM if u not in est["feitos"]), None)
        if uf is None:
            rel.append("Série terminada.")
            (RAIZ / "dados" / "diag" / "fio.md").write_text("\n".join(rel), encoding="utf-8")
            return
    if uf is None:  # semana 0: post-âncora nacional
        from . import acervo
        anc = next((x for x in temas.shows_consolidados(list(acervo.carregar()["fatos"].values()))
                    if x["subtipo"] == "show_repasse"), None)
        post = redacao.montar(dict(anc, comentario_fixo="Um estado por semana, toda quarta. Procure a sua."), True)
        motivos = post["erros"] + [m for g, m in auditoria.conferir(post) if g == "segurar"]
        rel += ["## Âncora nacional", post["corpo_sem_link"], f"motivos: {motivos or 'nenhum'}"]
        if publicar and not motivos:
            post["card"] = None
            r = pub.criar_fio([post["corpo_sem_link"], f"Fontes: Tesouro (Siconfi) e PNCP.\n🔗 {temas.SICONFI_LINK}"], None, due)
            est["ancora"] = {"buffer_id": r, "due": due}
            rel.append(f"Agendado para {due} (Buffer {r})")
    else:
        anc = est.get("ancora") or {}
        if anc and not anc.get("url") and publicar:
            try:  # link do post-âncora já publicado (Buffer devolve o link do X depois de enviado)
                from . import fila
                for x in fila.metricas():
                    if x.get("id") == anc.get("buffer_id") and x.get("externalLink"):
                        anc["url"] = x["externalLink"]
            except Exception as e:  # noqa: BLE001
                rel.append(f"link do âncora indisponível: {e}")
        res = montar(uf, ancora_url=anc.get("url", ""))
        if not res:
            rel.append(f"{uf}: sem cidades")
        else:
            textos = [res["abertura"]] + [c["texto"] for c in res["cidades"]] + [res["fecho"]]
            rel += [f"## Fio {uf}", *[f"---\n{t}" for t in textos], "", f"Segurados (trocados): {res['segurados']}",
                    f"Abertura: {res['abertura_motivos'] or 'ok'}"]
            if publicar and not res["abertura_motivos"]:
                img = tabela_png(res, RAIZ / "cards" / f"fio-{uf}-{date.today().isoformat()}.png")
                r = pub.criar_fio(textos, _subir_card(img), due)
                est["feitos"].append(uf)
                est.setdefault("agendados", []).append({"uf": uf, "buffer_id": r, "due": due})
                rel.append(f"Agendado para {due} (Buffer {r})")
    if publicar and not simular:
        ESTADO.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
    (RAIZ / "dados" / "diag").mkdir(parents=True, exist_ok=True)
    (RAIZ / "dados" / "diag" / "fio.md").write_text("\n".join(rel) + "\n", encoding="utf-8")
    print("\n".join(rel))


if __name__ == "__main__":
    s = sys.argv.index("--simular") if "--simular" in sys.argv else -1
    rodar(publicar="--publicar" in sys.argv, simular=sys.argv[s + 1] if s >= 0 else None)

"""Bases seguintes (aprovadas em 06/12/2026): despesa das prefeituras, empresas punidas e aditivos.
Só coleta e cruza; NADA vira post sem formato aprovado. Cada parte grava o próprio arquivo e um relatório de QA.

1) Despesa (Siconfi DCA): I-E por função (coluna "Despesas Liquidadas", só nível de função "NN - Nome", sem
   intraorçamentária) e I-D "Pessoal e Encargos Sociais". Pessoal aqui é o da DCA, NÃO o limite da LRF (que tem
   regras próprias): o post nunca diz "estourou a LRF".
2) CEIS/CNEP (CGU): só pessoa jurídica (CPF fica fora: dado pessoal). Cruzamento por CNPJ com fornecedores dos
   contratos do acervo e com favorecidos de emenda. Só conta sanção VIGENTE NA DATA do contrato/pagamento, e o
   relatório traz categoria, abrangência e órgão sancionador (sanção de um município pode não valer em outro).
3) Aditivos (PNCP): termos de cada contrato do acervo; separa acréscimo de valor de prazo/reajuste.
Uso: python -m robo.bases2 despesa|sancoes|aditivos
"""
import csv
import io
import json
import re
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
DIAG = RAIZ / "dados" / "diag"
SICONFI = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/"
LIQ = "Despesas Liquidadas"


def _commit(msg):
    if "--commit" in sys.argv:
        import subprocess
        subprocess.run(f"git add dados && git commit -qm '{msg}' && git pull -q --rebase --autostash -X theirs origin main "
                       f"&& git push -q", shell=True)


# ---------- 1) despesa ----------

def _dca(ano, anexo, cod):
    for t in range(6):
        try:
            r = requests.get(SICONFI + "dca", params={"an_exercicio": ano, "no_anexo": anexo, "id_ente": cod}, timeout=60)
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(str(r.status_code))
            r.raise_for_status()
            return r.json().get("items", [])
        except (requests.RequestException, ValueError):
            time.sleep(3 * (t + 1))
    raise RuntimeError("Siconfi indisponível")


def despesa_resumo(ie, idd):
    if not ie:
        return None
    # subfunção também: publicidade é a 04.131 "Comunicação Social" (dentro de Administração); a função 24
    # "Comunicações" é telecom/correio. Nunca chamar a função 24 de publicidade.
    out = {"funcoes": {}, "subfuncoes": {}, "total": None, "pessoal": None}
    for i in ie:
        if i.get("coluna") != LIQ:
            continue
        # cod_conta é "TotalDespesas" em TODAS as linhas; o total é a linha "Despesas Exceto Intraorçamentárias"
        if (i.get("conta") or "").startswith("Despesas Exceto Intra"):
            out["total"] = float(i["valor"])
        sm = re.match(r"^(\d{2}\.\d{3}) - (.+)$", (i.get("conta") or "").strip())
        if sm and not (i.get("cod_conta") or "").startswith(("FI", "FT")):
            k = f"{sm.group(1)} {sm.group(2).strip()}"
            out["subfuncoes"][k] = out["subfuncoes"].get(k, 0) + float(i["valor"])
        m = re.match(r"^(\d{2}) - (.+)$", (i.get("conta") or "").strip())
        if m and not (i.get("cod_conta") or "").startswith(("FI", "FT")):  # só função, sem intra
            out["funcoes"][m.group(2).strip()] = out["funcoes"].get(m.group(2).strip(), 0) + float(i["valor"])
    cand = [(len(i.get("cod_conta") or ""), float(i["valor"])) for i in idd or []
            if i.get("coluna") == LIQ and re.search(r"Pessoal e Encargos Sociais\s*$", i.get("conta") or "")
            and not re.search(r"intra", i.get("conta") or "", re.I)]
    if cand:
        out["pessoal"] = min(cand)[1]  # conta mais agregada
    if out["funcoes"] and (not out["total"] or sum(out["funcoes"].values()) > out["total"] * 1.02):
        out["total_origem"] = "soma das funções"
        out["total"] = sum(out["funcoes"].values())
    alertas = []
    if out["total"] and sum(out["funcoes"].values()) > out["total"] * 1.02:
        alertas.append("soma das funções maior que o total")
    if out["total"] and out["pessoal"] and out["pessoal"] > out["total"]:
        alertas.append("pessoal maior que o total")
    out["alertas"] = alertas
    return out


def despesa(anos):
    entes = [e for e in requests.get(SICONFI + "entes", timeout=120).json()["items"] if e.get("esfera") == "M"]
    pasta = RAIZ / "dados" / "siconfi_despesa"
    pasta.mkdir(parents=True, exist_ok=True)
    for ano in anos:
        def um(e):
            c = e["cod_ibge"]
            try:
                return str(c), despesa_resumo(_dca(ano, "DCA-Anexo I-E", c), _dca(ano, "DCA-Anexo I-D", c))
            except Exception as ex:  # noqa: BLE001
                return str(c), {"erro": str(ex)[:60]}
        t = time.time()
        with ThreadPoolExecutor(10) as ex:
            d = dict(ex.map(um, entes))
        ok = [v for v in d.values() if v and "erro" not in v]
        (pasta / f"{ano}.json").write_text(json.dumps({"ano": ano, "dados": d}), encoding="utf-8")
        exemplo = d.get("3106200")
        print(f"Despesa {ano}: {len(ok)} com dado, {sum(1 for v in d.values() if v is None)} sem DCA, "
              f"{sum(1 for v in d.values() if v and 'erro' in v)} erro, {sum(1 for v in ok if v['alertas'])} alerta "
              f"({time.time() - t:.0f}s) | BH: {json.dumps(exemplo, ensure_ascii=False)[:500]}", flush=True)
        _commit(f"Despesa das prefeituras {ano}")


def despesa_erros(ano, rodadas=3):
    """Refaz só as cidades que deram erro (limite da API), com menos paralelismo, e junta no arquivo."""
    arq = RAIZ / "dados" / "siconfi_despesa" / f"{ano}.json"
    d = json.loads(arq.read_text(encoding="utf-8"))
    for r in range(rodadas):
        faltam = [c for c, v in d["dados"].items() if v and "erro" in v]
        if not faltam:
            break

        def um(c):
            try:
                return c, despesa_resumo(_dca(ano, "DCA-Anexo I-E", c), _dca(ano, "DCA-Anexo I-D", c))
            except Exception as ex:  # noqa: BLE001
                return c, {"erro": str(ex)[:60]}
        with ThreadPoolExecutor(3) as ex:
            d["dados"].update(dict(ex.map(um, faltam)))
        print(f"Despesa {ano}, rodada {r + 1}: {len(faltam)} refeitas; restam "
              f"{sum(1 for v in d['dados'].values() if v and 'erro' in v)} com erro", flush=True)
        arq.write_text(json.dumps(d), encoding="utf-8")
    _commit(f"Despesa {ano}: refeitas as cidades com erro")


# ---------- 2) sanções ----------

def _data(t):
    try:
        return datetime.strptime(t.strip(), "%d/%m/%Y").date()
    except (ValueError, AttributeError):
        return None


_IMPEDE = ("impedimento", "suspens", "inidoneidade", "proibi")


def _sem_acento(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", (t or "").upper()) if unicodedata.category(c) != "Mn")


def alcanca(s, contratante):
    """A sanção proíbe ESTE contratante de contratar a empresa? Multa não proíbe nada; sanção de
    um município não vale em outro (abrangência). Na dúvida (sem informação, só o órgão), fica fora."""
    cat = (s.get("categoria") or "").lower()
    if not any(k in cat for k in _IMPEDE):
        return False
    if "inidoneidade" in cat:
        return True  # declaração de inidoneidade alcança toda a administração pública
    ab = s.get("abrangencia") or ""
    if ab.startswith("Todas as Esferas"):
        return True
    if not (ab.startswith("Em todos os Poderes da Esfera") or ab.startswith("Na Esfera e no Poder")):
        return False
    esf = (s.get("esfera") or "").upper()
    if esf != contratante.get("esfera"):
        return False
    if esf == "FEDERAL":
        return True
    if (s.get("uf_orgao") or "") != (contratante.get("uf") or ""):
        return False
    if esf == "ESTADUAL":
        return True
    cid = _sem_acento(contratante.get("cidade"))
    return bool(cid) and re.search(rf"\b{re.escape(cid)}\b", _sem_acento(s.get("orgao"))) is not None


def _campo(ln, *trechos):
    """Coluna do CSV do CEIS/CNEP pelo nome (o Portal muda acento/ordem entre versões)."""
    for t in trechos:
        k = next((k for k in ln if k and t.upper() in k.upper()), None)
        if k:
            return (ln.get(k) or "").strip()
    return ""


def _fim_do_mes(d):
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def vigente(s, ini_periodo, fim_periodo=None):
    """Sanção vale no período inteiro: começou até o 1º dia e termina no último dia ou depois.
    'Com prazo' e data de fim vazia = dado incompleto → fora. 'Sem prazo' e fim vazio = vale."""
    fim_periodo = fim_periodo or ini_periodo
    i, f = _data(s["inicio"]), _data(s["fim"])
    if not ini_periodo or not i or i > ini_periodo:
        return False
    if f is None:
        return "sem prazo" in (s.get("categoria") or "").lower() or "com prazo" not in (s.get("categoria") or "").lower()
    return f >= fim_periodo


def convenios_por_emenda():
    """{código da emenda: [datas de publicação dos convênios]} (EmendasParlamentares_Convenios.csv)."""
    from . import emendas_portal
    z = emendas_portal._zip()
    nome = next((n for n in z.namelist() if "Convenio" in n and n.lower().endswith(".csv")), None)
    out = {}
    if not nome:
        return out
    leitor = csv.DictReader(io.StringIO(emendas_portal._texto(z, nome)), delimiter=";")
    cab = leitor.fieldnames or []
    c_cod = next((k for k in cab if "Código da Emenda" in k or "CODIGO DA EMENDA" in k.upper()), None)
    c_dt = next((k for k in cab if "Data Publica" in k or "DATA PUBLICA" in k.upper()), None)
    c_conv = next((k for k in cab if "convenente" in k.lower() and "código" not in k.lower() and "codigo" not in k.lower()), None)
    print(f"  convênios: {nome} cód={c_cod} data={c_dt} convenente={c_conv}; colunas={cab}", flush=True)
    for ln in leitor:
        d = _data((ln.get(c_dt) or "").strip()) if c_dt else None
        if c_cod and d:
            out.setdefault((ln.get(c_cod) or "").strip(), []).append(
                {"convenente": (ln.get(c_conv) or "").strip() if c_conv else "", "publicado": d.isoformat()})
    return out


def sancoes():
    regs = []
    for base in ("ceis", "cnep"):
        for k in range(0, 10):
            dia = (date.today() - timedelta(days=k)).strftime("%Y%m%d")
            r = requests.get(f"https://portaldatransparencia.gov.br/download-de-dados/{base}/{dia}", timeout=300)
            if r.status_code == 200 and r.content[:2] == b"PK":
                z = zipfile.ZipFile(io.BytesIO(r.content))
                for ln in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="latin-1"), delimiter=";"):
                    if ln.get("TIPO DE PESSOA") != "J":
                        continue  # pessoa física: dado pessoal, fora
                    regs.append({"base": base.upper(), "cnpj": re.sub(r"\D", "", ln["CPF OU CNPJ DO SANCIONADO"]),
                                 "nome": ln.get("RAZÃO SOCIAL - CADASTRO RECEITA") or ln.get("NOME DO SANCIONADO"),
                                 "categoria": ln.get("CATEGORIA DA SANÇÃO"), "inicio": ln.get("DATA INÍCIO SANÇÃO"),
                                 "fim": ln.get("DATA FINAL SANÇÃO"), "abrangencia": ln.get("ABRAGÊNCIA DA SANÇÃO"),
                                 "orgao": ln.get("ÓRGÃO SANCIONADOR"), "esfera": ln.get("ESFERA ÓRGÃO SANCIONADOR"),
                                 "uf_orgao": ln.get("UF ÓRGÃO SANCIONADOR"), "processo": ln.get("NÚMERO DO PROCESSO"),
                                 "fundamento": _campo(ln, "FUNDAMENTA"), "observacoes": _campo(ln, "OBSERVA"),
                                 "codigo_sancao": _campo(ln, "CÓDIGO DA SANÇÃO", "CODIGO DA SANCAO", "CADASTRO"),
                                 "data_origem": _campo(ln, "ORIGEM"), "data_publicacao": _campo(ln, "PUBLICAÇÃO", "PUBLICACAO"),
                                 "data_base": dia})
                print(f"{base.upper()} {dia}: carregado", flush=True)
                break
    pasta = RAIZ / "dados" / "sancoes"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "ceis_cnep_pj.json").write_text(json.dumps(regs, ensure_ascii=False), encoding="utf-8")
    por_cnpj = {}
    for s in regs:
        por_cnpj.setdefault(s["cnpj"][:8], []).append(s)  # sanção vale para a pessoa jurídica (raiz do CNPJ)

    # cruzamento 1: fornecedores dos contratos do acervo (CNPJ do contrato no PNCP)
    from . import acervo, auditoria
    linhas, achados = ["# Cruzamento: empresas punidas (CEIS/CNEP) × contratos e emendas", "",
                       f"Sanções de pessoa jurídica carregadas: {len(regs)} ({len(por_cnpj)} CNPJs)", ""], 0
    for f in acervo.carregar()["fatos"].values():
        c = auditoria.contrato(f.get("link"))
        if not c:
            continue
        cnpj = re.sub(r"\D", "", c.get("niFornecedor") or "")
        try:
            quando = date.fromisoformat((c.get("dataAssinatura") or "")[:10])
        except ValueError:
            quando = None
        uo = c.get("unidadeOrgao") or {}
        contratante = {"esfera": {"M": "MUNICIPAL", "E": "ESTADUAL", "F": "FEDERAL"}.get(
                           (c.get("orgaoEntidade") or {}).get("esferaId"), ""),
                       "uf": uo.get("ufSigla"), "cidade": uo.get("municipioNome")}
        for s in por_cnpj.get(cnpj[:8], []):
            if vigente(s, quando) and alcanca(s, contratante):
                achados += 1
                linhas.append(f"- CONTRATO {f.get('orgao')} ({f.get('uf')}) {f.get('valor_manchete')} assinado {quando} | "
                              f"{s['nome']} {cnpj} | {s['base']}: {s['categoria']} de {s['inicio']} a {s['fim'] or 'sem fim'} | "
                              f"abrangência: {s['abrangencia']} | órgão: {s['orgao']} ({s['esfera']}-{s['uf_orgao']}) | {f.get('link')}")
    # cruzamento 2: favorecidos de emenda (pagamentos do ano)
    from . import emendas_portal
    estrut = {}
    convs = convenios_por_emenda()
    for r in emendas_portal.baixar():
        cnpj = re.sub(r"\D", "", r.get("cod_favorecido") or "")
        if len(cnpj) != 14 or cnpj[:8] not in por_cnpj or not r.get("pago"):
            continue
        am = re.sub(r"\D", "", r.get("ano_mes") or "")[:6]
        quando = date(int(am[:4]), int(am[4:6]), 1) if len(am) == 6 else None
        for s in por_cnpj[cnpj[:8]]:
            # registro do cruzamento; quem pode publicar é decidido em sancoes_posts (regras jurídicas)
            if quando and vigente(s, quando, _fim_do_mes(quando)) and alcanca(s, {"esfera": "FEDERAL", "uf": None, "cidade": None}):
                achados += 1
                k = (cnpj, r.get("autor"), am, s["cnpj"], s["categoria"], s["inicio"], s["orgao"])
                cod = (r.get("codigo") or "").strip()
                e = estrut.setdefault(k + (cod,), {"cnpj": cnpj, "favorecido": r.get("favorecido"), "autor": r.get("autor"),
                                                   "ano_mes": am, "pago": 0.0, "sancao": s, "codigo_emenda": cod,
                                                   "ano_emenda": cod[:4] if cod[:4].isdigit() else "",
                                                   "natureza": r.get("natureza"), "convenios": convs.get(cod, [])})
                e["pago"] += r["pago"]
                linhas.append(f"- EMENDA {r.get('autor')} → {r.get('favorecido')} {cnpj} R$ {r['pago']:,.2f} em {am} | "
                              f"{s['base']}: {s['categoria']} de {s['inicio']} a {s['fim'] or 'sem fim'} | "
                              f"abrangência: {s['abrangencia']} | órgão: {s['orgao']} ({s['esfera']}-{s['uf_orgao']})")
    (pasta / "achados_emendas.json").write_text(json.dumps(list(estrut.values()), ensure_ascii=False, indent=1),
                                                encoding="utf-8")
    linhas.insert(4, f"Achados (sanção vigente na data e que alcança quem contratou/pagou): {achados}")
    (DIAG / "sancoes_cruzamento.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(f"Sanções: {len(regs)} registros PJ; achados vigentes na data: {achados}", flush=True)
    _commit("Empresas punidas: base e cruzamento")


# ---------- 3) aditivos ----------

def acrescimo_real(t, valor_original):
    """Valor que o termo realmente somou ao contrato. valorAcrescido no PNCP vem sujo: rescisão com o
    valor do contrato inteiro, mudança de data repetindo o valor original. Só conta termo aditivo
    marcado como acréscimo e com valor menor que o original."""
    v = float(t.get("valorAcrescido") or 0)
    if (t.get("tipoTermoContratoNome") or "") != "Termo Aditivo" or v <= 0:
        return 0.0
    if valor_original and v >= valor_original * 0.999:
        return 0.0
    texto = f"{t.get('objetoTermoContrato') or ''} {t.get('informativoObservacao') or ''}".upper()
    if not (t.get("qualificacaoAcrescimoSupressao") or "ACRÉSCIMO" in texto or "ACRESCIMO" in texto):
        return 0.0
    return v


def aditivos():
    from . import acervo
    termos_url = "https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/contratos/{ano}/{seq}/termos"
    out, linhas = {}, ["# Aditivos dos contratos do acervo (PNCP)", ""]
    fatos = list(acervo.carregar()["fatos"].values())
    for f in fatos:
        m = re.search(r"contratos/(\d{14})/(\d{4})/(\d+)", f.get("link") or "")
        if not m:
            continue
        for t in range(3):
            try:
                r = requests.get(termos_url.format(cnpj=m.group(1), ano=m.group(2), seq=m.group(3)), timeout=40)
                break
            except requests.RequestException:
                time.sleep(5)
        else:
            continue
        if r.status_code == 204 or not r.content:
            continue
        try:
            termos = r.json()
        except ValueError:
            continue
        if not termos:
            continue
        out[f["id"]] = termos
        acresc = sum(acrescimo_real(x, f.get("valor")) for x in termos)
        tipos = sorted({x.get("tipoTermoContratoNome") or "?" for x in termos})
        for x in termos:
            a = acrescimo_real(x, f.get("valor"))
            if a:
                orig = (f.get("valor") or 0) - a if (f.get("valor") or 0) > a else f.get("valor")
                linhas.append(f"  - ACRÉSCIMO REAL termo nº {x.get('numeroTermoContrato')}: R$ {a:,.2f} sobre R$ {orig:,.2f} "
                              f"(+{100 * a / orig:.1f}%); justificativa literal: \"{(x.get('objetoTermoContrato') or '').strip()}\"")
        linhas.append(f"- {f.get('orgao')} ({f.get('uf')}) {f.get('valor_manchete')}: {len(termos)} termo(s) {tipos}; acréscimo real "
                      f"R$ {acresc:,.2f}; objetos: {[str(x.get('objetoTermoContrato') or '')[:80] for x in termos][:3]} | {f.get('link')}")
    (RAIZ / "dados" / "aditivos.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    linhas.insert(2, f"Contratos com termo aditivo: {len(out)} de {len(fatos)}")
    linhas.insert(3, f"Campos de um termo: {list(next(iter(out.values()))[0].keys()) if out else '-'}")
    (DIAG / "aditivos.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(f"Aditivos: {len(out)} contratos com termo", flush=True)
    _commit("Aditivos dos contratos")


if __name__ == "__main__":
    DIAG.mkdir(parents=True, exist_ok=True)
    if "sancoes" in sys.argv:
        sancoes()
    if "aditivos" in sys.argv:
        aditivos()
    if "formato2" in sys.argv:
        from . import formato2
        formato2.rodar()
        _commit("Formato 2: candidatos")
    if "sancoes_posts" in sys.argv:
        from . import sancoes_posts
        sancoes_posts.rodar(auditar=True)
        _commit("Sanções: simulação de posts")
    if "despesa_posts" in sys.argv:
        from . import despesa_posts
        despesa_posts.rodar(auditar=True)
        _commit("Despesa: simulação de posts")
    if "despesa_erros" in sys.argv:
        despesa_erros(2025)
    if "despesa2025" in sys.argv:
        despesa([2025])  # só o ano dos posts; o histórico roda no cron
    elif "despesa" in sys.argv:
        despesa(range(2025, 2020, -1))

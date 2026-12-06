"""Ideb 2025 (anos iniciais, rede municipal) e Indicador Criança Alfabetizada por município (INEP).
Passo 1 (descobrir): acha os links oficiais e mostra cabeçalhos. Passo 2 (coletar): grava dados/indicadores/educacao.json.
QA: casar por código IBGE de 7 dígitos; cidade sem resultado fica fora (nunca zero); só rede municipal (Ideb)."""
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
DIAG = RAIZ / "dados" / "diag"
PAGINAS = ["https://www.gov.br/inep/pt-br/areas-de-atuacao/pesquisas-estatisticas-e-indicadores/ideb/resultados",
           "https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/indicador-crianca-alfabetizada",
           "https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/indicador-crianca-alfabetizada/resultados",
           "https://www.gov.br/mec/pt-br/crianca-alfabetizada/monitoramento-e-avaliacao"]
IDEB_ZIP = "https://download.inep.gov.br/ideb/resultados/divulgacao_anos_iniciais_municipios_2025.zip"
H = {"User-Agent": "Mozilla/5.0 (gasto-publico; dados abertos)"}


def descobrir():
    out = ["# Educação: descoberta de fontes", ""]
    for p in PAGINAS:
        try:
            r = requests.get(p, headers=H, timeout=60)
            links = sorted(set(re.findall(r'href="([^"]+\.(?:xlsx|xls|zip|csv|ods))"', r.text, re.I)))
            out.append(f"## {p} (HTTP {r.status_code})")
            out += [f"- {l}" for l in links if re.search(r"munic|ica|alfabet|ideb", l, re.I)][:40] or ["- (sem planilha)"]
        except Exception as e:  # noqa: BLE001
            out.append(f"## {p}: erro {e}")
    try:
        r = requests.get(IDEB_ZIP, headers=H, timeout=300)
        out.append(f"\n## {IDEB_ZIP}: HTTP {r.status_code}, {len(r.content)} bytes")
        if r.ok and r.content[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(r.content))
            out.append(f"- arquivos: {z.namelist()}")
    except Exception as e:  # noqa: BLE001
        out.append(f"## Ideb zip: erro {e}")
    (DIAG / "educacao_fontes.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


def coletar_ideb():
    """Planilha do INEP: cabeçalho em várias linhas; acha a linha com 'CO_MUNICIPIO' e as colunas do Ideb 2025."""
    import openpyxl
    r = requests.get(IDEB_ZIP, headers=H, timeout=300)
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    nome = next(n for n in z.namelist() if n.lower().endswith((".xlsx", ".xls")))
    wb = openpyxl.load_workbook(io.BytesIO(z.read(nome)), read_only=True, data_only=True)
    ws = wb.worksheets[0]
    linhas = ws.iter_rows(values_only=True)
    cab = None
    for ln in linhas:
        if ln and any(str(c or "").strip().upper() == "CO_MUNICIPIO" for c in ln):
            cab = [str(c or "").strip().upper() for c in ln]
            break
    if not cab:
        raise RuntimeError("cabeçalho CO_MUNICIPIO não encontrado")
    i_cod, i_rede = cab.index("CO_MUNICIPIO"), cab.index("REDE")
    col = next(i for i, c in enumerate(cab) if c in ("VL_OBSERVADO_2025", "IDEB_2025"))
    col23 = next((i for i, c in enumerate(cab) if c in ("VL_OBSERVADO_2023", "IDEB_2023")), None)
    out = {}
    for ln in linhas:
        if not ln or str(ln[i_rede] or "").strip().lower() != "municipal":
            continue
        cod = str(ln[i_cod] or "").strip()
        v = ln[col]
        try:
            v = float(str(v).replace(",", "."))
        except (TypeError, ValueError):
            continue  # "-" / "ND": sem resultado (amostra insuficiente) → fica fora
        if re.fullmatch(r"\d{7}", cod):
            out[cod] = {"ideb_2025": v}
            if col23 is not None:
                try:
                    out[cod]["ideb_2023"] = float(str(ln[col23]).replace(",", "."))
                except (TypeError, ValueError):
                    pass
    return {"fonte": f"INEP, Ideb 2025, anos iniciais, rede municipal ({nome})", "cabecalho": cab, "dados": out}


if __name__ == "__main__":
    DIAG.mkdir(parents=True, exist_ok=True)
    if "descobrir" in sys.argv:
        descobrir()
    if "ideb" in sys.argv:
        d = coletar_ideb()
        v = [x["ideb_2025"] for x in d["dados"].values()]
        abaixo = sum(1 for x in v if x < 5.0)
        d["qa"] = {"municipios": len(v), "abaixo_de_5": abaixo, "min": min(v), "max": max(v)}
        (RAIZ / "dados" / "indicadores" / "educacao.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        print(f"Ideb: {d['qa']}")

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
_BUNDLE = None


def _bundle(host="download.inep.gov.br"):
    """O servidor do INEP não manda o certificado intermediário. Em vez de desligar a verificação, busca o
    intermediário no endereço indicado pelo próprio certificado (AIA) e verifica contra as raízes do certifi."""
    global _BUNDLE
    if _BUNDLE:
        return _BUNDLE
    import ssl
    import certifi
    from cryptography import x509
    from cryptography.hazmat.primitives.serialization import Encoding
    from cryptography.x509.oid import AuthorityInformationAccessOID, ExtensionOID
    pem = ssl.get_server_certificate((host, 443))
    cert = x509.load_pem_x509_certificate(pem.encode())
    extra = []
    for _ in range(3):  # sobe a cadeia até 3 níveis
        try:
            aia = cert.extensions.get_extension_for_oid(ExtensionOID.AUTHORITY_INFORMATION_ACCESS).value
        except x509.ExtensionNotFound:
            break
        url = next((d.access_location.value for d in aia if d.access_method == AuthorityInformationAccessOID.CA_ISSUERS), None)
        if not url:
            break
        raw = requests.get(url, timeout=60).content
        try:
            cert = x509.load_der_x509_certificate(raw)
        except ValueError:
            cert = x509.load_pem_x509_certificate(raw)
        extra.append(cert.public_bytes(Encoding.PEM).decode())
        if cert.issuer == cert.subject:
            break
    arq = RAIZ / "dados" / "diag" / "inep_bundle.pem"
    arq.write_text(open(certifi.where()).read() + "\n" + "\n".join(extra), encoding="utf-8")
    _BUNDLE = str(arq)
    return _BUNDLE


def _baixar(url, tentativas=5):
    import time
    for i in range(tentativas):
        try:
            r = requests.get(url, headers=H, timeout=600, verify=_bundle())
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            print(f"  {url}: tentativa {i + 1} falhou ({str(e)[:120]})", flush=True)
            time.sleep(15 * (i + 1))
    raise RuntimeError(f"não baixou {url}")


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
    r = _baixar(IDEB_ZIP)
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


def olhar(url="https://www.gov.br/mec/pt-br/crianca-alfabetizada/monitoramento-e-avaliacao/arquivos/docauxiliares.xlsx"):
    import openpyxl
    r = requests.get(url, headers=H, timeout=120)
    wb = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True, data_only=True)
    out = [f"# {url} (HTTP {r.status_code}, {len(r.content)} bytes)"]
    for ws in wb.worksheets:
        out.append(f"## aba {ws.title}")
        for k, ln in enumerate(ws.iter_rows(values_only=True)):
            out.append("- " + " | ".join(str(c)[:30] for c in ln if c is not None))
            if k > 6:
                break
    (DIAG / "educacao_olhar.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    if "olhar" in sys.argv:
        olhar()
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

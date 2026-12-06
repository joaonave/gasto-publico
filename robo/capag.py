"""CAPAG dos municípios (Tesouro Transparente, CKAN). Grava dados/indicadores/capag.json.
QA: código IBGE 7 dígitos; nota só A/B/C/D (n.d. e afins ficam fora); guarda o ano-base."""
import io
import json
import re
import sys
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
CKAN = "https://www.tesourotransparente.gov.br/ckan/api/3/action/package_show?id=capag-municipios"


def rodar():
    import openpyxl
    pkg = requests.get(CKAN, timeout=60).json()["result"]
    def edicao(r):  # data da edição está no nome ("... - 01/09/2026"); last_modified engana (republicações)
        m = re.search(r"(\d{2})/(\d{2})/(\d{4})", r.get("name") or "")
        return f"{m.group(3)}{m.group(2)}{m.group(1)}" if m else "0"
    recs = sorted(pkg["resources"], key=edicao, reverse=True)
    print("recursos:", [(r["name"], r.get("format"), r.get("last_modified") or r.get("created")) for r in recs][:10])
    r = next(x for x in recs if (x.get("format") or "").lower() in ("xlsx", "xls", "csv"))
    raw = requests.get(r["url"], timeout=300).content
    out, cab_txt = {}, None
    if (r.get("format") or "").lower() == "csv":
        import csv
        txt = raw.decode("utf-8", errors="replace") if raw[:3] == b"\xef\xbb\xbf" else raw.decode("latin-1")
        linhas = list(csv.reader(io.StringIO(txt), delimiter=";"))
    else:
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        linhas = [list(l) for l in wb.worksheets[0].iter_rows(values_only=True)]
    print("primeiras linhas:")
    for ln in linhas[:8]:
        print("  ", [str(c)[:25] for c in ln])
    for k, ln in enumerate(linhas):
        import unicodedata
        cab = [unicodedata.normalize("NFKD", str(c or "")).encode("ascii", "ignore").decode().strip().upper() for c in ln]
        if any(re.fullmatch(r"\d{7}", c) for c in cab):
            break  # chegou nos dados sem achar cabeçalho
        if any("IBGE" in c or c.startswith("COD") for c in cab) and any("CAPAG" in c for c in cab):
            cab_txt, ini = cab, k + 1
            break
    if not cab_txt:
        raise RuntimeError(f"cabeçalho não achado; primeiras linhas: {linhas[:3]}")
    i_cod = next(i for i, c in enumerate(cab_txt) if "IBGE" in c or c.startswith("COD"))
    i_nota = cab_txt.index("CAPAG")
    i_orig = next((i for i, c in enumerate(cab_txt) if c.startswith("ORIGEM DA NOTA")), None)
    for ln in linhas[ini:]:
        cod = re.sub(r"\D", "", str(ln[i_cod] or ""))[:7]
        nota = str(ln[i_nota] or "").strip().upper()
        if len(cod) == 7 and re.fullmatch(r"[ABCD][+]?", nota):
            out[cod] = {"nota": nota, "origem": str(ln[i_orig] or "").strip() if i_orig is not None else ""}
    d = {"fonte": f"Tesouro Nacional, CAPAG municípios — {r['name']}", "atualizado": r.get("last_modified") or r.get("created"),
         "cabecalho": cab_txt, "dados": out,
         "qa": {"municipios": len(out),
                "por_nota": {n: sum(1 for v in out.values() if v["nota"] == n) for n in sorted({v["nota"] for v in out.values()})},
                "por_origem": {o: sum(1 for v in out.values() if v["origem"] == o) for o in sorted({v["origem"] for v in out.values()})}}}
    (RAIZ / "dados" / "indicadores" / "capag.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    print("CAPAG:", d["qa"], "| cabeçalho:", cab_txt)


if __name__ == "__main__":
    rodar()

"""Pacote de números por cidade, só com dado que já passou pelo QA, para resposta manual no X
("faz a minha cidade" e kit de resposta). Cada número vem com fonte e ano. Nada aqui é publicado sozinho.

Uso: python -m robo.pacote 1503200 "Porto Velho/RO"  → dados/pacotes/<cod>.md
     python -m robo.pacote --todos                    → dados/pacotes.json (todas as cidades)
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
D = RAIZ / "dados"
POP_MIN_TAXA = 20000  # taxa por 100 mil em cidade pequena oscila demais


def _j(p):
    return json.loads((D / p).read_text(encoding="utf-8"))


def _n(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[-']", " ", t.upper()).split())


def _mi(v):
    if v >= 1e9:
        return f"R$ {v / 1e9:,.2f} bi".replace(",", "X").replace(".", ",").replace("X", ".")
    if v >= 1e6:
        return f"R$ {v / 1e6:,.1f} mi".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {v / 1e3:,.0f} mil".replace(",", ".")


def _pct(v):
    return f"{v:.1f}%".replace(".", ",")


class Base:
    def __init__(self):
        self.pop = _j("populacao.json")
        self.sic = _j("siconfi/2025.json")["dados"]
        self.ruins = {c for c, a, _ in _j("siconfi/implausiveis.json") if a == "2025"}
        self.bf = _j("indicadores/bolsa_familia.json")
        self.san = _j("municipios.json")
        self.hom = _j("indicadores/homicidios_serie.json")
        self.fora = _j("formato2_fora.json")
        self.capag = _j("indicadores/capag.json") if (D / "indicadores" / "capag.json").exists() else {"dados": {}}
        from . import acervo, temas
        self.shows = temas.shows_validos(list(acervo.carregar()["fatos"].values()))

    def cod(self, entrada):
        e = str(entrada).strip()
        if re.fullmatch(r"\d{7}", e):
            return e
        m = re.match(r"(.+?)\s*[/-]\s*([A-Za-z]{2})$", e)
        if m:
            return self.pop["por_nome"].get(f"{_n(m.group(1))}|{m.group(2).upper()}")
        return None

    def pacote(self, cod):
        p = {"cod": cod, "pop": self.pop["por_cod"].get(cod), "itens": []}
        add = lambda chave, texto, fonte: p["itens"].append({"chave": chave, "texto": texto, "fonte": fonte})  # noqa: E731
        s = self.sic.get(cod)
        if s and "erro" not in s and cod not in self.ruins and s.get("total"):
            pct = 100 * s["repasses"] / s["total"]
            add("repasse", f"{round(pct)}% da receita da prefeitura em 2025 veio de repasse; "
                f"tributo próprio: {_mi(s['trib'])}", "Tesouro (Siconfi, DCA 2025)")
            if p["pop"]:
                add("tributo_hab", f"Tributo próprio por morador em 2025: R$ {s['trib'] / p['pop']:,.0f}".replace(",", "."),
                    "Tesouro (Siconfi, DCA 2025) e IBGE")
        cg = self.capag["dados"].get(cod)
        if cg:
            add("capag", f"Nota CAPAG do Tesouro: {cg['nota']} ({cg['origem'].replace('CAPAG ', '').lower()}; "
                "C e D não podem tomar empréstimo com garantia da União)", "Tesouro Nacional, CAPAG (edição 01/09/2026)")
        b = self.bf["dados"].get(cod)
        if b:
            fam = f"{b['familias']:,}".replace(",", ".")
            add("bolsa_familia", f"Bolsa Família em {self.bf['mes'][4:]}/{self.bf['mes'][:4]}: {_mi(b['valor'])} "
                f"para {fam} famílias", "Portal da Transparência")
            if s and "erro" not in s and cod not in self.ruins and s.get("trib"):
                add("bf_x_trib", f"Estimativa: Bolsa Família de 12 meses (mês de {self.bf['mes'][4:]}/{self.bf['mes'][:4]} × 12) ≈ "
                    f"{_mi(12 * b['valor'])}; tributo próprio de 2025: {_mi(s['trib'])}",
                    "Portal da Transparência e Tesouro (Siconfi)")
        m = self.san.get(cod, {})
        if "esgoto" in m:
            add("esgoto", f"{_pct(100 - m['esgoto'])} dos moradores sem rede de esgoto (Censo 2022; Brasil: 37,5%)",
                "IBGE, Censo 2022")
        if "agua" in m:
            add("agua", f"{_pct(100 - m['agua'])} sem rede geral de água (Censo 2022; Brasil: 17,1%)", "IBGE, Censo 2022")
        if "idhm" in m:
            add("idhm", f"IDHM {m['idhm']:.3f} (dado de 2010, só contexto)".replace(".", ","), "PNUD/IBGE")
        c6 = cod[:6]
        anos = ["2022", "2023", "2024"]
        mortes = sum(self.hom["homicidios"].get(a, {}).get(c6, 0) for a in anos)
        pops = [self.hom["populacao"].get(a, {}).get(c6) or self.hom["populacao"].get(a, {}).get(cod) for a in anos]
        ok = [x for x in pops if x]
        if p["pop"] and p["pop"] >= POP_MIN_TAXA and ok:
            # 2023 não tem estimativa do IBGE (ano seguinte ao Censo): usa a média dos anos que têm
            taxa = 1e5 * mortes / (sum(ok) / len(ok) * len(anos))
            add("agressao", f"Mortes por agressão 2022–24: {mortes} ({taxa:.1f} por 100 mil por ano)".replace(".", ","),
                "DataSUS (SIM), por residência")
        sh = [f for f in self.shows if str(f.get("cod_ibge")) == cod]
        if sh:
            add("shows", f"{len(sh)} contrato(s) de show desde junho/2026 somando {_mi(sum(f['valor'] for f in sh))} "
                f"(contratado, não pago)", "PNCP")
            p["links_shows"] = [f["link"] for f in sh]
        if cod in self.fora:
            p["aviso"] = f"queda de ISS explicada: {self.fora[cod]['motivo']}"
        return p


def texto(p, nome=""):
    linhas = [f"# {nome or p['cod']} (pop. {p['pop']:,})".replace(",", ".") if p["pop"] else f"# {p['cod']}", ""]
    linhas += [f"- {i['texto']} — {i['fonte']}" for i in p["itens"]]
    if p.get("links_shows"):
        linhas += ["", "Links PNCP:"] + [f"- {l}" for l in p["links_shows"]]
    if p.get("aviso"):
        linhas += ["", f"Atenção: {p['aviso']}"]
    linhas += ["", "Regras: só estes números; contratado ≠ pago; sem 'porque'/'em troca'; sem acusação; "
               "cidade < 20 mil hab. com ressalva."]
    return "\n".join(linhas) + "\n"


def main(args):
    b = Base()
    if "--todos" in args:
        tudo = {c: b.pacote(c) for c in b.pop["por_cod"]}
        (D / "pacotes.json").write_text(json.dumps(tudo, ensure_ascii=False), encoding="utf-8")
        print(f"pacotes: {len(tudo)} cidades")
        return
    pasta = D / "pacotes"
    pasta.mkdir(exist_ok=True)
    nomes = {v: k for k, v in b.pop["por_nome"].items()}
    for e in args:
        cod = b.cod(e)
        if not cod:
            print(f"{e}: cidade não encontrada (use código IBGE ou 'Nome/UF')")
            continue
        (pasta / f"{cod}.md").write_text(texto(b.pacote(cod), nomes.get(cod, "").replace("|", "/")), encoding="utf-8")
        print(f"{e}: dados/pacotes/{cod}.md")


if __name__ == "__main__":
    main(sys.argv[1:])

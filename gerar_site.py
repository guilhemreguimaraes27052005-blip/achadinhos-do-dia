"""Gera um site estático de ofertas em docs/ (servido de graça pelo GitHub Pages).
Cada oferta ganha uma página própria, o que ajuda a aparecer no Google."""
from __future__ import annotations

import html
import shutil
from datetime import datetime
from pathlib import Path

from produto import brl, desconto

e = html.escape

CSS = """
:root{--bg:#f6f6f3;--card:#fff;--txt:#1d1d1b;--sub:#5f5f5a;--borda:#e4e4de;--cta:#2f6fde;--cta-txt:#fff;--ok:#1f8a4c}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--card:#1f1f1d;--txt:#f1f1ec;--sub:#a5a59e;--borda:#33332f;--cta:#5b8ff0;--ok:#4cc27e}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
a{color:inherit}.wrap{max-width:1080px;margin:0 auto;padding:0 16px}
header{padding:28px 0 8px}h1{font-size:1.6rem;margin:0 0 4px}.sub{color:var(--sub);margin:0}
.aviso{font-size:.85rem;color:var(--sub);margin:12px 0 20px}
.filtros{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px}
.filtros a{padding:6px 12px;border:1px solid var(--borda);border-radius:999px;text-decoration:none;font-size:.9rem;background:var(--card)}
.grade{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px;padding-bottom:40px}
.card{background:var(--card);border:1px solid var(--borda);border-radius:12px;overflow:hidden;display:flex;flex-direction:column;text-decoration:none}
.card img{width:100%;aspect-ratio:1;object-fit:contain;background:#fff}
.card .c{padding:12px;display:flex;flex-direction:column;gap:6px;flex:1}
.card h2{font-size:.95rem;font-weight:500;margin:0}
.de{color:var(--sub);text-decoration:line-through;font-size:.85rem}.por{font-size:1.25rem;font-weight:700}
.pct{color:var(--ok);font-weight:600;font-size:.9rem}
.btn{display:inline-block;background:var(--cta);color:var(--cta-txt);padding:12px 18px;border-radius:10px;text-decoration:none;font-weight:600;text-align:center}
.oferta{display:grid;grid-template-columns:1fr;gap:24px;padding:24px 0 48px}
@media(min-width:760px){.oferta{grid-template-columns:1fr 1fr}}
.oferta img{width:100%;border-radius:12px;background:#fff;aspect-ratio:1;object-fit:contain}
.cupom{font-family:ui-monospace,monospace;background:var(--card);border:1px dashed var(--borda);padding:4px 8px;border-radius:6px}
footer{color:var(--sub);font-size:.85rem;padding:24px 0;border-top:1px solid var(--borda)}
"""


def _pagina(titulo: str, desc: str, corpo: str, nome_site: str, canonical: str, raiz: str) -> str:
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(titulo)}</title><meta name="description" content="{e(desc)}">
{f'<link rel="canonical" href="{e(canonical)}">' if canonical else ''}
<style>{CSS}</style></head><body><div class="wrap">
{corpo}
<footer>{e(nome_site)} · Os links deste site são links de afiliado: podemos receber comissão pelas compras,
sem custo extra para você. Preços e disponibilidade podem mudar a qualquer momento; confira no Mercado Livre.</footer>
</div></body></html>"""


def _preco_html(o: dict) -> str:
    d = desconto(o)
    s = f'<span class="de">{brl(o["preco_antigo"])}</span>' if d else ""
    s += f'<span class="por">{brl(o["preco"])}</span>'
    if d:
        s += f'<span class="pct">-{d}%</span>'
    return s


def gerar(ofertas: list, textos: dict, destino: Path, nome_site: str, site_url: str) -> int:
    """ofertas: lista já filtrada (ativas e recentes), mais novas primeiro."""
    if destino.exists():
        shutil.rmtree(destino)
    (destino / "oferta").mkdir(parents=True)
    (destino / ".nojekyll").write_text("", encoding="utf-8")
    base = site_url.rstrip("/") + "/" if site_url else ""

    cats = sorted({o["categoria"] for o in ofertas if o.get("categoria")})
    cards = []
    for o in ofertas:
        cat = e(o.get("categoria") or "")
        img = f'<img src="{e(o["imagem"])}" alt="{e(o["titulo"])}" loading="lazy">' if o.get("imagem") else ""
        cards.append(f'<a class="card" data-cat="{cat}" href="oferta/{o["id"]}.html">{img}<div class="c">'
                     f'<h2>{e(o["titulo"])}</h2>{_preco_html(o)}</div></a>')
    filtros = "".join(f'<a href="#" data-f="{e(c)}">{e(c)}</a>' for c in cats)
    script = """<script>document.querySelectorAll('.filtros a').forEach(a=>a.onclick=ev=>{ev.preventDefault();
const f=a.dataset.f||'';document.querySelectorAll('.card').forEach(c=>c.style.display=!f||c.dataset.cat===f?'':'none')})</script>"""
    corpo = (f'<header><h1>{e(nome_site)}</h1><p class="sub">Ofertas do Mercado Livre selecionadas, '
             f'atualizadas todo dia.</p></header><p class="aviso">Atualizado em '
             f'{datetime.now().strftime("%d/%m/%Y %H:%M")} · contém links de afiliado</p>'
             + (f'<nav class="filtros"><a href="#" data-f="">Todas</a>{filtros}</nav>' if cats else "")
             + f'<main class="grade">{"".join(cards) or "<p>Novas ofertas em breve.</p>"}</main>{script}')
    (destino / "index.html").write_text(
        _pagina(f"{nome_site} — ofertas e achadinhos do Mercado Livre",
                "Ofertas e achadinhos do Mercado Livre com desconto, selecionados e atualizados todo dia.",
                corpo, nome_site, base, ""), encoding="utf-8")

    for o in ofertas:
        t = textos.get(o["id"], {})
        img = f'<img src="{e(o["imagem"])}" alt="{e(o["titulo"])}">' if o.get("imagem") else ""
        cupom = f'<p>Cupom: <span class="cupom">{e(o["cupom"])}</span></p>' if o.get("cupom") else ""
        par = f'<p>{e(t.get("paragrafo", ""))}</p>' if t.get("paragrafo") else ""
        ben = f'<p>✅ {e(t.get("beneficio", ""))}</p>' if t.get("beneficio") else ""
        corpo = (f'<p style="padding-top:20px"><a href="../index.html">← Todas as ofertas</a></p>'
                 f'<article class="oferta"><div>{img}</div><div><h1>{e(o["titulo"])}</h1>{ben}'
                 f'<p style="display:flex;gap:10px;align-items:baseline;flex-wrap:wrap">{_preco_html(o)}</p>'
                 f'{cupom}{par}<p><a class="btn" rel="sponsored nofollow noopener" target="_blank" '
                 f'href="{e(o["link_afiliado"], quote=True)}">Ver no Mercado Livre</a></p>'
                 f'<p class="aviso">Preço conferido quando a oferta foi publicada; pode ter mudado.</p></div></article>')
        desc = (t.get("beneficio") or o["titulo"])[:155]
        (destino / "oferta" / f'{o["id"]}.html').write_text(
            _pagina(f'{o["titulo"]} por {brl(o["preco"])} | {nome_site}', desc, corpo, nome_site,
                    f'{base}oferta/{o["id"]}.html' if base else "", "../"), encoding="utf-8")

    if base:
        urls = [base] + [f'{base}oferta/{o["id"]}.html' for o in ofertas]
        (destino / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            + "".join(f"<url><loc>{e(u)}</loc></url>" for u in urls) + "</urlset>", encoding="utf-8")
        (destino / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}sitemap.xml\n", encoding="utf-8")
    return len(ofertas)

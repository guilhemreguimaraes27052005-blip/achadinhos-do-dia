"""Redator: o Claude escreve a chamada, o benefício e um parágrafo curto (para o site).
Preço, desconto, link e aviso de publicidade são sempre montados pelo código,
então a IA nunca inventa preço. O texto gerado fica guardado no estado e é
reaproveitado em todos os canais (1 chamada de IA por oferta)."""
from __future__ import annotations

import html
import json
import os
import random

from produto import brl, desconto

SISTEMA = """Você escreve textos curtos de ofertas para canais brasileiros de achadinhos.
Responda SOMENTE com um objeto JSON com as chaves:
- "chamada": até 8 palavras que despertem interesse, pode ter 1 emoji;
- "beneficio": um benefício concreto em até 20 palavras;
- "paragrafo": 2 a 3 frases (até 60 palavras) sobre para quem o produto serve e como usar;
- "hashtags": lista de 3 a 5 palavras-chave curtas em português, sem '#'.
Regras: sem preços, sem links, sem promessas falsas ("último dia", "estoque acabando"),
sem MAIÚSCULAS gritando, e não invente especificações técnicas que não estejam no título."""

CHAMADAS_FIXAS = ["🔥 Achado do dia!", "💥 Baixou o preço!", "👀 Olha essa oferta", "⚡ Promoção rolando agora"]


def _padrao(o: dict) -> dict:
    return {"chamada": random.choice(CHAMADAS_FIXAS), "beneficio": "",
            "paragrafo": "", "hashtags": [o.get("categoria") or "ofertas", "achadinhos", "mercadolivre"]}


def gerar(o: dict, tom: str) -> dict:
    try:
        import anthropic
        client = anthropic.Anthropic()
        resp = client.beta.messages.create(
            model=os.getenv("CLAUDE_MODEL", "claude-opus-5-5"),
            max_tokens=2000,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=SISTEMA + f"\nTom de voz: {tom}.",
            messages=[{"role": "user", "content":
                       f"Produto: {o['titulo']}\nCategoria: {o.get('categoria') or '-'}\n"
                       f"Observação do dono do canal: {o.get('observacao') or '-'}"}],
        )
    except Exception as e:  # sem biblioteca, credencial ou rede → texto padrão
        print(f"  ⚠️  Claude indisponível ({e.__class__.__name__}); usando texto padrão.")
        return _padrao(o)
    if resp.stop_reason == "refusal":
        return _padrao(o)
    bruto = "".join(b.text for b in resp.content if b.type == "text").strip()
    bruto = bruto[bruto.find("{"): bruto.rfind("}") + 1]
    try:
        dados = json.loads(bruto)
        return {"chamada": str(dados["chamada"]).strip(), "beneficio": str(dados.get("beneficio", "")).strip(),
                "paragrafo": str(dados.get("paragrafo", "")).strip(),
                "hashtags": [str(h).strip().lstrip("#") for h in dados.get("hashtags", [])][:5]}
    except (ValueError, KeyError, TypeError):
        return _padrao(o)


def _linha_preco(o: dict) -> str:
    d = desconto(o)
    if d:
        return f"{brl(o['preco_antigo'])} ➜ {brl(o['preco'])} (-{d}%)"
    return brl(o["preco"])


def telegram(o: dict, t: dict, rodape: str) -> str:
    e = html.escape
    d = desconto(o)
    partes = [f"<b>{e(t['chamada'])}</b>", "", f"🛍️ {e(o['titulo'])}"]
    if t["beneficio"]:
        partes.append(f"✅ {e(t['beneficio'])}")
    partes.append("")
    if d:
        partes.append(f"<s>{brl(o['preco_antigo'])}</s>  ➜  <b>{brl(o['preco'])}</b>  (-{d}%)")
    else:
        partes.append(f"💰 <b>{brl(o['preco'])}</b>")
    if o.get("cupom"):
        partes.append(f"🎟️ Cupom: <code>{e(o['cupom'])}</code>")
    partes += ["", f'👉 <a href="{e(o["link_afiliado"], quote=True)}">Comprar no Mercado Livre</a>',
               "", f"<i>{e(rodape)}</i>", "<i>Preço sujeito a alteração.</i>"]
    legenda = "\n".join(partes)
    if len(legenda) > 1024:  # limite de legenda de foto do Telegram
        legenda = legenda.replace(f"✅ {e(t['beneficio'])}\n", "")
    return legenda[:1024]


def pinterest(o: dict, t: dict, rodape: str) -> tuple:
    """(titulo ≤100, descricao ≤500)"""
    titulo = o["titulo"][:100]
    partes = [t["chamada"], t["beneficio"] or t["paragrafo"], _linha_preco(o)]
    if o.get("cupom"):
        partes.append(f"Cupom: {o['cupom']}")
    partes.append(rodape)
    partes.append(" ".join("#" + h.replace(" ", "") for h in t["hashtags"]))
    return titulo, "\n".join(p for p in partes if p)[:500]


def facebook(o: dict, t: dict, rodape: str) -> str:
    partes = [t["chamada"], "", f"🛍️ {o['titulo']}"]
    if t["beneficio"]:
        partes.append(f"✅ {t['beneficio']}")
    partes += ["", f"💰 {_linha_preco(o)}"]
    if o.get("cupom"):
        partes.append(f"🎟️ Cupom: {o['cupom']}")
    partes += ["", f"👉 {o['link_afiliado']}", "", rodape, "Preço sujeito a alteração."]
    return "\n".join(partes)

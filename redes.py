"""Publicadores Pinterest e Facebook (APIs oficiais, só nos SEUS perfis/páginas)."""
from __future__ import annotations

import os

import requests


class ErroRede(Exception):
    pass


# ── Pinterest (API v5) ───────────────────────────────────
def pinterest_renovar(app_id: str, app_secret: str, refresh_token: str) -> str:
    """O token de acesso do Pinterest vence em ~30 dias; o de renovação dura ~1 ano.
    Com app_id/secret/refresh configurados, pegamos um token novo a cada ciclo."""
    r = requests.post("https://api.pinterest.com/v5/oauth/token", auth=(app_id, app_secret),
                      data={"grant_type": "refresh_token", "refresh_token": refresh_token}, timeout=30)
    if r.status_code >= 300:
        raise ErroRede(f"Pinterest (renovar token) {r.status_code}: {r.text[:300]}")
    return r.json()["access_token"]


def pinterest_publicar(token: str, board_id: str, titulo: str, descricao: str, link: str, imagem: str) -> str:
    r = requests.post(
        "https://api.pinterest.com/v5/pins",
        headers={"Authorization": f"Bearer {token}"},
        json={"board_id": board_id, "title": titulo, "description": descricao, "link": link,
              "alt_text": titulo, "media_source": {"source_type": "image_url", "url": imagem}},
        timeout=60,
    )
    if r.status_code >= 300:
        raise ErroRede(f"Pinterest {r.status_code}: {r.text[:300]}")
    return r.json().get("id", "")


def pinterest_verificar(token: str, board_id: str) -> str:
    r = requests.get(f"https://api.pinterest.com/v5/boards/{board_id}",
                     headers={"Authorization": f"Bearer {token}"}, timeout=30)
    if r.status_code >= 300:
        raise ErroRede(f"Pinterest {r.status_code}: {r.text[:300]}")
    return r.json().get("name", board_id)


# ── Facebook Página (Graph API) ──────────────────────────
def _graph(caminho: str) -> str:
    versao = os.getenv("FB_GRAPH_VERSION", "").strip()
    return f"https://graph.facebook.com/{versao + '/' if versao else ''}{caminho}"


def facebook_publicar(token: str, page_id: str, mensagem: str, imagem: str, link: str) -> str:
    if imagem:
        r = requests.post(_graph(f"{page_id}/photos"),
                          data={"url": imagem, "message": mensagem, "access_token": token}, timeout=60)
    else:
        r = requests.post(_graph(f"{page_id}/feed"),
                          data={"message": mensagem, "link": link, "access_token": token}, timeout=60)
    corpo = r.json() if r.content else {}
    if r.status_code >= 300 or "error" in corpo:
        raise ErroRede(f"Facebook: {corpo.get('error', {}).get('message', r.text[:300])}")
    return corpo.get("post_id") or corpo.get("id", "")


def facebook_verificar(token: str, page_id: str) -> str:
    r = requests.get(_graph(page_id), params={"fields": "name", "access_token": token}, timeout=30)
    corpo = r.json() if r.content else {}
    if "error" in corpo:
        raise ErroRede(f"Facebook: {corpo['error'].get('message')}")
    return corpo.get("name", page_id)

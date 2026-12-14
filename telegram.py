"""Publicador: envia a oferta para o canal pela API oficial de bots do Telegram."""
from __future__ import annotations

import json
from typing import Optional

import requests

API = "https://api.telegram.org/bot{token}/{metodo}"


class ErroTelegram(Exception):
    pass


def _chamar(token: str, metodo: str, dados: dict) -> dict:
    r = requests.post(API.format(token=token, metodo=metodo), data=dados, timeout=30)
    corpo = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if not corpo.get("ok"):
        raise ErroTelegram(corpo.get("description") or f"HTTP {r.status_code}")
    return corpo["result"]


def verificar(token: str, chat_id: str) -> str:
    """Confere token e acesso ao canal. Retorna o @ do bot."""
    bot = _chamar(token, "getMe", {})
    chat = _chamar(token, "getChat", {"chat_id": chat_id})
    membro = _chamar(token, "getChatMember", {"chat_id": chat_id, "user_id": bot["id"]})
    if membro.get("status") != "administrator":
        raise ErroTelegram(f"O bot @{bot['username']} não é administrador de {chat.get('title', chat_id)}.")
    return bot["username"]


def publicar(token: str, chat_id: str, legenda: str, link: str, imagem: Optional[str]) -> int:
    botao = json.dumps({"inline_keyboard": [[{"text": "🛒 Ver oferta", "url": link}]]})
    base = {"chat_id": chat_id, "parse_mode": "HTML", "reply_markup": botao}
    if imagem:
        try:
            msg = _chamar(token, "sendPhoto", {**base, "photo": imagem, "caption": legenda})
            return msg["message_id"]
        except ErroTelegram as e:
            print(f"  ⚠️  Foto recusada ({e}); enviando só texto.")
    msg = _chamar(token, "sendMessage", {**base, "text": legenda, "disable_web_page_preview": "false"})
    return msg["message_id"]

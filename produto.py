"""Leitura das ofertas (planilha Google publicada como CSV, ou ofertas.csv local)
e utilidades de preço.

Obs.: o Mercado Livre bloqueia leitura automática das páginas de produto e não
tem API pública de link de afiliado, por isso título/preço/imagem vêm da planilha.
"""
from __future__ import annotations

import csv
import hashlib
import io
from pathlib import Path
from typing import Optional

import requests

COLUNAS = ["link_afiliado", "titulo", "preco", "preco_antigo", "imagem", "cupom", "categoria", "observacao", "ativo"]


def para_float(valor) -> Optional[float]:
    """Aceita '1.299,90', '1299.90', 'R$ 99' etc."""
    if valor is None:
        return None
    s = str(valor).strip().replace("R$", "").replace(" ", "")
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def brl(valor: Optional[float]) -> str:
    if valor is None:
        return ""
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def desconto(o: dict) -> Optional[int]:
    if o.get("preco") and o.get("preco_antigo") and o["preco_antigo"] > o["preco"]:
        return round((1 - o["preco"] / o["preco_antigo"]) * 100)
    return None


def _normalizar(linha: dict) -> Optional[dict]:
    linha = {k.strip().lower(): (v or "").strip() for k, v in linha.items() if k}
    link = linha.get("link_afiliado", "")
    if not link.startswith("http"):
        return None
    o = {c: linha.get(c, "") for c in COLUNAS}
    o["preco"] = para_float(o["preco"])
    o["preco_antigo"] = para_float(o["preco_antigo"])
    o["ativo"] = o["ativo"].lower() not in ("nao", "não", "n", "0", "false", "off")
    o["id"] = hashlib.sha1(link.encode()).hexdigest()[:10]
    return o


def carregar(fonte: str) -> list:
    """fonte = URL do CSV publicado da planilha Google, ou caminho de um .csv local."""
    if fonte.startswith("http"):
        r = requests.get(fonte, timeout=30)
        r.raise_for_status()
        r.encoding = "utf-8"
        texto = r.text
    else:
        texto = Path(fonte).read_text(encoding="utf-8")
    ofertas = [_normalizar(l) for l in csv.DictReader(io.StringIO(texto))]
    return [o for o in ofertas if o]


def completa(o: dict) -> bool:
    return bool(o["titulo"] and o["preco"])

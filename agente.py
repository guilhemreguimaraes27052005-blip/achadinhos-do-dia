#!/usr/bin/env python3
"""Agente de afiliado Mercado Livre → Telegram, Pinterest, Facebook e site.

Comandos:
  python agente.py ciclo [--simular]   roda uma rodada: posta o que estiver na vez e atualiza o site
  python agente.py verificar           confere as conexões configuradas
  python agente.py listar              mostra as ofertas e onde cada uma já foi postada
  python agente.py rodar [--simular]   modo local: roda um ciclo em cada HORARIO do .env

Na nuvem (GitHub Actions) só o `ciclo` é usado, nos horários do arquivo
.github/workflows/agente.yml.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
    FUSO = ZoneInfo("America/Sao_Paulo")
except Exception:  # pragma: no cover
    FUSO = None

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

import produto
import redator
import redes
import gerar_site
import telegram

PASTA = Path(__file__).resolve().parent
ESTADO = PASTA / "estado.json"
MAX_TENTATIVAS = 3

if load_dotenv:
    load_dotenv(PASTA / ".env")


def cfg(nome: str, padrao: str = "") -> str:
    return (os.getenv(nome) or padrao).strip()


def cfg_int(nome: str, padrao: int) -> int:
    try:
        return int(cfg(nome, str(padrao)))
    except ValueError:
        return padrao


def agora() -> datetime:
    return datetime.now(FUSO) if FUSO else datetime.now()


# ── estado (o que já foi postado) ────────────────────────
def ler_estado() -> dict:
    if ESTADO.exists():
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    return {"ofertas": {}, "contagem": {}}


def salvar_estado(estado: dict) -> None:
    tmp = ESTADO.with_suffix(".tmp")
    tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    tmp.replace(ESTADO)


def fonte() -> str:
    return cfg("PLANILHA_CSV_URL") or str(PASTA / "ofertas.csv")


# ── canais ───────────────────────────────────────────────
def canais_ativos() -> dict:
    if cfg("PINTEREST_REFRESH_TOKEN") and cfg("PINTEREST_APP_ID") and cfg("PINTEREST_APP_SECRET") \
            and not os.environ.get("_PIN_RENOVADO"):
        try:
            os.environ["PINTEREST_TOKEN"] = redes.pinterest_renovar(
                cfg("PINTEREST_APP_ID"), cfg("PINTEREST_APP_SECRET"), cfg("PINTEREST_REFRESH_TOKEN"))
            os.environ["_PIN_RENOVADO"] = "1"
        except Exception as e:
            print(f"  ⚠️  {e}")
    return {
        "telegram": bool(cfg("TELEGRAM_BOT_TOKEN") and cfg("TELEGRAM_CHAT_ID")),
        "pinterest": bool(cfg("PINTEREST_TOKEN") and cfg("PINTEREST_BOARD_ID")),
        "facebook": bool(cfg("FACEBOOK_PAGE_TOKEN") and cfg("FACEBOOK_PAGE_ID")),
    }


def publicar(canal: str, o: dict, t: dict, rodape: str, simular: bool) -> None:
    if canal == "telegram":
        texto = redator.telegram(o, t, rodape)
        if simular:
            print(f"  [telegram] imagem={o.get('imagem') or '-'}\n" + _recuo(texto))
            return
        telegram.publicar(cfg("TELEGRAM_BOT_TOKEN"), cfg("TELEGRAM_CHAT_ID"), texto, o["link_afiliado"], o.get("imagem"))
    elif canal == "pinterest":
        titulo, desc = redator.pinterest(o, t, rodape)
        if simular:
            print(f"  [pinterest] {titulo}\n" + _recuo(desc))
            return
        redes.pinterest_publicar(cfg("PINTEREST_TOKEN"), cfg("PINTEREST_BOARD_ID"), titulo, desc,
                                 o["link_afiliado"], o["imagem"])
    elif canal == "facebook":
        texto = redator.facebook(o, t, rodape)
        if simular:
            print("  [facebook]\n" + _recuo(texto))
            return
        redes.facebook_publicar(cfg("FACEBOOK_PAGE_TOKEN"), cfg("FACEBOOK_PAGE_ID"), texto,
                                o.get("imagem", ""), o["link_afiliado"])


def _recuo(s: str) -> str:
    return "\n".join("    │ " + l for l in s.splitlines())


def ciclo(simular: bool = False) -> None:
    inicio = agora()
    hoje = inicio.strftime("%Y-%m-%d")
    print(f"🤖 Ciclo {inicio.strftime('%d/%m %H:%M')} · fonte: {'planilha' if fonte().startswith('http') else Path(fonte()).name}")
    try:
        ofertas = produto.carregar(fonte())
    except Exception as e:
        sys.exit(f"❌ Não consegui ler as ofertas: {e}")

    estado = ler_estado()
    reg = estado.setdefault("ofertas", {})
    cont = estado.setdefault("contagem", {})
    dias = cfg_int("OFERTA_DIAS", 10)
    limite = (inicio - timedelta(days=dias)).isoformat()

    validas = []
    for o in ofertas:
        if not o["ativo"]:
            continue
        if not produto.completa(o):
            print(f"  ⏭️  Ignorada (falta título ou preço): {o['link_afiliado']}")
            continue
        r = reg.setdefault(o["id"], {"visto": inicio.isoformat(timespec="minutes")})
        if r["visto"] >= limite:
            validas.append(o)
    validas.sort(key=lambda o: reg[o["id"]]["visto"])  # mais antigas primeiro na fila de postagem
    print(f"  {len(validas)} oferta(s) válidas nos últimos {dias} dias.")

    tom = cfg("TOM", "animado, direto, brasileiro, poucos emojis")
    rodape = cfg("RODAPE", "🔗 Link de afiliado · #publi")
    ativos = canais_ativos()
    if simular:
        ativos = {k: True for k in ativos}

    cotas = {
        "telegram": cfg_int("TELEGRAM_POR_CICLO", 2),
        "pinterest": min(cfg_int("PINTEREST_POR_CICLO", 1),
                         max(0, cfg_int("PINTEREST_POR_DIA", 5) - cont.get(f"pinterest:{hoje}", 0))),
        "facebook": cfg_int("FACEBOOK_POR_CICLO", 1),
    }

    for canal, ligado in ativos.items():
        if not ligado or cotas[canal] <= 0:
            continue
        fila = [o for o in validas
                if canal not in reg[o["id"]]
                and reg[o["id"]].get(f"falhas_{canal}", 0) < MAX_TENTATIVAS
                and (canal != "pinterest" or o.get("imagem"))]
        for o in fila[: cotas[canal]]:
            r = reg[o["id"]]
            if "textos" not in r:
                r["textos"] = redator.gerar(o, tom)
            print(f"→ {canal}: {o['titulo'][:60]}")
            try:
                publicar(canal, o, r["textos"], rodape, simular)
            except Exception as e:  # um canal com erro não para os outros
                r[f"falhas_{canal}"] = r.get(f"falhas_{canal}", 0) + 1
                r[f"erro_{canal}"] = str(e)[:300]
                print(f"  ❌ {e}")
            else:
                if not simular:
                    r[canal] = agora().isoformat(timespec="minutes")
                    cont[f"{canal}:{hoje}"] = cont.get(f"{canal}:{hoje}", 0) + 1
                    print("  ✅ postado")
            if not simular:
                salvar_estado(estado)
                time.sleep(3)

    # textos para o site (todas as válidas)
    for o in validas:
        if not reg[o["id"]].get("textos"):
            reg[o["id"]]["textos"] = redator.gerar(o, tom)
    if cfg("SITE", "sim").lower() not in ("nao", "não", "0", "off"):
        destino = PASTA / ("site_previa" if simular else "docs")
        n = gerar_site.gerar(list(reversed(validas)), {k: v.get("textos") or {} for k, v in reg.items()},
                               destino, cfg("NOME_CANAL", "Achadinhos do Dia"), cfg("SITE_URL"))
        print(f"🌐 Site gerado com {n} oferta(s) em {destino.name}/")

    # limpa contagens antigas
    for k in [k for k in cont if k.split(":")[-1] < (inicio - timedelta(days=7)).strftime("%Y-%m-%d")]:
        del cont[k]
    if not simular:
        salvar_estado(estado)


# ── comandos ─────────────────────────────────────────────
def cmd_verificar(_a) -> None:
    ativos = canais_ativos()
    ok = True
    try:
        print(f"📄 Ofertas: {len(produto.carregar(fonte()))} linha(s) lidas de {'planilha' if fonte().startswith('http') else Path(fonte()).name}")
    except Exception as e:
        ok = False
        print(f"❌ Ofertas: {e}")
    testes = {
        "telegram": lambda: "@" + telegram.verificar(cfg("TELEGRAM_BOT_TOKEN"), cfg("TELEGRAM_CHAT_ID")) + " é admin do canal",
        "pinterest": lambda: "pasta " + redes.pinterest_verificar(cfg("PINTEREST_TOKEN"), cfg("PINTEREST_BOARD_ID")),
        "facebook": lambda: "página " + redes.facebook_verificar(cfg("FACEBOOK_PAGE_TOKEN"), cfg("FACEBOOK_PAGE_ID")),
    }
    for canal, teste in testes.items():
        if not ativos[canal]:
            print(f"⚪ {canal}: não configurado")
            continue
        try:
            print(f"✅ {canal}: {teste()}")
        except Exception as e:
            ok = False
            print(f"❌ {canal}: {e}")
    if not ok:
        sys.exit(1)


def cmd_listar(_a) -> None:
    estado = ler_estado()["ofertas"]
    for o in produto.carregar(fonte()):
        r = estado.get(o["id"], {})
        onde = ", ".join(c for c in ("telegram", "pinterest", "facebook") if c in r) or "ainda não postada"
        print(f"• {(o['titulo'] or o['link_afiliado'])[:60]:<60}  {onde}")


def cmd_rodar(a) -> None:
    horarios = [h.strip() for h in cfg("HORARIOS", "08:00,12:30,19:00,21:30").split(",") if h.strip()]
    print(f"Modo local. Horários: {', '.join(horarios)}. Ctrl+C para parar.")
    feitos = set()
    while True:
        chave = agora().strftime("%Y-%m-%d %H:%M")
        if chave[-5:] in horarios and chave not in feitos:
            feitos.add(chave)
            ciclo(a.simular)
        time.sleep(20)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("ciclo")
    s.add_argument("--simular", action="store_true", help="mostra os posts sem enviar e gera o site em site_previa/")
    s.set_defaults(f=lambda a: ciclo(a.simular))
    sub.add_parser("verificar").set_defaults(f=cmd_verificar)
    sub.add_parser("listar").set_defaults(f=cmd_listar)
    s = sub.add_parser("rodar")
    s.add_argument("--simular", action="store_true")
    s.set_defaults(f=cmd_rodar)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nAté mais!")

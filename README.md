# Agente de Ofertas — Mercado Livre afiliado

Você cola links numa planilha. O resto é automático, na nuvem, 4x por dia
(08:00, 12:30, 19:00, 21:30, horário de Brasília):

```
Planilha Google ──► Agente (GitHub Actions, grátis) ──► Telegram (canal)
   (você, ~10 min/dia)        │  textos pelo Claude      ├► Pinterest (pins — traz gente nova pela busca)
                              │                          ├► Página do Facebook
                              └──────────────────────────└► Site de ofertas (GitHub Pages — traz gente pelo Google)
```

Seu computador pode ficar desligado.

## A sua parte diária (~10 min)

1. Entre na **Central de Afiliados** do Mercado Livre e escolha 10–20 produtos com desconto bom.
2. Em cada um: **Compartilhar → copiar link**. Na planilha, cole o link, o título, o preço
   ("por"), o preço "de" (se tiver desconto) e o endereço da foto
   (botão direito na foto → *Copiar endereço da imagem*).
3. Pronto. O agente posta aos poucos durante os próximos dias.

Colunas da planilha (veja `modelo_planilha.csv`):

| coluna | obrigatório | exemplo |
|---|---|---|
| link_afiliado | sim | https://mercadolivre.com/sec/abc123 |
| titulo | sim | Air Fryer 4L Antiaderente |
| preco | sim | 299,90 |
| preco_antigo | não | 449,90 |
| imagem | só p/ Pinterest | https://http2.mlstatic.com/....jpg |
| cupom | não | CUPOM10 |
| categoria | não | Casa |
| observacao | não | dica para a IA: "boa para quem mora sozinho" |
| ativo | não | escreva `não` para tirar a oferta do ar |

Ofertas ficam no site e na fila por `OFERTA_DIAS` (10 dias); depois saem sozinhas.

**Por que essa parte não é automática:** o Mercado Livre não oferece API para gerar
links de afiliado e bloqueia robôs nas páginas de produto. Automatizar o painel da
sua conta arriscaria bloqueio e perda das comissões.

## Configuração (uma vez)

Os valores secretos ficam em **GitHub → seu repositório → Settings → Secrets and
variables → Actions**. *Secrets* = coisas que funcionam como senha; *Variables* = o resto.

| Onde | Nome | O que é |
|---|---|---|
| Secret | `PLANILHA_CSV_URL` | Planilha Google → Arquivo → Compartilhar → **Publicar na web** → formato **CSV** → copiar link |
| Secret | `TELEGRAM_BOT_TOKEN` | token do @BotFather |
| Variable | `TELEGRAM_CHAT_ID` | `@seu_canal` (o bot precisa ser admin) |
| Secret | `PINTEREST_APP_ID`, `PINTEREST_APP_SECRET`, `PINTEREST_REFRESH_TOKEN` | app em developers.pinterest.com (conta Business) — o token se renova sozinho |
| Variable | `PINTEREST_BOARD_ID` | ID da pasta onde os pins entram |
| Secret | `FACEBOOK_PAGE_TOKEN` | token de longa duração da Página (developers.facebook.com) |
| Variable | `FACEBOOK_PAGE_ID` | ID da Página |
| Secret | `ANTHROPIC_API_KEY` | chave do Claude (platform.claude.com) — opcional, deixa os textos melhores |
| Variable | `NOME_CANAL`, `SITE_URL`, `TOM`, `CLAUDE_MODEL` | nome, endereço do site, tom de voz, modelo (`claude-haiku-5-5` é o mais barato) |
| Variable | `TELEGRAM_POR_CICLO`, `PINTEREST_POR_DIA` | quantidade (padrão 2 por horário / 5 por dia) |

Canal sem configuração é simplesmente pulado — dá para começar só com Telegram + site
e ligar Pinterest/Facebook depois.

**Rodar agora (sem esperar o horário):** GitHub → aba **Actions** → *Agente de ofertas* → **Run workflow**.

## No seu computador (testes)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env       # preencha
python agente.py verificar        # testa as conexões
python agente.py ciclo --simular  # mostra os posts e gera uma prévia do site em site_previa/
python agente.py listar           # onde cada oferta já foi postada
```

## Regras para não perder nada

- O agente só posta nos **seus** canais, pelas APIs oficiais. Nunca adicione
  automação que poste em grupos, comentários ou perfis de outras pessoas: é spam e
  leva a banimento e perda das comissões.
- O Pinterest pune volume alto de links de afiliado. Mantenha `PINTEREST_POR_DIA` baixo (3–8).
- O aviso de publicidade (`RODAPE`, rodapé do site) é exigido pelo CONAR e pelo programa — não remova.
- Preço errado queima o canal: confira antes de colar e marque `ativo = não` quando a oferta acabar.

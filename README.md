# 🎵 niko — bot de música para Discord

Bot de música em Python que toca áudio do YouTube (por **link** ou por **busca**)
num canal de voz, com **fila**, controle por **comandos** e por **botões**.

> ⚠️ **Uso privado.** Transmitir áudio do YouTube viola os Termos de Uso do
> YouTube. Este projeto é para uso pessoal/educacional, sem monetização.

## ✨ Recursos
- 🔎 Toca por **link de vídeo**, **link de playlist** ou **busca por texto**
- 📋 **Fila** com visualização das próximas, remover faixa específica e pular
- 🎛️ Embed de "tocando agora" com **botões** (⏯️ pausar/retomar, ⏭️ pular, ⏹️ parar)
- 💤 Sai sozinho do canal após ~5 min de inatividade
- 🔊 Carrega a `libopus` automaticamente (macOS e Linux) — sem ficar "mudo"

## 🤖 Comandos
| Comando | O que faz |
|---|---|
| `!nikoplay <link ou busca>` | Entra no seu canal de voz e toca/enfileira (aceita playlist) |
| `!nikoqueue` | Mostra a música atual e as próximas numeradas |
| `!nikonp` | Mostra só o que está tocando agora |
| `!nikoskip` | Pula pra próxima (só se houver próxima na fila) |
| `!nikoremove <nº>` | Remove uma faixa específica da fila |
| `!nikopause` / `!nikoresume` | Pausa / retoma |
| `!nikostop` | Para tudo e limpa a fila |
| `!nikoleave` | Desconecta do canal de voz |
| `!nikohelp` | Lista todos os comandos |

## 📦 Pré-requisitos
- **Python 3.9+** (testado com 3.13)
- **FFmpeg** instalado e no PATH (`ffmpeg -version`)
- Token de bot do Discord

## 🚀 Rodando localmente (desenvolvimento)
```bash
git clone https://github.com/manolow5/niko-discord-bot.git
cd niko-discord-bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # edite e cole seu token em DISCORD_TOKEN=
python bot.py
```

## ⚙️ Configuração no Discord Developer Portal
1. Acesse https://discord.com/developers/applications e abra (ou crie) sua aplicação.
2. Aba **Bot** → ative **MESSAGE CONTENT INTENT** (obrigatório p/ ler `!nikoplay`).
3. Copie o **Bot Token** (em *Reset Token*) e cole no `.env`.
4. Convide o bot com permissões **Connect** + **Speak** (e ver/enviar mensagens):
   ```
   https://discord.com/api/oauth2/authorize?client_id=<CLIENT_ID>&permissions=3230720&scope=bot
   ```
   Troque `<CLIENT_ID>` pelo *Application ID* da sua aplicação.

## 🐳 Deploy com Docker (ex.: ZimaOS, NAS, VPS)
Deploy **manual** — você sobe/atualiza quando quiser. O bot não abre nenhuma
porta de entrada (só faz conexões de saída pro Discord).

### Via SSH (recomendado)
```bash
ssh <usuario>@<ip-do-servidor>

git clone https://github.com/manolow5/niko-discord-bot.git
cd niko-discord-bot

# token fica SÓ no servidor, nunca no git:
echo "DISCORD_TOKEN=seu_token_aqui" > .env

docker compose up -d --build      # builda e roda em background
docker compose logs -f            # acompanhar os logs
```

**Atualizar** quando houver código novo:
```bash
cd niko-discord-bot
git pull
docker compose up -d --build
```
Parar: `docker compose down`

### Via interface web do ZimaOS/CasaOS
Use o instalador de *app customizado* apontando para o `docker-compose.yml`
deste repositório (com os arquivos disponíveis no aparelho) e informe a variável
`DISCORD_TOKEN`. O caminho por SSH acima é mais simples e reproduzível.

## 🛠️ Solução de problemas
- **Não responde a `!nikoplay`** → *Message Content Intent* não está ligado.
- **Entra no canal mas fica mudo** → `libopus` não carregada. No macOS:
  `brew install opus`. No Docker já vem com o FFmpeg. O bot tenta carregar
  sozinho e loga `🔊 libopus carregada de: ...` no startup.
- **`stream indisponível` / erro de áudio** → atualize o yt-dlp:
  `pip install -U yt-dlp` (o YouTube muda com frequência).
- **YouTube bloqueando (403 / "Sign in to confirm…")** → no `.env`, defina
  `YTDLP_COOKIES_FROM_BROWSER=chrome` (ou o seu navegador).

## 🗂️ Estrutura
```
bot.py              # entrypoint (token, intents, SSL/opus, logging)
music/cog.py        # comandos !niko*
music/player.py     # fila + loop de reprodução (por servidor)
music/ytdl.py       # wrapper do yt-dlp + FFmpeg
music/ui.py         # botões do player
Dockerfile          # imagem (Python + ffmpeg)
docker-compose.yml  # deploy
```

## 📄 Licença
[MIT](LICENSE) — sinta-se livre pra usar, estudar e contribuir.

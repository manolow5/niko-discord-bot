"""Entrypoint do bot de musica 'niko'."""

from __future__ import annotations

import os

# IMPORTANTE: configurar o bundle de certificados CA ANTES de importar discord/
# aiohttp. O Python do python.org no macOS nao instala CAs por padrao, e o
# OpenSSL le SSL_CERT_FILE no momento em que o modulo de rede e importado — setar
# depois (ex.: dentro de um import posterior) chega tarde demais e a conexao com
# o Discord falha com CERTIFICATE_VERIFY_FAILED. Isso cobre REST, gateway e voz.
try:
    import certifi

    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
except ImportError:
    pass

import asyncio
import logging

import discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = os.getenv("COMMAND_PREFIX", "!")

intents = discord.Intents.default()
intents.message_content = True  # privilegiada: necessaria pra ler !nikoplay ...
intents.voice_states = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None)


def ensure_opus() -> bool:
    """Garante que a libopus esteja carregada (necessaria pra ENVIAR audio).

    Sem o Opus, o bot conecta no canal de voz mas fica MUDO. No macOS, o
    discord.py nao acha a libopus do Homebrew sozinho (find_library nao busca em
    /opt/homebrew), entao a gente carrega pelo caminho explicito.
    """
    if discord.opus.is_loaded():
        return True

    import ctypes.util
    import glob

    candidates: list[str] = []
    found = ctypes.util.find_library("opus")
    if found:
        candidates.append(found)
    for pattern in (
        "/opt/homebrew/lib/libopus.dylib",       # Homebrew Apple Silicon
        "/opt/homebrew/lib/libopus.0.dylib",
        "/usr/local/lib/libopus.dylib",          # Homebrew Intel
        "/usr/local/lib/libopus.0.dylib",
        "/opt/homebrew/Cellar/opus/*/lib/libopus.dylib",
        "/usr/local/Cellar/opus/*/lib/libopus.dylib",
        "/usr/lib/x86_64-linux-gnu/libopus.so*",   # Linux amd64 (Debian/Ubuntu) — container/ZimaOS
        "/usr/lib/aarch64-linux-gnu/libopus.so*",  # Linux arm64
        "/usr/lib/*/libopus.so*",
        "/usr/lib/libopus.so*",
        "/usr/local/lib/libopus.so*",
    ):
        candidates.extend(glob.glob(pattern))

    for path in candidates:
        try:
            discord.opus.load_opus(path)
            if discord.opus.is_loaded():
                print(f"🔊 libopus carregada de: {path}", flush=True)
                return True
        except Exception:
            continue
    return False


@bot.event
async def on_ready():
    # flush=True: sem isso o print fica preso no buffer quando a saida vai pra
    # arquivo (ex.: rodando em background), e voce nao ve que o bot conectou.
    print(f"✅ Conectado como {bot.user} (id: {bot.user.id})", flush=True)
    print(f"Pronto! Use {PREFIX}nikoplay <link ou busca> num canal de voz.", flush=True)


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"Faltou um argumento. Ex.: `{PREFIX}nikoplay <link ou busca>`.")
        return
    if isinstance(error, commands.BadArgument):
        await ctx.send("Argumento inválido. Confira e tente de novo.")
        return
    original = getattr(error, "original", error)
    await ctx.send(f"⚠️ {original}")
    print(f"[erro] {type(original).__name__}: {original}", flush=True)


async def main():
    if not TOKEN:
        raise SystemExit(
            "DISCORD_TOKEN não definido. Crie um arquivo .env com "
            "DISCORD_TOKEN=seu_token (veja .env.example)."
        )
    # Logs do discord.py vao pro stderr (line-buffered), entao aparecem na hora:
    # "logging in", "connected to Gateway", reconexoes, etc.
    discord.utils.setup_logging(level=logging.INFO)
    if not ensure_opus():
        print(
            "⚠️ libopus NAO encontrada — o bot vai conectar mas ficar MUDO. "
            "Instale com: brew install opus",
            flush=True,
        )
    async with bot:
        await bot.load_extension("music.cog")
        await bot.start(TOKEN)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

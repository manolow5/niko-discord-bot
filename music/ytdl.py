"""Wrapper em torno do yt-dlp e do FFmpeg.

Responsabilidades:
- Resolver o que o usuario digitou (link de video, link de playlist ou texto de
  busca) numa lista de `Track`.
- Resolver a URL de stream de uma `Track` *na hora de tocar* (just-in-time),
  porque as URLs de stream do YouTube expiram em poucas horas.
- Construir a fonte de audio (FFmpeg) que o discord.py reproduz.
"""

from __future__ import annotations

import asyncio
import functools
import os
from dataclasses import dataclass
from typing import Optional

import discord
import yt_dlp

# Silencia a mensagem de "reporte um bug" que o yt-dlp imprime em alguns erros.
yt_dlp.utils.bug_reports_message = lambda *args, **kwargs: ""

# Cookies do navegador (opcional) — util se o YouTube comecar a bloquear o bot.
_COOKIES_BROWSER = os.getenv("YTDLP_COOKIES_FROM_BROWSER")

# Opcoes base do yt-dlp.
_YDL_BASE_OPTS = {
    "format": "bestaudio/best",
    "quiet": True,
    "no_warnings": True,
    "default_search": "ytsearch1",  # texto puro -> pega o 1o resultado da busca
    "source_address": "0.0.0.0",     # forca IPv4 (evita alguns erros de extracao)
    "ignoreerrors": True,
}

# Opcoes do FFmpeg. O 'before' garante reconexao em streams instaveis.
FFMPEG_BEFORE_OPTIONS = "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5"
FFMPEG_OPTIONS = "-vn"


@dataclass
class Track:
    """Uma faixa na fila. `stream_url` so e preenchida ao tocar."""

    title: str
    webpage_url: str
    requester_id: int
    requester_name: str
    duration: Optional[int] = None  # em segundos
    stream_url: Optional[str] = None

    @property
    def duration_str(self) -> str:
        if not self.duration:
            return "ao vivo/?"
        minutes, seconds = divmod(int(self.duration), 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours}:{minutes:02d}:{seconds:02d}"
        return f"{minutes}:{seconds:02d}"


def _apply_cookies(opts: dict) -> dict:
    if _COOKIES_BROWSER:
        opts["cookiesfrombrowser"] = (_COOKIES_BROWSER,)
    return opts


def _wants_playlist(query: str) -> bool:
    """Trata como playlist apenas URLs dedicadas de playlist.

    Assim, colar um `watch?v=X&list=Y` toca SO o video X (comportamento menos
    surpreendente), enquanto um `playlist?list=Y` enfileira a playlist inteira.
    """
    return "playlist?list=" in query or "/playlist" in query


def _extract(query: str, opts: dict) -> Optional[dict]:
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(query, download=False)


def _track_from_entry(entry: dict, requester) -> Optional[Track]:
    if not entry:
        return None
    title = entry.get("title") or "Faixa desconhecida"
    url = entry.get("webpage_url") or entry.get("url") or ""
    if not url.startswith("http"):
        video_id = entry.get("id")
        if not video_id:
            return None
        url = f"https://www.youtube.com/watch?v={video_id}"
    return Track(
        title=title,
        webpage_url=url,
        duration=entry.get("duration"),
        requester_id=requester.id,
        requester_name=getattr(requester, "display_name", str(requester)),
    )


async def search_or_url(query: str, requester) -> list[Track]:
    """Resolve a query do usuario numa lista de Tracks (sem resolver o stream).

    - Link de video unico -> 1 Track.
    - Link de playlist -> N Tracks (rapido, via extract_flat).
    - Texto puro -> 1 Track (1o resultado da busca no YouTube).
    """
    loop = asyncio.get_running_loop()
    opts = dict(_YDL_BASE_OPTS)
    opts["noplaylist"] = not _wants_playlist(query)
    # extract_flat='in_playlist' lista as entradas da playlist sem resolver cada
    # stream (rapido e seguro); um video unico ainda vem com metadados completos.
    opts["extract_flat"] = "in_playlist"
    _apply_cookies(opts)

    data = await loop.run_in_executor(None, functools.partial(_extract, query, opts))
    if not data:
        return []

    tracks: list[Track] = []
    entries = data.get("entries")
    if entries is not None:
        for entry in entries:
            track = _track_from_entry(entry, requester)
            if track:
                tracks.append(track)
    else:
        track = _track_from_entry(data, requester)
        if track:
            tracks.append(track)
    return tracks


async def resolve_stream(track: Track) -> Track:
    """Resolve a URL de stream da faixa (just-in-time, ao tocar)."""
    loop = asyncio.get_running_loop()
    opts = dict(_YDL_BASE_OPTS)
    opts["noplaylist"] = True
    opts["extract_flat"] = False
    _apply_cookies(opts)

    data = await loop.run_in_executor(
        None, functools.partial(_extract, track.webpage_url, opts)
    )
    if not data:
        raise RuntimeError("nao consegui extrair os dados do video")
    if data.get("entries"):
        data = data["entries"][0]

    track.stream_url = data.get("url")
    if not track.stream_url:
        raise RuntimeError("stream de audio indisponivel")
    # Atualiza metadados que talvez nao tenham vindo na listagem flat.
    track.duration = track.duration or data.get("duration")
    if track.title in (None, "", "Faixa desconhecida"):
        track.title = data.get("title", track.title)
    return track


def make_source(track: Track, volume: float = 0.5) -> discord.AudioSource:
    """Cria a fonte de audio FFmpeg a partir da stream_url ja resolvida."""
    audio = discord.FFmpegPCMAudio(
        track.stream_url,
        before_options=FFMPEG_BEFORE_OPTIONS,
        options=FFMPEG_OPTIONS,
    )
    return discord.PCMVolumeTransformer(audio, volume=volume)

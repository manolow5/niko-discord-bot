"""Fila e loop de reproducao, um por servidor (guild)."""

from __future__ import annotations

import asyncio
from collections import deque
from typing import Optional

import discord

from . import ytdl
from .ui import PlayerControls

# Desconecta sozinho apos este tempo (segundos) sem nada na fila.
IDLE_TIMEOUT = 300


class GuildPlayer:
    def __init__(self, cog, guild_id: int):
        self.cog = cog
        self.bot = cog.bot
        self.guild_id = guild_id

        self.queue: deque[ytdl.Track] = deque()
        self.current: Optional[ytdl.Track] = None
        self.voice: Optional[discord.VoiceClient] = None
        self.text_channel: Optional[discord.abc.Messageable] = None
        self.volume = 0.5
        self.now_playing_message: Optional[discord.Message] = None

        self._next_event = asyncio.Event()     # disparado quando a faixa termina
        self._enqueue_event = asyncio.Event()  # disparado quando algo entra na fila
        self._task = self.bot.loop.create_task(self._player_loop())

    # ------------------------------------------------------------------ fila ---
    def enqueue(self, track: ytdl.Track) -> None:
        self.queue.append(track)
        self._enqueue_event.set()

    def upcoming(self, limit: Optional[int] = None) -> list[ytdl.Track]:
        items = list(self.queue)
        return items if limit is None else items[:limit]

    def remove(self, index: int) -> Optional[ytdl.Track]:
        """Remove a faixa na posicao `index` (1-based) da fila."""
        if index < 1 or index > len(self.queue):
            return None
        items = list(self.queue)
        track = items.pop(index - 1)
        self.queue = deque(items)
        return track

    def clear(self) -> None:
        self.queue.clear()

    # ------------------------------------------------------------- controles ---
    def skip(self) -> str:
        """Pula pra proxima musica — SO se houver proxima na fila.

        Sem essa checagem, o skip pararia a atual e descobriria a fila vazia
        depois, deixando o bot mudo. Retorna o status pra UI/comando avisar:
        'skipped' | 'empty_queue' | 'nothing_playing'.
        """
        if not (self.voice and (self.voice.is_playing() or self.voice.is_paused())):
            return "nothing_playing"
        if not self.queue:
            return "empty_queue"
        self.voice.stop()  # dispara o callback `after` -> avanca pra proxima
        return "skipped"

    def pause(self) -> bool:
        if self.voice and self.voice.is_playing():
            self.voice.pause()
            return True
        return False

    def resume(self) -> bool:
        if self.voice and self.voice.is_paused():
            self.voice.resume()
            return True
        return False

    async def stop(self) -> None:
        """Para a faixa atual e limpa a fila (o bot continua conectado)."""
        self.clear()
        if self.voice:
            self.voice.stop()

    async def destroy(self) -> None:
        """Encerra o player: limpa a fila, cancela o loop e desconecta."""
        self.clear()
        if self._task:
            self._task.cancel()
        await self._cleanup_now_playing_message()
        if self.voice and self.voice.is_connected():
            await self.voice.disconnect()
        self.voice = None

    # ----------------------------------------------------------- loop interno ---
    async def _player_loop(self) -> None:
        await self.bot.wait_until_ready()
        while True:
            self._next_event.clear()

            track = await self._get_next_track()
            if track is None:  # timeout de ociosidade
                await self._idle_disconnect()
                return

            try:
                await ytdl.resolve_stream(track)
                source = ytdl.make_source(track, volume=self.volume)
            except Exception as exc:  # faixa quebrada -> avisa e pula
                if self.text_channel:
                    await self.text_channel.send(
                        f"⚠️ Pulei **{track.title}** (erro ao carregar: {exc})."
                    )
                continue

            self.current = track
            self.voice.play(source, after=self._after_playback)
            await self._announce_now_playing(track)

            await self._next_event.wait()
            self.current = None
            await self._cleanup_now_playing_message()

    async def _get_next_track(self) -> Optional[ytdl.Track]:
        while not self.queue:
            self._enqueue_event.clear()
            if self.queue:  # re-checa pra evitar perder o sinal
                break
            try:
                await asyncio.wait_for(self._enqueue_event.wait(), timeout=IDLE_TIMEOUT)
            except asyncio.TimeoutError:
                return None
        return self.queue.popleft()

    def _after_playback(self, error: Optional[Exception]) -> None:
        # Roda na thread de voz; precisa voltar pro event loop com thread-safe.
        if error:
            print(f"[player] erro na reproducao: {error}", flush=True)
        self.bot.loop.call_soon_threadsafe(self._next_event.set)

    async def _announce_now_playing(self, track: ytdl.Track) -> None:
        if not self.text_channel:
            return
        embed = self.cog.build_now_playing_embed(track, self)
        view = PlayerControls(self)
        self.now_playing_message = await self.text_channel.send(embed=embed, view=view)

    async def _cleanup_now_playing_message(self) -> None:
        message = self.now_playing_message
        self.now_playing_message = None
        if message:
            try:
                await message.edit(view=None)
            except discord.HTTPException:
                pass

    async def _idle_disconnect(self) -> None:
        if self.text_channel:
            try:
                await self.text_channel.send("💤 Saindo por inatividade.")
            except discord.HTTPException:
                pass
        if self.voice and self.voice.is_connected():
            await self.voice.disconnect()
        self.voice = None
        self.cog.remove_player(self.guild_id)

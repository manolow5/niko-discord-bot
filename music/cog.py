"""Cog com os comandos !niko* do bot de musica."""

from __future__ import annotations

import discord
from discord.ext import commands

from . import ytdl
from .player import GuildPlayer

EMBED_COLOR = 0x1DB954


class Music(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.players: dict[int, GuildPlayer] = {}

    # ----------------------------------------------------------- utilitarios ---
    def get_player(self, ctx: commands.Context) -> GuildPlayer:
        player = self.players.get(ctx.guild.id)
        if player is None:
            player = GuildPlayer(self, ctx.guild.id)
            self.players[ctx.guild.id] = player
        player.text_channel = ctx.channel
        return player

    def remove_player(self, guild_id: int) -> None:
        self.players.pop(guild_id, None)

    async def ensure_voice(self, ctx: commands.Context, player: GuildPlayer):
        """Conecta (ou move) o bot pro canal de voz de quem chamou."""
        if ctx.author.voice is None or ctx.author.voice.channel is None:
            raise commands.CommandError("Você precisa estar num canal de voz primeiro.")
        channel = ctx.author.voice.channel
        if player.voice is None or not player.voice.is_connected():
            player.voice = await channel.connect()
        elif player.voice.channel.id != channel.id:
            await player.voice.move_to(channel)
        return player.voice

    def build_now_playing_embed(self, track: ytdl.Track, player: GuildPlayer) -> discord.Embed:
        embed = discord.Embed(
            title="🎵 Tocando agora",
            description=f"**[{track.title}]({track.webpage_url})**",
            color=EMBED_COLOR,
        )
        embed.add_field(name="Duração", value=track.duration_str)
        embed.add_field(name="Pedido por", value=track.requester_name)
        if player.queue:
            embed.add_field(name="A seguir", value=player.queue[0].title, inline=False)
        return embed

    # --------------------------------------------------------------- comandos ---
    @commands.command(name="nikoplay", aliases=["nplay", "np"])
    async def nikoplay(self, ctx: commands.Context, *, query: str):
        """Toca um link do YouTube ou busca pelo titulo."""
        player = self.get_player(ctx)
        await self.ensure_voice(ctx, player)

        async with ctx.typing():
            tracks = await ytdl.search_or_url(query, ctx.author)

        if not tracks:
            await ctx.send("❌ Não encontrei nada pra esse link/busca.")
            return

        for track in tracks:
            player.enqueue(track)

        if len(tracks) == 1:
            await ctx.send(f"➕ Na fila: **{tracks[0].title}**")
        else:
            await ctx.send(f"➕ Adicionadas **{len(tracks)}** faixas da playlist à fila.")

    @commands.command(name="nikoqueue", aliases=["nikofila", "nqueue", "fila"])
    async def nikoqueue(self, ctx: commands.Context):
        """Mostra a musica atual e as proximas da fila."""
        player = self.players.get(ctx.guild.id)
        if not player or (not player.current and not player.queue):
            await ctx.send("📭 A fila está vazia.")
            return

        lines: list[str] = []
        if player.current:
            lines.append(
                f"▶️ **Tocando:** {player.current.title} `({player.current.duration_str})`"
            )

        upcoming = player.upcoming(limit=20)
        if upcoming:
            lines.append("\n**Próximas:**")
            for i, track in enumerate(upcoming, 1):
                lines.append(
                    f"`{i}.` {track.title} `({track.duration_str})` — {track.requester_name}"
                )

        remaining = len(player.queue) - len(upcoming)
        if remaining > 0:
            lines.append(f"\n…e mais **{remaining}** na fila.")

        embed = discord.Embed(
            title="🎶 Fila", description="\n".join(lines), color=EMBED_COLOR
        )
        embed.set_footer(text="Use !nikoremove <nº> pra tirar uma faixa da fila.")
        await ctx.send(embed=embed)

    @commands.command(name="nikonp", aliases=["nikotocando", "nnp"])
    async def nikonp(self, ctx: commands.Context):
        """Mostra o que esta tocando agora."""
        player = self.players.get(ctx.guild.id)
        if not player or not player.current:
            await ctx.send("Nada tocando agora.")
            return
        await ctx.send(embed=self.build_now_playing_embed(player.current, player))

    @commands.command(name="nikoskip", aliases=["nikopular", "nskip", "skip"])
    async def nikoskip(self, ctx: commands.Context):
        """Pula a musica atual (so se houver proxima na fila)."""
        player = self.players.get(ctx.guild.id)
        status = player.skip() if player else "nothing_playing"
        if status == "skipped":
            await ctx.send("⏭️ Pulando.")
        elif status == "empty_queue":
            await ctx.send(
                "🚫 Não há próxima música na fila — a atual continua tocando. "
                "(use `!nikostop` pra parar de vez)"
            )
        else:
            await ctx.send("Não tem nada tocando pra pular.")

    @commands.command(name="nikoremove", aliases=["nremove", "remover"])
    async def nikoremove(self, ctx: commands.Context, index: int):
        """Remove uma faixa especifica da fila pelo numero (veja em !nikoqueue)."""
        player = self.players.get(ctx.guild.id)
        if not player or not player.queue:
            await ctx.send("A fila está vazia.")
            return
        track = player.remove(index)
        if track is None:
            await ctx.send(
                f"Número inválido. Use `!nikoqueue` pra ver (1 a {len(player.queue)})."
            )
            return
        await ctx.send(f"🗑️ Removido da fila: **{track.title}**")

    @commands.command(name="nikopause", aliases=["npause"])
    async def nikopause(self, ctx: commands.Context):
        """Pausa a reproducao."""
        player = self.players.get(ctx.guild.id)
        if player and player.pause():
            await ctx.send("⏸️ Pausado.")
        else:
            await ctx.send("Nada tocando pra pausar.")

    @commands.command(name="nikoresume", aliases=["nresume"])
    async def nikoresume(self, ctx: commands.Context):
        """Retoma a reproducao."""
        player = self.players.get(ctx.guild.id)
        if player and player.resume():
            await ctx.send("▶️ Retomado.")
        else:
            await ctx.send("Nada pausado pra retomar.")

    @commands.command(name="nikostop", aliases=["nikoparar", "nstop"])
    async def nikostop(self, ctx: commands.Context):
        """Para tudo e limpa a fila (o bot continua no canal)."""
        player = self.players.get(ctx.guild.id)
        if player:
            await player.stop()
        await ctx.send("⏹️ Parado e fila limpa.")

    @commands.command(name="nikoleave", aliases=["nikosair", "nleave"])
    async def nikoleave(self, ctx: commands.Context):
        """Desconecta o bot do canal de voz."""
        player = self.players.get(ctx.guild.id)
        if player:
            await player.destroy()
        self.remove_player(ctx.guild.id)
        await ctx.send("👋 Saí do canal de voz.")

    @commands.command(name="nikohelp", aliases=["nikoajuda", "nhelp"])
    async def nikohelp(self, ctx: commands.Context):
        """Lista todos os comandos e o que cada um faz."""
        p = ctx.prefix
        embed = discord.Embed(
            title="🤖 Comandos do niko",
            description="Bot de música — toca do YouTube por link ou por busca.",
            color=EMBED_COLOR,
        )
        embed.add_field(
            name="▶️ Tocar",
            value=(
                f"`{p}nikoplay <link ou busca>` — entra no seu canal de voz e toca; "
                "aceita **link de vídeo**, **link de playlist** ou **texto** "
                f"pra buscar no YouTube _(atalhos: `{p}nplay`, `{p}np`)_\n"
                f"`{p}nikopause` — pausa a música\n"
                f"`{p}nikoresume` — retoma a música\n"
                f"`{p}nikoskip` — pula pra próxima _(só se houver próxima na fila)_ "
                f"_(atalho: `{p}nikopular`)_\n"
                f"`{p}nikostop` — para tudo e limpa a fila (continua no canal) "
                f"_(atalho: `{p}nikoparar`)_\n"
                f"`{p}nikoleave` — desconecta do canal de voz "
                f"_(atalho: `{p}nikosair`)_"
            ),
            inline=False,
        )
        embed.add_field(
            name="🎶 Fila",
            value=(
                f"`{p}nikoqueue` — mostra a música atual e as próximas numeradas "
                f"_(atalho: `{p}nikofila`)_\n"
                f"`{p}nikonp` — mostra só o que está tocando agora "
                f"_(atalho: `{p}nikotocando`)_\n"
                f"`{p}nikoremove <nº>` — remove uma faixa específica da fila pelo "
                f"número (veja os números no `{p}nikoqueue`)"
            ),
            inline=False,
        )
        embed.add_field(
            name="🎛️ Botões (no card de “Tocando agora”)",
            value="⏯️ pausar/retomar · ⏭️ pular · ⏹️ parar",
            inline=False,
        )
        embed.set_footer(text=f"Dica: entre num canal de voz antes de usar {p}nikoplay.")
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Music(bot))

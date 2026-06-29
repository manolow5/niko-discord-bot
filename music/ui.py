"""Botoes interativos anexados ao embed de 'tocando agora'."""

from __future__ import annotations

import discord


class PlayerControls(discord.ui.View):
    """View com controles de pausar/retomar, pular e parar.

    Os callbacks delegam para o GuildPlayer (duck typing — evita import circular).
    """

    def __init__(self, player):
        super().__init__(timeout=None)
        self.player = player

    @discord.ui.button(emoji="⏯️", style=discord.ButtonStyle.secondary)
    async def toggle(self, interaction: discord.Interaction, button: discord.ui.Button):
        voice = self.player.voice
        if voice and voice.is_paused():
            self.player.resume()
            await interaction.response.send_message("▶️ Retomado.", ephemeral=True)
        elif voice and voice.is_playing():
            self.player.pause()
            await interaction.response.send_message("⏸️ Pausado.", ephemeral=True)
        else:
            await interaction.response.send_message("Nada tocando agora.", ephemeral=True)

    @discord.ui.button(emoji="⏭️", style=discord.ButtonStyle.secondary)
    async def skip(self, interaction: discord.Interaction, button: discord.ui.Button):
        status = self.player.skip()
        if status == "skipped":
            await interaction.response.send_message("⏭️ Pulando.", ephemeral=True)
        elif status == "empty_queue":
            await interaction.response.send_message(
                "🚫 Não há próxima música na fila — a atual continua tocando.",
                ephemeral=True,
            )
        else:
            await interaction.response.send_message("Nada tocando pra pular.", ephemeral=True)

    @discord.ui.button(emoji="⏹️", style=discord.ButtonStyle.danger)
    async def stop(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.player.stop()
        await interaction.response.send_message("⏹️ Parado e fila limpa.", ephemeral=True)

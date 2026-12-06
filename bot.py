"""Session Recap Discord bot.

Usage in Discord:  /recap channel:#session-log
Reads the whole channel, asks Gemini for a storybook recap + TLDR, and posts it in a new thread
(in 2500-character blocks).
"""
from __future__ import annotations

import logging
import os

import discord
from discord import app_commands
from dotenv import load_dotenv

from recap.ai import GeminiClient, GeminiError
from recap.transcript import format_transcript, split_text

log = logging.getLogger("recap")


class RecapBot(discord.Client):
    def __init__(self, gemini: GeminiClient, block_size: int):
        intents = discord.Intents.default()
        intents.message_content = True  # must also be enabled in the Developer Portal
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self.gemini = gemini
        self.block_size = block_size

    async def setup_hook(self):
        self.tree.add_command(self._recap_command())
        await self.tree.sync()

    def _recap_command(self):
        @app_commands.command(name="recap", description="Write a storybook recap + TLDR of a session-log channel")
        @app_commands.describe(channel="The channel containing the session transcript")
        @app_commands.checks.has_permissions(manage_messages=True)
        async def recap(interaction: discord.Interaction, channel: discord.TextChannel):
            await interaction.response.defer(thinking=True)
            me = channel.guild.me
            perms = channel.permissions_for(me)
            if not (perms.read_message_history and perms.view_channel):
                await interaction.followup.send(f"I can't read the history of {channel.mention}.")
                return
            messages = [m async for m in channel.history(limit=None, oldest_first=True)]
            transcript = format_transcript(messages)
            if not transcript:
                await interaction.followup.send("That channel has no text messages to recap.")
                return
            try:
                story = await self.gemini.recap(transcript)
            except GeminiError as e:
                log.exception("recap failed")
                await interaction.followup.send(f"The storyteller tripped: {e}")
                return
            blocks = split_text(story, self.block_size)
            try:
                thread = await interaction.channel.create_thread(
                    name=f"Recap: {channel.name}"[:100],
                    type=discord.ChannelType.public_thread,
                )
            except (discord.Forbidden, discord.HTTPException, AttributeError):
                thread = None  # fall back to replying in place
            target = thread or interaction.channel
            for i, block in enumerate(blocks, 1):
                embed = discord.Embed(description=block, colour=discord.Colour.gold())
                if len(blocks) > 1:
                    embed.set_footer(text=f"Part {i}/{len(blocks)}")
                await target.send(embed=embed)
            where = thread.mention if thread else "this channel"
            await interaction.followup.send(f"Recap of {channel.mention} is ready in {where}!")

        return recap


def main():
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    token = os.environ.get("DISCORD_TOKEN")
    key = os.environ.get("GEMINI_API_KEY")
    if not token or not key:
        raise SystemExit("Set DISCORD_TOKEN and GEMINI_API_KEY in .env (see .env.example).")
    gemini = GeminiClient(key, os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"))
    RecapBot(gemini, int(os.environ.get("BLOCK_SIZE", "2500"))).run(token)


if __name__ == "__main__":
    main()

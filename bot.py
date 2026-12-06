"""Session Recap Discord bot.

Usage in Discord:  /recap channel:#session-log
Reads the whole channel, asks Gemini for a storybook recap + TLDR, and posts it in a new thread
(in parts of up to 2000 words).
"""
from __future__ import annotations

import logging
import os

import discord
from discord import app_commands
from dotenv import load_dotenv

from recap.ai import GeminiClient, GeminiError
from recap.transcript import format_transcript, split_text, split_words

log = logging.getLogger("recap")
EMBED_LIMIT = 4000  # Discord embed description max is 4096


class RecapBot(discord.Client):
    def __init__(self, gemini: GeminiClient, block_words: int):
        intents = discord.Intents.default()
        intents.message_content = True  # must also be enabled in the Developer Portal
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self.gemini = gemini
        self.block_words = block_words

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
            parts = split_words(story, self.block_words)
            try:
                thread = await interaction.channel.create_thread(
                    name=f"Recap: {channel.name}"[:100],
                    type=discord.ChannelType.public_thread,
                )
            except (discord.Forbidden, discord.HTTPException, AttributeError):
                thread = None  # fall back to replying in place
            target = thread or interaction.channel
            for i, part in enumerate(parts, 1):
                if len(parts) > 1:
                    await target.send(f"**Part {i} of {len(parts)}**")
                # Discord embeds hold at most 4096 chars, so one 2000-word part spans several embeds.
                for chunk in split_text(part, EMBED_LIMIT):
                    await target.send(embed=discord.Embed(description=chunk, colour=discord.Colour.gold()))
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
    RecapBot(gemini, int(os.environ.get("BLOCK_WORDS", "2000"))).run(token)


if __name__ == "__main__":
    main()

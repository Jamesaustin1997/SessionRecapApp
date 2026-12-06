"""Session Recap Discord bot.

Usage in Discord:  /recap channel:#session-log
Reads the whole channel, asks Gemini for a storybook recap + TLDR, and posts it in a new thread
(in parts of up to 2000 words).
"""
from __future__ import annotations

import logging
import os
from typing import Union

import discord
from discord import app_commands
from dotenv import load_dotenv

import httpx

from recap.ai import GeminiClient, GeminiError
from recap.arcane import ArcaneError, Campaign, load_base_url, load_campaigns, post_session_note
from recap.transcript import format_transcript, split_text, split_words

log = logging.getLogger("recap")
EMBED_LIMIT = 4000  # Discord embed description max is 4096


class RecapBot(discord.Client):
    def __init__(self, gemini: GeminiClient, block_words: int, campaigns: dict[str, Campaign] | None = None, arcane_url: str = ""):
        intents = discord.Intents.default()
        intents.message_content = True  # must also be enabled in the Developer Portal
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self.gemini = gemini
        self.block_words = block_words
        self.campaigns = campaigns or {}
        self.arcane_url = arcane_url
        self.http = httpx.AsyncClient(timeout=60)

    async def setup_hook(self):
        self.tree.on_error = self._on_error
        self.tree.add_command(self._recap_command())
        await self.tree.sync()

    async def _on_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        log.error("command error", exc_info=error)
        if isinstance(error, app_commands.MissingPermissions):
            msg = "You need the Manage Messages permission to use /recap."
        elif isinstance(error, app_commands.TransformerError):
            msg = "I can't read that channel. Pick a text channel, thread or forum post."
        else:
            msg = f"Something went wrong: {type(error.__cause__ or error).__name__}. Check the bot logs."
        if interaction.response.is_done():
            await interaction.followup.send(msg)
        else:
            await interaction.response.send_message(msg, ephemeral=True)

    def _recap_command(self):
        @app_commands.command(name="recap", description="Write a storybook recap + TLDR of a session-log channel")
        @app_commands.describe(
            channel="The channel containing the session transcript",
            campaign="Also save the recap + transcript as session notes in this Arcane Nebula campaign",
            title="Title for the Arcane Nebula notes (default: the channel name)",
        )
        @app_commands.checks.has_permissions(manage_messages=True)
        async def recap(
            interaction: discord.Interaction,
            channel: Union[discord.TextChannel, discord.Thread, discord.VoiceChannel],
            campaign: str | None = None,
            title: str | None = None,
        ):
            await interaction.response.defer(thinking=True)
            chosen = self.campaigns.get(campaign) if campaign else None
            if campaign and not chosen:
                await interaction.followup.send(f"I don't know a campaign called {campaign!r}.")
                return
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
            msg = f"Recap of {channel.mention} is ready in {where}!"
            if chosen:
                first = next((m for m in messages if (m.content or "").strip()), messages[0])
                try:
                    titles = await post_session_note(
                        self.http, self.arcane_url, chosen, (title or channel.name)[:200],
                        story, transcript, first.created_at.strftime("%Y-%m-%d"),
                    )
                    msg += f"\nSaved {len(titles)} session note(s) to Arcane Nebula ({chosen.name})."
                except (ArcaneError, httpx.HTTPError) as e:
                    log.exception("arcane export failed")
                    msg += f"\nCouldn't save to Arcane Nebula: {e}"
            await interaction.followup.send(msg)

        @recap.autocomplete("campaign")
        async def campaign_choices(interaction: discord.Interaction, current: str):
            return [
                app_commands.Choice(name=n, value=n)
                for n in self.campaigns
                if current.lower() in n.lower()
            ][:25]

        return recap


def main():
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    token = os.environ.get("DISCORD_TOKEN")
    key = os.environ.get("GEMINI_API_KEY")
    if not token or not key:
        raise SystemExit("Set DISCORD_TOKEN and GEMINI_API_KEY in .env (see .env.example).")
    gemini = GeminiClient(key, os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"))
    campaigns_file = os.environ.get("CAMPAIGNS_FILE", "campaigns.json")
    campaigns = load_campaigns(campaigns_file)
    arcane_url = load_base_url(campaigns_file) if campaigns else ""
    RecapBot(gemini, int(os.environ.get("BLOCK_WORDS", "2000")), campaigns, arcane_url).run(token)


if __name__ == "__main__":
    main()

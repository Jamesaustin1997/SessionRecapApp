# SessionRecapApp
Grabs the text transcript of a TTRPG session from a Discord channel, asks an AI (Google Gemini free tier)
to retell it as a storybook, ends with a short TLDR, and posts it in a new thread in parts of up to 2000 words.

Runs as a self-hosted Discord bot (no Windows UI needed; kids just type a slash command).

## Setup
1. **Discord bot**: https://discord.com/developers/applications -> New Application -> Bot.
   - Enable **Message Content Intent** (Privileged Gateway Intents).
   - Copy the bot token.
   - Invite it: OAuth2 -> URL Generator -> scopes `bot` + `applications.commands`; permissions
     View Channels, Read Message History, Send Messages, Create Public Threads, Send Messages in Threads, Embed Links.
2. **Gemini key** (free): https://aistudio.google.com/apikey
3. Install and run (Python 3.10+; works on Windows, Linux, macOS):
   ```
   python -m venv .venv
   .venv\Scripts\activate        # Windows  (Linux/macOS: source .venv/bin/activate)
   pip install -r requirements.txt
   copy .env.example .env         # then fill in DISCORD_TOKEN and GEMINI_API_KEY
   python bot.py
   ```

## Docker
```
git clone https://github.com/Jamesaustin1997/SessionRecapApp.git
cd SessionRecapApp
cp .env.example .env        # then edit .env: set DISCORD_TOKEN and GEMINI_API_KEY
docker compose up -d --build
docker compose logs -f      # watch it start; Ctrl+C to stop watching
```
Update later: `git pull && docker compose up -d --build`. Stop: `docker compose down`.

## Use
In any channel the bot can see, type `/recap channel:#your-session-log`
(needs the Manage Messages permission). The bot reads the whole channel (each line is `Speaker: message`),
writes the recap, and posts it in a new thread, with a TLDR at the end.

Very long sessions are handled by summarising in pieces first, then writing the final story.

## Tests
```
pip install -r requirements-dev.txt
pytest
```

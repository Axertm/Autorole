# Discord Word-to-Role Bot

A single-file Discord bot that watches members' custom status text and
profile bio, and automatically grants a role when a configured trigger
word appears in either one. The role is removed again as soon as none of
its trigger words are present anymore.

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. In the [Discord Developer Portal](https://discord.com/developers/applications),
   for your bot application enable:
   - **SERVER MEMBERS INTENT**
   - **PRESENCE INTENT**

3. Edit `config.json` and set your bot token:
   ```json
   {
     "discord_bot_token": "your-token-here",
     "bio_check_interval_minutes": 5
   }
   ```
   `bio_check_interval_minutes` controls how often bios are re-checked
   (see "Bio caveat" below).

   Both values can also be supplied via the `DISCORD_BOT_TOKEN` /
   `BIO_CHECK_INTERVAL_MINUTES` environment variables, which take
   priority over `config.json` if set. **Never commit a real token to
   version control** — keep `config.json` local once you've filled it in.

4. Invite the bot with the `applications.commands` and `bot` scopes and
   grant it the **Manage Roles** permission. Make sure the bot's own role
   is positioned **above** any role it needs to assign in the server's
   role list, otherwise Discord will refuse the role assignment.

5. Run the bot:
   ```bash
   python bot.py
   ```

## Slash Commands

| Command | Description |
| --- | --- |
| `/add_word word role` | Add a trigger word that grants a role |
| `/remove_word word` | Remove a trigger word |
| `/list_words` | List all configured word → role triggers |
| `/clear_words` | Remove all triggers configured for this server |
| `/check_member [member]` | Re-check a member's status/bio right now |
| `/check_all` | Re-check every member in the server right now |

All matching is case-insensitive and matches the word as a substring of
the member's custom status text and/or profile bio. Roles are only
added/removed by the bot for roles that are actually registered as
triggers, so manually assigned roles are never touched. `/add_word`,
`/remove_word`, `/clear_words`, and `/check_all` require the **Manage
Roles** permission.

## Bio caveat

Discord's official bot API doesn't send an event when a user edits their
profile bio, and doesn't expose it through normal Member/User objects.
This bot fetches the bio through the same (undocumented) profile endpoint
Discord's own client uses. Because there's no push event for it, bios are
only re-checked periodically (every `BIO_CHECK_INTERVAL_MINUTES`) and
whenever `/check_member` or `/check_all` is run — not instantly like the
status text. Since this endpoint is undocumented, it could change or be
rate-limited by Discord without notice; the bot fails gracefully (simply
ignores the bio) if it stops working.

## Data

Trigger configuration is stored per server in `triggers.json`, created
next to `bot.py` on first use.

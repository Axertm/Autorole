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
| `/verify` | Instantly re-check **your own** status/bio and get the role right away |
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
profile bio, and doesn't expose it through normal Member/User objects — no
bot can be pushed a bio change instantly and automatically, that's a
platform limitation, not something this bot can work around. This bot
fetches the bio through the same (undocumented) profile endpoint Discord's
own client uses (including the per-server bio, if the member set one), and
reacts like this:

- **Status text changes** — detected and applied instantly via a real
  gateway event.
- **Bio changes** — applied instantly the moment the member runs
  `/verify` (or an admin runs `/check_member`/`/check_all`). Tell members
  to run `/verify` right after editing their bio to get the role
  immediately.
- **Passive fallback** — every `BIO_CHECK_INTERVAL_MINUTES`, all members
  are automatically re-checked even if nobody runs a command.

Since this endpoint is undocumented, it could change or be rate-limited by
Discord without notice; failures are logged to the console and the bot
simply skips the bio for that check rather than crashing.

## Data

Trigger configuration is stored per server in `triggers.json`, created
next to `bot.py` on first use.

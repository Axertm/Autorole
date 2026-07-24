#!/usr/bin/env python3
"""
Discord Word-to-Role Bot
=========================

A single-file Discord bot that watches members' custom status text and
automatically grants a role when a configured trigger word appears in it.

Setup
-----
1. Install dependency:
       pip install -U discord.py

2. In the Discord Developer Portal, for your bot application enable:
       - SERVER MEMBERS INTENT
       - PRESENCE INTENT

3. Set your bot token as an environment variable before running:
       export DISCORD_BOT_TOKEN="your-token-here"

4. Invite the bot with the "applications.commands" and "bot" scopes and
   grant it the "Manage Roles" permission. Make sure the bot's own role
   is positioned ABOVE any role it needs to assign in the server's role
   list, otherwise Discord will refuse the role assignment.

5. Run the bot:
       python bot.py

Slash Commands
---------------
    /add_word word role      Add a trigger word that grants a role
    /remove_word word        Remove a trigger word
    /list_words              List all configured word -> role triggers
    /clear_words              Remove all triggers configured for this server
    /check_member [member]    Re-check a member's status right now
    /check_all                Re-check every member in the server right now

All matching is case-insensitive and matches the word as a substring of
the member's custom status text. Roles are only added/removed by the bot
for roles that are actually registered as triggers, so manually assigned
roles are never touched.
"""

import json
import os
import re
from pathlib import Path
from typing import Dict, Optional

import discord
from discord import app_commands
from discord.ext import commands

DATA_FILE = Path(__file__).with_name("triggers.json")


def load_data() -> Dict[str, Dict[str, int]]:
    if DATA_FILE.exists():
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_data(data: Dict[str, Dict[str, int]]) -> None:
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


class WordRoleBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        intents.presences = True
        super().__init__(command_prefix="!", intents=intents)
        self.triggers: Dict[str, Dict[str, int]] = load_data()

    async def setup_hook(self) -> None:
        await self.tree.sync()

    def guild_triggers(self, guild_id: int) -> Dict[str, int]:
        return self.triggers.setdefault(str(guild_id), {})

    def get_custom_status_text(self, member: discord.Member) -> str:
        for activity in member.activities:
            if isinstance(activity, discord.CustomActivity) and activity.name:
                return activity.name.lower()
        return ""

    def matched_role_ids(self, guild_id: int, status_text: str) -> set:
        matched = set()
        for word, role_id in self.guild_triggers(guild_id).items():
            if word in status_text:
                matched.add(role_id)
        return matched

    async def sync_member_roles(self, member: discord.Member) -> None:
        if member.bot:
            return

        guild_triggers = self.guild_triggers(member.guild.id)
        if not guild_triggers:
            return

        managed_role_ids = set(guild_triggers.values())
        status_text = self.get_custom_status_text(member)
        desired = self.matched_role_ids(member.guild.id, status_text)
        current_managed = {role.id for role in member.roles if role.id in managed_role_ids}

        to_add_ids = desired - current_managed
        to_remove_ids = current_managed - desired

        to_add = [member.guild.get_role(rid) for rid in to_add_ids]
        to_add = [r for r in to_add if r is not None]
        to_remove = [member.guild.get_role(rid) for rid in to_remove_ids]
        to_remove = [r for r in to_remove if r is not None]

        try:
            if to_add:
                await member.add_roles(*to_add, reason="Word-role trigger matched status")
            if to_remove:
                await member.remove_roles(*to_remove, reason="Word-role trigger no longer matches status")
        except discord.Forbidden:
            pass


bot = WordRoleBot()


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} (ID: {bot.user.id})")
    for guild in bot.guilds:
        if str(guild.id) not in bot.triggers:
            continue
        for member in guild.members:
            await bot.sync_member_roles(member)


@bot.event
async def on_presence_update(before: discord.Member, after: discord.Member):
    await bot.sync_member_roles(after)


@bot.tree.command(name="add_word", description="Add a word that grants a role when found in a member's status")
@app_commands.describe(word="The word to look for in the status (case-insensitive)", role="The role to grant when the word is found")
@app_commands.checks.has_permissions(manage_roles=True)
async def add_word(interaction: discord.Interaction, word: str, role: discord.Role):
    if interaction.guild is None:
        await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)
        return

    if role >= interaction.guild.me.top_role:
        await interaction.response.send_message(
            f"I can't assign {role.mention} because it is higher than or equal to my own top role. "
            "Please move my role above it in Server Settings.",
            ephemeral=True,
        )
        return

    normalized_word = word.strip().lower()
    if not normalized_word:
        await interaction.response.send_message("The word cannot be empty.", ephemeral=True)
        return

    triggers = bot.guild_triggers(interaction.guild.id)
    triggers[normalized_word] = role.id
    save_data(bot.triggers)

    await interaction.response.send_message(
        f"Added trigger: status containing **{normalized_word}** will now grant {role.mention}.",
        ephemeral=True,
    )


@bot.tree.command(name="remove_word", description="Remove a configured trigger word")
@app_commands.describe(word="The trigger word to remove")
@app_commands.checks.has_permissions(manage_roles=True)
async def remove_word(interaction: discord.Interaction, word: str):
    if interaction.guild is None:
        await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)
        return

    normalized_word = word.strip().lower()
    triggers = bot.guild_triggers(interaction.guild.id)

    if normalized_word not in triggers:
        await interaction.response.send_message(f"No trigger found for **{normalized_word}**.", ephemeral=True)
        return

    del triggers[normalized_word]
    save_data(bot.triggers)
    await interaction.response.send_message(f"Removed trigger for **{normalized_word}**.", ephemeral=True)


@bot.tree.command(name="list_words", description="List all configured word -> role triggers for this server")
async def list_words(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)
        return

    triggers = bot.guild_triggers(interaction.guild.id)
    if not triggers:
        await interaction.response.send_message("No triggers configured yet. Use /add_word to add one.", ephemeral=True)
        return

    lines = []
    for word, role_id in triggers.items():
        role = interaction.guild.get_role(role_id)
        role_display = role.mention if role else f"(deleted role {role_id})"
        lines.append(f"**{word}** -> {role_display}")

    await interaction.response.send_message("\n".join(lines), ephemeral=True)


@bot.tree.command(name="clear_words", description="Remove all configured triggers for this server")
@app_commands.checks.has_permissions(manage_roles=True)
async def clear_words(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)
        return

    bot.triggers[str(interaction.guild.id)] = {}
    save_data(bot.triggers)
    await interaction.response.send_message("All triggers for this server have been removed.", ephemeral=True)


@bot.tree.command(name="check_member", description="Re-check a member's status against the triggers right now")
@app_commands.describe(member="The member to check (defaults to yourself)")
async def check_member(interaction: discord.Interaction, member: Optional[discord.Member] = None):
    if interaction.guild is None:
        await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)
        return

    target = member or interaction.guild.get_member(interaction.user.id)
    if target is None:
        await interaction.response.send_message("Could not find that member.", ephemeral=True)
        return

    await bot.sync_member_roles(target)
    await interaction.response.send_message(f"Checked status for {target.mention} and updated roles if needed.", ephemeral=True)


@bot.tree.command(name="check_all", description="Re-check every member's status against the triggers right now")
@app_commands.checks.has_permissions(manage_roles=True)
async def check_all(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)
    count = 0
    for member in interaction.guild.members:
        await bot.sync_member_roles(member)
        count += 1

    await interaction.followup.send(f"Checked {count} members and updated roles if needed.", ephemeral=True)


@add_word.error
@remove_word.error
@clear_words.error
@check_all.error
async def permission_error_handler(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        await interaction.response.send_message("You need the **Manage Roles** permission to use this command.", ephemeral=True)
    else:
        raise error


if __name__ == "__main__":
    token = os.environ.get("DISCORD_BOT_TOKEN")
    if not token:
        raise SystemExit("Please set the DISCORD_BOT_TOKEN environment variable before running the bot.")
    bot.run(token)

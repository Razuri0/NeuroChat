"""Trap channel: whoever posts there gets banned. Meant for hacked accounts that spam scam links everywhere."""
import asyncio
from datetime import timedelta

import discord
from discord.ext import commands

from utils.config import OWNER_ID
from utils.store import Store
from utils.warning_image import draw_warning

DELETE_SECONDS = 24 * 60 * 60
DEFAULT_NAME = "chat-2"
LOG_NAME = "security-log"
NO_PINGS = discord.AllowedMentions.none()

DM_TEXT = (
    "Hi! Dein Account hat gerade in **{guild}** in einem gesperrten Kanal gepostet und wurde deshalb automatisch gebannt. "
    "Meistens heißt das, dass der Account **gehackt** wurde.\n"
    "1. Passwort ändern (das loggt alle Geräte aus)\n2. 2FA aktivieren\n3. Unbekannte Apps unter *Autorisierte Apps* entfernen\n"
    "Danach melde dich bei einem Admin, dann wirst du entbannt.\n\n"
    "Your account just posted in a restricted channel in **{guild}** and was banned automatically. "
    "This usually means the account was **hacked**. Change your password, turn on 2FA, remove unknown authorized apps, "
    "then contact an admin to get unbanned."
)


def is_staff(member) -> bool:
    if member.id == OWNER_ID:
        return True
    perms = getattr(member, "guild_permissions", None)
    return bool(perms and (perms.administrator or perms.manage_guild or perms.ban_members))


def is_admin():
    async def check(ctx):
        return ctx.guild is not None and (ctx.author.id == OWNER_ID or ctx.author.guild_permissions.administrator)
    return commands.check(check)


class UnbanButton(discord.ui.DynamicItem[discord.ui.Button], template=r"unban:(?P<guild>\d+):(?P<user>\d+)"):
    """Keeps working after restarts because everything it needs is in its custom_id."""

    def __init__(self, guild_id: int, user_id: int):
        super().__init__(discord.ui.Button(
            label="Unban", emoji="🔓", style=discord.ButtonStyle.success, custom_id=f"unban:{guild_id}:{user_id}"))
        self.guild_id, self.user_id = guild_id, user_id

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(int(match["guild"]), int(match["user"]))

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.client.get_guild(self.guild_id)
        member = guild and guild.get_member(interaction.user.id)
        if not member or not is_staff(member):
            await interaction.response.send_message("Das dürfen nur Admins.", ephemeral=True)
            return
        await interaction.response.defer()
        try:
            await guild.unban(discord.Object(self.user_id), reason=f"Unban button, pressed by {member}")
            result = f"🔓 Entbannt von {member.mention}. Zum Zurückkommen braucht die Person einen neuen Invite."
        except discord.NotFound:
            result = "Ist nicht (mehr) gebannt."
        except discord.HTTPException as error:
            await interaction.followup.send(f"Unban fehlgeschlagen: {error}", ephemeral=True)
            return
        await interaction.message.edit(view=None)
        await interaction.followup.send(result, allowed_mentions=NO_PINGS)


def unban_view(guild_id, user_id):
    view = discord.ui.View(timeout=None)
    view.add_item(UnbanButton(guild_id, user_id))
    return view


class Honeypot(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.store = Store("honeypot")  # guild id -> {channel, log, banner}
        self.handling = set()

    async def cog_load(self):
        self.bot.add_dynamic_items(UnbanButton)

    def config(self, guild) -> dict:
        return self.store.data.get(str(guild.id), {}) if guild else {}

    def is_trap(self, channel) -> bool:
        guild = getattr(channel, "guild", None)
        trap = self.config(guild).get("channel")
        return trap is not None and trap in (channel.id, getattr(channel, "parent_id", None))

    def is_log(self, channel) -> bool:
        return self.config(getattr(channel, "guild", None)).get("log") == channel.id

    @staticmethod
    def unbannable(guild) -> list:
        return [m for m in guild.members if not m.bot and not is_staff(m) and m.top_role >= guild.me.top_role]

    # ---- the trap itself ----

    @commands.Cog.listener()
    async def on_message(self, message):
        if not self.is_trap(message.channel) or message.author.bot or message.webhook_id:
            return
        if message.type not in (discord.MessageType.default, discord.MessageType.reply):
            return
        guild, user = message.guild, message.author
        if is_staff(user):
            await self.try_delete(message)
            await self.report(guild, discord.Embed(
                title="🧪 Staff im Trap-Kanal", colour=discord.Colour.blurple(),
                description=f"{user.mention} hat dort gepostet. Nachricht gelöscht, **kein Bann**. Bei allen anderen hätte es gebannt."))
            return
        key = (guild.id, user.id)
        if key in self.handling:  # spam bots send several messages at once
            return
        self.handling.add(key)
        try:
            await self.punish(message)
        finally:
            self.handling.discard(key)

    async def punish(self, message):
        guild, user = message.guild, message.author
        bannable = user.top_role < guild.me.top_role if isinstance(user, discord.Member) else True
        if bannable:
            try:  # must happen before the ban, afterwards there is no shared server
                await asyncio.wait_for(user.send(DM_TEXT.format(guild=guild.name)), timeout=3)
                informed = "ja"
            except (discord.HTTPException, asyncio.TimeoutError):
                informed = "nein (DMs zu)"
        else:
            informed = "nein"

        error = None
        try:
            await guild.ban(user, reason="Posted in the trap channel (probably hacked)", delete_message_seconds=DELETE_SECONDS)
        except discord.HTTPException as exc:
            error = exc

        files = "\n".join(a.filename for a in message.attachments)
        # Code block and broken-up links, so nobody clicks the scam from the log
        content = (message.content or "(kein Text)").replace("`", "'").replace("://", "[:]//")[:900]
        embed = discord.Embed(timestamp=discord.utils.utcnow())
        embed.add_field(name="User", value=f"{user.mention}\n{user} (`{user.id}`)")
        embed.add_field(name="Per DM informiert", value=informed)
        embed.add_field(name="Nachricht", value=f"```{content}```", inline=False)
        if files:
            embed.add_field(name="Anhänge", value=f"```{files[:900]}```", inline=False)

        if error is None:
            embed.title, embed.colour = "🔨 Gehackter Account gebannt", discord.Colour.red()
            embed.description = "Hat im Trap-Kanal gepostet. Nachrichten der letzten 24h wurden gelöscht."
            await self.report(guild, embed, unban_view(guild.id, user.id))
        else:
            deleted = await self.delete_recent(guild, user)
            embed.title, embed.colour = "🚨 BANN FEHLGESCHLAGEN, bitte sofort handeln", discord.Colour.orange()
            embed.description = (f"Der Account ist **noch auf dem Server**. {deleted} Nachrichten der letzten 24h gelöscht.\n"
                                 f"Grund: {error}\nFalls die Rolle zu hoch ist: Bot-Rolle in den Servereinstellungen nach oben ziehen.")
            await self.report(guild, embed)

    @staticmethod
    async def try_delete(message):
        try:
            await message.delete()
        except discord.HTTPException:
            pass

    @staticmethod
    async def delete_recent(guild, user) -> int:
        after = discord.utils.utcnow() - timedelta(seconds=DELETE_SECONDS)

        async def clean(channel):
            try:
                return len(await channel.purge(limit=200, check=lambda m: m.author.id == user.id, after=after, oldest_first=False))
            except discord.HTTPException:
                return 0
        return sum(await asyncio.gather(*(clean(c) for c in [*guild.text_channels, *guild.voice_channels, *guild.threads])))

    async def report(self, guild, embed, view=None):
        """Post to the log channel and DM everyone who can ban or manage the server."""
        extra = {"view": view} if view else {}
        targets = [m for m in guild.members if not m.bot and is_staff(m)]
        log = guild.get_channel(self.config(guild).get("log") or 0)
        if log:
            targets.append(log)
        for target in targets:
            try:
                await target.send(embed=embed, allowed_mentions=NO_PINGS, **extra)
            except discord.HTTPException as error:
                print(f"Trap report to {target} failed: {error}")

    # ---- setup ----

    @commands.group(name="trap", invoke_without_command=True)
    @is_admin()
    async def trap(self, ctx):
        await ctx.reply(f"`{ctx.prefix}trap setup [name]`, `{ctx.prefix}trap status`, `{ctx.prefix}trap off`")

    @trap.command(name="setup")
    @is_admin()
    async def trap_setup(self, ctx, *, name: str = DEFAULT_NAME):
        guild = ctx.guild
        if not guild.me.guild_permissions.administrator:
            await ctx.reply(f"Mir fehlt auf **{guild.name}** das Recht **Administrator**. "
                            "Gib es meiner Rolle in den Servereinstellungen und versuch es nochmal.")
            return
        await self.try_delete(ctx.message)
        config = dict(self.config(guild))
        if guild.get_channel(config.get("channel") or 0):
            await self.answer(ctx, "Es gibt schon einen Trap-Kanal. Erst `trap off`, dann neu anlegen.")
            return

        log = guild.get_channel(config.get("log") or 0)
        if not log:
            hidden = {guild.default_role: discord.PermissionOverwrite(view_channel=False),
                      guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True)}
            for role in guild.roles:
                if not role.managed and not role.is_default() and (role.permissions.ban_members or role.permissions.manage_guild):
                    hidden[role] = discord.PermissionOverwrite(view_channel=True)
            log = await guild.create_text_channel(LOG_NAME, overwrites=hidden)

        # Closed until the warning is visible, so nobody can walk into it before
        locked = {guild.default_role: discord.PermissionOverwrite(send_messages=False)}
        # Second in the list: bots reach it early, but new members don't land in it when they join
        first = next((c for _, channels in guild.by_category() for c in channels
                      if isinstance(c, discord.TextChannel) and c != log and c.permissions_for(guild.default_role).view_channel), None)
        channel = await guild.create_text_channel(name, overwrites=locked, category=first.category if first else None)
        if first:
            try:
                await channel.move(after=first)
            except discord.HTTPException as error:  # only cosmetic
                print(f"Could not move the trap channel: {error}")
        banner = await channel.send(file=discord.File(draw_warning(), "banner.png"))
        self.store.data[str(guild.id)] = {"channel": channel.id, "log": log.id, "banner": banner.id}
        self.store.save()
        await channel.set_permissions(guild.default_role, view_channel=True, send_messages=True, attach_files=True,
                                      embed_links=True, read_message_history=True, add_reactions=False,
                                      create_public_threads=False, create_private_threads=False)
        await log.send(f"✅ Trap ist scharf: {channel.mention}\n{self.role_warning(guild)}", allowed_mentions=NO_PINGS)

    def role_warning(self, guild) -> str:
        blocked = self.unbannable(guild)
        if not blocked:
            return "Alle normalen Mitglieder können gebannt werden."
        names = ", ".join(m.display_name for m in blocked[:15])
        return (f"⚠️ **{len(blocked)} Mitglieder kann ich nicht bannen**, weil ihre Rolle über meiner liegt: {names}\n"
                f"Fix: Servereinstellungen → Rollen → `{guild.me.top_role.name}` nach oben ziehen.")

    async def answer(self, ctx, text):
        """Answer in the log channel so nothing about the trap is written in public."""
        target = ctx.guild.get_channel(self.config(ctx.guild).get("log") or 0) or ctx.author
        try:
            await target.send(text, allowed_mentions=NO_PINGS)
        except discord.HTTPException:
            print(f"Could not deliver: {text}")

    @trap.command(name="status")
    @is_admin()
    async def trap_status(self, ctx):
        await self.try_delete(ctx.message)
        channel = ctx.guild.get_channel(self.config(ctx.guild).get("channel") or 0)
        state = f"✅ Aktiv: {channel.mention}" if channel else "❌ Nicht aktiv"
        await self.answer(ctx, f"{state}\n{self.role_warning(ctx.guild)}")

    @trap.command(name="off")
    @is_admin()
    async def trap_off(self, ctx):
        await self.try_delete(ctx.message)
        config = self.config(ctx.guild)
        channel = ctx.guild.get_channel(config.get("channel") or 0)
        if not channel:
            await self.answer(ctx, "Es ist kein Trap-Kanal aktiv.")
            return
        await channel.delete(reason=f"Trap switched off by {ctx.author}")
        await self.answer(ctx, "Trap-Kanal gelöscht. Das Log bleibt.")

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        config = self.config(channel.guild)
        for key in ("channel", "log"):
            if config.get(key) == channel.id:
                config.pop(key)
                self.store.save()

    @commands.Cog.listener()
    async def on_raw_message_delete(self, payload):
        await self.restore_banner(self.bot.get_guild(payload.guild_id or 0), payload.message_id)

    @commands.Cog.listener()
    async def on_ready(self):
        """If the warning vanished while the bot was offline, put it back."""
        for guild in self.bot.guilds:
            config = self.config(guild)
            channel = guild.get_channel(config.get("channel") or 0)
            if channel:
                try:
                    await channel.fetch_message(config.get("banner") or 0)
                except discord.NotFound:
                    await self.restore_banner(guild, config.get("banner"))

    async def restore_banner(self, guild, message_id):
        config = self.config(guild)
        channel = guild and guild.get_channel(config.get("channel") or 0)
        if channel and config.get("banner") == message_id:
            banner = await channel.send(file=discord.File(draw_warning(), "banner.png"))
            config["banner"] = banner.id
            self.store.save()

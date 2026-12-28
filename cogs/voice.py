"""%say and the read-aloud channel."""
import asyncio
import os
import tempfile
import time
from collections import defaultdict

import discord
from discord.ext import commands

from utils.tts import clean_for_speech, synthesize

READ_ALOUD_CHANNEL_ID = 1340411406582808636
ENCRYPTION_TIMEOUT = 8


class Voice(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.locks = defaultdict(asyncio.Lock)  # one message at a time per server

    async def connect(self, voice_channel):
        """Join the channel and wait until people there can really hear us.

        Discord encrypts voice end to end. That is set up shortly after connecting, and everything
        played before is silent for listeners.
        """
        guild = voice_channel.guild
        for attempt in (1, 2):
            vc = guild.voice_client
            if vc is None:
                vc = await voice_channel.connect()
            elif vc.channel != voice_channel:
                await vc.move_to(voice_channel)
            start = time.monotonic()
            while time.monotonic() - start < ENCRYPTION_TIMEOUT:
                if self.can_be_heard(vc):
                    waited = time.monotonic() - start
                    if waited > 0.1:
                        print(f"Voice encryption ready after {waited:.1f}s")
                        await asyncio.sleep(0.5)  # the listeners' apps switch over a moment later
                    return vc
                await asyncio.sleep(0.05)
            print(f"Voice encryption not ready after {ENCRYPTION_TIMEOUT}s (attempt {attempt}), reconnecting")
            await vc.disconnect(force=True)
        return None

    @staticmethod
    def can_be_heard(vc) -> bool:
        state = getattr(vc, "_connection", None)  # discord.py has no public way to ask
        return vc.is_connected() and (getattr(state, "dave_protocol_version", 0) == 0 or state.can_encrypt)

    async def speak(self, voice_channel, path) -> bool:
        """Play an audio file. False means nobody would have heard it."""
        async with self.locks[voice_channel.guild.id]:
            try:
                vc = await self.connect(voice_channel)
                if vc is None:
                    return False
                done = asyncio.Event()
                loop = asyncio.get_running_loop()
                vc.play(discord.FFmpegPCMAudio(path), after=lambda e: loop.call_soon_threadsafe(done.set))
                await asyncio.wait_for(done.wait(), timeout=300)
                return True
            except (discord.DiscordException, asyncio.TimeoutError) as error:
                print(f"Voice playback failed: {error!r}")
                return False

    async def say_or_send(self, message, text):
        """Speak in the author's voice channel, otherwise send the audio as a file."""
        voice = getattr(message.author, "voice", None)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "say.mp3")
            await synthesize(text, path)
            if voice and voice.channel and await self.speak(voice.channel, path):
                try:
                    await message.add_reaction("🔊")
                except discord.HTTPException:
                    pass
                return
            await message.reply(file=discord.File(path))

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.channel.id != READ_ALOUD_CHANNEL_ID or message.author.bot:
            return
        if message.content.startswith(self.bot.command_prefix):
            return
        voice = getattr(message.author, "voice", None)
        text = clean_for_speech(message.content)
        if voice and voice.channel and text:
            await self.say_or_send(message, text)

    @commands.command()
    @commands.guild_only()
    async def say(self, ctx, *, text=""):
        """%say <text>, or reply to a message with %say."""
        if not text and ctx.message.reference:
            replied = ctx.message.reference.resolved
            if not isinstance(replied, discord.Message):
                replied = await ctx.channel.fetch_message(ctx.message.reference.message_id)
            text = replied.clean_content
        text = clean_for_speech(text)
        if not text:
            await ctx.reply(f"`{ctx.prefix}say <text>` oder mit `{ctx.prefix}say` auf eine Nachricht antworten.")
            return
        async with ctx.typing():
            await self.say_or_send(ctx.message, text)

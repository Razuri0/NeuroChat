"""%say and the read-aloud channel."""
import asyncio
import os
import tempfile
from collections import defaultdict

import discord
from discord.ext import commands

from utils.tts import clean_for_speech, synthesize

READ_ALOUD_CHANNEL_ID = 1340411406582808636


class Voice(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.locks = defaultdict(asyncio.Lock)  # one message at a time per server

    async def speak(self, voice_channel, text):
        guild = voice_channel.guild
        handle, path = tempfile.mkstemp(suffix=".mp3")
        os.close(handle)
        try:
            await synthesize(text, path)
            async with self.locks[guild.id]:
                vc = guild.voice_client
                if vc is None:
                    vc = await voice_channel.connect()
                elif vc.channel != voice_channel:
                    await vc.move_to(voice_channel)
                done = asyncio.Event()
                loop = asyncio.get_running_loop()
                vc.play(discord.FFmpegPCMAudio(path), after=lambda e: loop.call_soon_threadsafe(done.set))
                await asyncio.wait_for(done.wait(), timeout=300)
        finally:
            os.remove(path)

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.channel.id != READ_ALOUD_CHANNEL_ID or message.author.bot:
            return
        if message.content.startswith(self.bot.command_prefix):
            return
        voice = getattr(message.author, "voice", None)
        text = clean_for_speech(message.content)
        if voice and voice.channel and text:
            await self.speak(voice.channel, text)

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
        if ctx.author.voice and ctx.author.voice.channel:
            await self.speak(ctx.author.voice.channel, text)
            return
        # Not in a voice channel: send the audio file instead
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "say.mp3")
            async with ctx.typing():
                await synthesize(text, path)
            await ctx.reply(file=discord.File(path))

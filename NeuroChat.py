import discord
from discord.ext import commands
import re
import random
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import time
from collections import defaultdict
import os
from datetime import datetime, timedelta
from cogs.ai_chat import AIChat
from cogs.honeypot import Honeypot
from cogs.voice import Voice
from utils.config import load_key
from utils.text import uwufy

#------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
Prefix = "%"
intents = discord.Intents.all()
client = commands.Bot(command_prefix=Prefix, intents=intents)

discord_key = load_key("discord_key")

@client.event
async def setup_hook():
    for cog in (Honeypot, AIChat, Voice):
        await client.add_cog(cog(client))

@client.event
async def on_command_error(ctx, error):
    if isinstance(error, (commands.CommandNotFound, commands.CheckFailure)):
        return
    if isinstance(error, commands.UserInputError):
        await ctx.reply("So geht der Befehl nicht.")
        return
    print(f"Command {ctx.command} failed in {ctx.guild}: {error!r}")
    missing = isinstance(getattr(error, "original", None), discord.Forbidden)
    try:
        await ctx.reply("Dafür fehlen mir hier die Rechte." if missing else "Da ist was schiefgelaufen.")
    except discord.HTTPException:
        pass

@client.event
async def on_ready():
    print(f"Bot logged in as {client.user}")


@client.event   # leaves when alone in voicechannel
async def on_voice_state_update(member, before, after):
    voice_state = member.guild.voice_client
    if voice_state is None:
        return
    if len(voice_state.channel.members) == 1:
        await voice_state.disconnect()

@client.event
async def on_message(ctx):
    if client.get_cog("Honeypot").is_trap(ctx.channel):
        return
    if "🗿" in ctx.content or ctx.author.id == 620701343690260480:
        await ctx.add_reaction("🗿")
    if "jojo" in ctx.content.lower() and ctx.author.id != client.user.id:
        await ctx.reply("https://tenor.com/view/jojo-jojo-reference-oh-shit-boi-is-this-a-motherfucking-jojos-reference-gif-17147476")
    if ("x.com" in ctx.content.lower() or "twitter" in ctx.content.lower()) and ctx.author.id != client.user.id:
        await ctx.reply("!!! TWITTER DETECTED !!! \n https://imgur.com/a/nPpCoXn")
    if ("elon" in ctx.content.lower() or "musk" in ctx.content.lower()) and ctx.author.id != client.user.id:
        await ctx.reply("!!! HURENSOHN MENTIONED !!! \n https://imgur.com/a/nPpCoXn")

    await client.process_commands(ctx)

@client.command()
async def uwu(ctx, *, msg=""):
    await ctx.reply(uwufy(msg))


@client.command()
async def ello(ctx, *, msg=""):
    if ctx.author.id == 265619616284409856:
        await ctx.send(msg)
        msg = await ctx.channel.fetch_message(ctx.id)
        await msg.delete()
    else:
        await ctx.reply("ello")


@client.command()
async def moyai(ctx):
    await ctx.reply("🗿")

#------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# --Random Stuff--

@client.command()
async def spam(ctx, msg):
    if ctx.author.id == 265619616284409856:
        lyrics = open("lyrics.txt", "r").read()
        # Regular expression to match user ID in mention format
        mention_pattern = r'<@!?(\d+)>'
        # Find all matches
        user_id = re.findall(mention_pattern, msg)
        user_dm = await client.fetch_user(int(user_id[0]))
        for line in lyrics.split("\n"):
            if line != "":
                await user_dm.send(content=line)
            else:
                await user_dm.send(content="_") 
    else:
        ctx.reply("fuck off")



@client.command()
async def join_graph(ctx):
    # Get the channel where the command was called
    channel = ctx.channel

    data = defaultdict(int)
    for member in channel.guild.members:
        data[member.joined_at.date()] += 1

    # Convert to sorted list and calculate cumulative sum
    sorted_dates = sorted(data.keys())
    
    # Create date range from first join to today
    first_date = sorted_dates[0] if sorted_dates else datetime.now().date()
    today = datetime.now().date()
    
    # Generate all dates from first join to today
    all_dates = []
    current_date = first_date
    while current_date <= today:
        all_dates.append(current_date)
        current_date += timedelta(days=1)
    
    # Calculate cumulative data for all dates
    cumulative_data = {}
    cumulative_count = 0
    
    for date in all_dates:
        if date in data:
            cumulative_count += data[date]
        cumulative_data[str(date)] = cumulative_count

    plt.style.use('dark_background')

    plt.plot(list(cumulative_data.keys()), list(cumulative_data.values()), marker='o', markersize=2)

    step = max(len(cumulative_data) // 10, 1)  # Adjust the divisor to control label density
    plt.xticks(list(cumulative_data.keys())[::step], rotation=45, ha='right')
    plt.tick_params(axis='x', rotation=45, labelsize=8)
    plt.xlabel("Joindate")
    plt.ylabel("Cumulative Amount")
    plt.title("Cumulative Member Joins")
    plt.tight_layout()
    
    fig_name = time.time()
    plt.savefig(f"{fig_name}.png")

    # Open the file you want to send as an attachment
    with open(f'{fig_name}.png', 'rb') as file:
        # Create a discord.py File object
        file = discord.File(file)

        # Send a message with the attached file
        await channel.send(file=file, content="Here is your cumulative join graph!")
    
    os.remove(f"{fig_name}.png")
    plt.clf()  # Clear the figure to prevent overlay issues


@client.command()
async def twerk(ctx):
    custom_emoji_id = 1178450648094752778
    custom_emoji = f'<:{custom_emoji_id}>'

    # Send the custom emoji in the same channel where the command was invoked
    await ctx.send(f'{custom_emoji}')

@client.command()
async def ow(ctx, Klasse):
    Klasse = Klasse.lower()
    Tank = ["D.VA", "Doomfist", "Junker Queen", "Orisa", "Ramattra", "Reinhardt", "Roadhog", "Sigma", "Winston", "Wrecking Ball", "Zarya"]
    Support = ["Illari", "Ana", "Baptiste", "Brigitte", "Kiriko", "Lifeweaver", "Lúcio", "Mercy", "Moira", "Zenyatta"]
    DPS = ["Ashe", "Bastion", "Cassidy", "Echo", "Genji", "Genji", "Junkrat", "Mei", "Phara", "Reaper", "Sojourn", "Soldier: 76", "Sombra", "Symmetra", "Torbjörn", "Tracer", "Widowmaker"]
    if Klasse == "open" or Klasse == "openq":
        await ctx.reply(random.choice(Tank + Support + DPS))
    elif Klasse == "tank":
        await ctx.reply(random.choice(Tank))
    elif Klasse == "dps":
        await ctx.reply(random.choice(DPS))
    elif Klasse == "support":
        await ctx.reply(random.choice(Support))
    else:
        await ctx.reply("gibt's nicht cringelord")


client.run(discord_key)

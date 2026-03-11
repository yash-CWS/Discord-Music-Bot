import discord
from discord.ext import commands
import yt_dlp
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv('DISCORD_TOKEN')

if not TOKEN:
    print("[Error] Missing DISCORD_TOKEN in .env")
    exit(1)

class MusicBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)

bot = MusicBot()

# Simple queue storage
queues = {}

ytdl_format_options = {
    'format': 'bestaudio/best',
    'outtmpl': '%(extractor)s-%(id)s-%(title)s.%(ext)s',
    'restrictfilenames': True,
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': False,
    'logtostderr': False,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'auto',
    'source_address': '0.0.0.0',
    'audioquality': 0, # Best possible quality extraction
}

ffmpeg_options = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn -b:a 320k -ar 48000', # 320kbps High-Fidelity Output Array
}

ytdl = yt_dlp.YoutubeDL(ytdl_format_options)

class YTDLSource(discord.PCMVolumeTransformer):
    def __init__(self, source, *, data, volume=1.0):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get('title')
        self.url = data.get('url')

    @classmethod
    async def from_query(cls, query, loop=None, stream=True):
        loop = loop or asyncio.get_event_loop()
        
        # Check if direct url or search
        search_str = query if query.startswith('http') else f"ytsearch:{query}"
        
        data = await loop.run_in_executor(None, lambda: ytdl.extract_info(search_str, download=not stream))

        if 'entries' in data:
            data = data['entries'][0]

        filename = data['url'] if stream else ytdl.prepare_filename(data)
        
        # Create audio source
        audio = discord.FFmpegPCMAudio(filename, **ffmpeg_options)
        return cls(audio, data=data)

def play_next(interaction: discord.Interaction):
    guild_id = interaction.guild.id
    if guild_id in queues and len(queues[guild_id]) > 0:
        query = queues[guild_id].pop(0)

        async def play_coro():
            try:
                vc = interaction.guild.voice_client
                if not vc:
                    return
                print(f"[Player] Extracting and buffering: {query}")
                player = await YTDLSource.from_query(query, loop=bot.loop, stream=True)
                vc.play(player, after=lambda _: play_next(interaction))
                
                channel = interaction.channel
                if channel:
                    await channel.send(f"▶️ Now playing: **{player.title}**")
            except Exception as e:
                print(f"[Player Error] {e}")
                channel = interaction.channel
                if channel:
                    await channel.send("❌ Error playing song. Skipping to next...")
                play_next(interaction)
        
        bot.loop.create_task(play_coro())
    else:
        # Check if queue is empty, wait 15s and disconnect
        async def auto_disconnect():
            await asyncio.sleep(15)
            if guild_id not in queues or len(queues[guild_id]) == 0:
                vc = interaction.guild.voice_client
                if vc and not vc.is_playing():
                    await vc.disconnect()
                    if interaction.channel:
                        await interaction.channel.send("📭 Queue ended, disconnected.")

        bot.loop.create_task(auto_disconnect())


@bot.event
async def on_ready():
    print(f'[Discord] ✅ Logged in as {bot.user}')
    print('[Bot] 🎵 High-Fidelity Music Bot Ready!')
    try:
        # First, clear any stuck guild-specific commands from the old Node.js/Java bot
        for guild in bot.guilds:
            bot.tree.clear_commands(guild=guild)
            await bot.tree.sync(guild=guild)
            
        # Then sync our new global commands
        synced = await bot.tree.sync()
        print(f"[Commands] ✅ Wiped old commands and Synced {len(synced)} new command(s)")
    except Exception as e:
        print(f"[Commands Error] {e}")
        
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.listening, name="/play"))


@bot.tree.command(name="play", description="🎵 Play a song in High-Quality Audio")
async def play(interaction: discord.Interaction, query: str):
    await interaction.response.defer()
    
    if not interaction.user.voice:
        return await interaction.followup.send("❌ Join a voice channel first.")
    
    vc = interaction.guild.voice_client
    if not vc:
        try:
            # Force un-mute on connect natively via discord.py
            vc = await interaction.user.voice.channel.connect(self_deaf=True, self_mute=False)
            print("[Voice] Connected to channel.")
        except Exception as e:
            return await interaction.followup.send(f"❌ Failed to connect: {e}")
            
    if vc.channel.id != interaction.user.voice.channel.id:
        return await interaction.followup.send("❌ You must be in the same voice channel as the bot.")
    
    guild_id = interaction.guild.id
    if guild_id not in queues:
        queues[guild_id] = []
        
    queues[guild_id].append(query)
    
    await interaction.followup.send(f"➕ Added to queue: **{query}**")
    
    if not vc.is_playing() and not vc.is_paused():
        play_next(interaction)

@bot.tree.command(name="stop", description="⏹️ Stop the music and disconnect")
async def stop(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if vc:
        if interaction.guild.id in queues:
            queues[interaction.guild.id] = []
        await vc.disconnect()
        await interaction.response.send_message("⏹️ Disconnected and cleared queue.")
    else:
        await interaction.response.send_message("❌ Not in a voice channel.")

@bot.tree.command(name="skip", description="⏭️ Skip the current song")
async def skip(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if vc and vc.is_playing():
        vc.stop() # This automatically triggers 'after' which skips
        await interaction.response.send_message("⏭️ Skipped.")
    else:
        await interaction.response.send_message("❌ Nothing is playing.")
        
@bot.tree.command(name="pause", description="⏸️ Pause playback")
async def pause(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if vc and vc.is_playing():
        vc.pause()
        await interaction.response.send_message("⏸️ Paused.")
    else:
        await interaction.response.send_message("❌ Nothing is playing.")

@bot.tree.command(name="resume", description="▶️ Resume playback")
async def resume(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if vc and vc.is_paused():
        vc.resume()
        await interaction.response.send_message("▶️ Resumed.")
    else:
        await interaction.response.send_message("❌ Nothing is paused.")

@bot.tree.command(name="queue", description="📋 Show the queue")
async def queue(interaction: discord.Interaction):
    guild_id = interaction.guild.id
    if guild_id in queues and len(queues[guild_id]) > 0:
        q_text = "\n".join([f"{i+1}. {q}" for i, q in enumerate(queues[guild_id][:10])])
        if len(queues[guild_id]) > 10:
            q_text += f"\n...and {len(queues[guild_id]) - 10} more"
        await interaction.response.send_message(f"**Current Queue:**\n{q_text}")
    else:
        await interaction.response.send_message("📭 Queue is empty.")

bot.run(TOKEN)

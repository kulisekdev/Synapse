from discord.ext import commands, tasks
from discord import app_commands, FFmpegPCMAudio
import discord
import os
import traceback
import json
import requests
import time
from flask import render_template, Flask
from pymongo import MongoClient
from dotenv import load_dotenv
import threading
import random
from asyncio import sleep
from Functions.db import updateVar, AddUser, DelUser
from Functions.config import set_config, get_config
from discord.ext.commands import Context
load_dotenv()

WebServer = Flask(import_name=__name__, template_folder="Pages")


DBClient = MongoClient(os.getenv("mongodb"), serverSelectionTimeoutMS=500)
SynapseCollections = DBClient["Synapse"]
UsersCollection = SynapseCollections["users"]
DocasneNicks = SynapseCollections["DocasneNicks"]

# Web server

@WebServer.route("/")
def index():
    try:
        return render_template("index.html", userinfo = UsersCollection.find({}).to_list())
    except Exception:
        return render_template("index.html", userinfo = "error")
def runWebServer():
    WebServer.run(host="0.0.0.0", port=1111, debug=False)

WebServerThread = threading.Thread(target=runWebServer, daemon=True)



# -------------------------------------------------------------------------------------------------------------------------------------------------------------
# WEB SERVER ENDS HERE

#? load bot configuration
configuration = get_config("config.toml")

if configuration.get("error") is True:
    WebhookData = {
        "content": f"Error while running bot. \n ```{configuration['msg']}```",
        "username":"Synapse Error Handler Webhook"
    }

    print(f"Error while running bot. \n ```{configuration['msg']}```")

    Send_Webhook = requests.post(url=os.getenv("webhook"), json=WebhookData)
    if Send_Webhook.status_code == 204:
        print("Sent webhook about error.")
        exit(1)
    else:
        print("Failed to send webhook, very likely discord's fault.")
        exit(1)
    exit(1)

general_configuration = configuration["general"]
channel_id_configuration = configuration["channels"]

bot = commands.Bot(
    command_prefix="!",
    intents=discord.Intents.all(), 
    description="idk", 
    owner_id=948646639961255936
)

@bot.event
async def on_message(message: discord.Message):

    if message.author.bot:
        return

    if "musor" in message.content:
        return await message.channel.send("https://c.tenor.com/dPIc4uRgPLcAAAAd/tenor.gif")

    if "@everyone" in message.content and not general_configuration["allow_everyone_mention"]:
        if message.author.id == bot.owner_id:
           return
        await message.channel.send(f"{message.author.mention}, please don't use the everyone mention.", delete_after=5)
        await message.delete()
        

    
    userID = message.author.id
    user = UsersCollection.find_one({"_id": userID})

    if not user:
        result = AddUser(message.author.id, message.author.name)
        if result and result.get("error"):
            await sendErr(result.get("msg"))

    for unwantedlink in general_configuration["unwanted_links"]:
        if unwantedlink in message.content:
            await message.delete()
            break
        
    level_roles = {
        "ten": {"id": 1502276813089673466, "lvl": 10},
        "twenty": {"id": 1502276813089673466, "lvl": 20},
        "thirty": {"id": 1502276813089673466, "lvl": 30},
        "fourty": {"id": 1502276813089673466, "lvl": 40},
        "fifty": {"id": 1502276813089673466, "lvl": 50},
    }

    roles = []
    for role in message.author.roles:
        roles.append(role.id)


    for role in level_roles.values():

        if role["id"] in roles:
            continue

        if user["xp"] > role["lvl"]:
            await message.author.add_roles(message.guild.get_role(role["id"]))

    if user:
        if user["xp"] > 200:
            levelup_embed = discord.Embed(
                title="**Level UP!**",
                description=f"{message.author.mention}, has leveled up to level {UsersCollection.find_one({'_id': message.author.id})['level']}",
                color=discord.Color.green(),
                timestamp=discord.utils.utcnow()
            )
            levelup_embed.set_author(
                name="Synapse", 
                icon_url=bot.user.avatar.url
            )
            levelup_embed.set_footer(
                text=f"level up embed, made by Synapse and its dev 'Kulisekxd'"
            )
            levelup_embed.set_thumbnail(
                url=message.author.avatar.url
            )
            await bot.get_channel(channel_id_configuration["level_up_channel"]).send(embed=levelup_embed)
            result = updateVar(collection=UsersCollection, _id=userID, operation="set", var_name="xp", value=0)
            if result and result.get("error"):
                await sendErr(result["msg"])

        if user["CanReceiveXP"]:
            result = updateVar(
                collection=UsersCollection,
                _id=userID,
                operation="add",
                var_name="xp",
                value=10
            )
            if result and result.get("error"):
                await sendErr(result["msg"])

                

    await bot.process_commands(message)



@bot.event
async def on_ready():
    await bot.tree.sync()
    await bot.change_presence(status=discord.Status.online, activity=discord.Game("Developed by LukeDev!"))

    if general_configuration["enable_stats_website"] is True:
        print("starting web server")
        WebServerThread.start()    
    print("Bot is ready!")
    await nickttimeloop.start()



@bot.event
async def on_member_join(member:discord.Member):
    join_embed = discord.Embed(
        title="👋 New Member Joined",
        description=f"Welcome to the server, {member.mention}!",
        timestamp=discord.utils.utcnow(),
        color=discord.Color.brand_green()
    )

    join_embed.set_author(
        name="Synapse Welcome",
        icon_url=bot.user.display_avatar.url
    )

    join_embed.set_thumbnail(
        url=member.display_avatar.url
    )

    join_embed.add_field(
        name="Account Age", 
        value=f"<t:{int(member.created_at.timestamp())}:R>", 
        inline=True
    )

    join_embed.add_field(
        name="Member Count", 
        value=f"**` {member.guild.member_count} `**", 
        inline=True
    )

    join_embed.set_footer(
        text=f"ID: {member.id} • Made by Synapse"
    )
    join_channel = bot.get_channel(channel_id_configuration["join_channel"])
    await join_channel.send(embed=join_embed)
    result = AddUser(member.id, member.name)
    if result and result.get("error"):
        await sendErr(result["msg"])
    try:
        await member.send(f"Welcome to the server, {member.mention}! Please make sure to read the rules and enjoy your stay! \n\n If you want to verify yourself, use /verify in <#1502388965259481088> to get access to the rest of the server!")
    except discord.Forbidden:
        await sendErr(f"Couldn't send DM to {member.name} ({member.id})")
@bot.event
async def on_member_remove(member:discord.Member):
    leave_embed = discord.Embed(
        title="🏃 Member Left",
        description=f"**{member.mention}** ({member.name}) has left the server.",
        timestamp=discord.utils.utcnow(),
        color=discord.Color.red()
    )

    leave_embed.set_author(
        name="Synapse Logging",
        icon_url=bot.user.display_avatar.url
    )

    leave_embed.set_thumbnail(
        url=member.display_avatar.url
    )

    leave_embed.add_field(
        name="Member Count", 
        value=f"**` {member.guild.member_count} `**", 
        inline=True
    )

    leave_embed.add_field(
        name="Account Created", 
        value=f"<t:{int(member.created_at.timestamp())}:R>", 
        inline=True
    )

    leave_embed.set_footer(
        text=f"ID: {member.id} • Made by Synapse"
    )
    result = DelUser(member.id)
    if result and result.get("error"):
        await sendErr(result["msg"])
    leave_channel = bot.get_channel(channel_id_configuration["leave_channel"])
    await leave_channel.send(embed=leave_embed)



@bot.tree.command(name="level", description="show your or another user's current level")
async def level(i:discord.Interaction, user: discord.Member = None):
    if user is None:
        user = i.user

    UserID = user.id
    userEntry = UsersCollection.find_one({"_id": UserID})
    if not userEntry:
        return await i.response.send_message("User isn't in my database yet.")
    embed_color = user.color if hasattr(user, "color") else discord.Color.blue()

    final_embed = discord.Embed(
        title=f"📊 {user.display_name}'s Stats",
        color=embed_color
    )

    final_embed.set_thumbnail(url=user.display_avatar.url)

    final_embed.add_field(
        name="Level", 
        value=f"**` {userEntry['level']} `**", 
        inline=True
    )
    final_embed.add_field(
        name="XP", 
        value=f"**` {userEntry['xp']} `**", 
        inline=True
    )

    final_embed.set_footer(
        text=f"Requested by {i.user.display_name}", 
        icon_url=i.user.display_avatar.url
    )
    return await i.response.send_message(embed=final_embed)


@bot.tree.command(name="levelleaderboard", description="displays a level leaderboard")
async def levelleaderboard(i:discord.Interaction):
    sorted_levels = UsersCollection.find().sort("level", -1).to_list()
    
    levels_embed = discord.Embed(
        title="🏆 Level Leaderboard",
        description=f"Top player: <@{sorted_levels[0]['_id']}>\n\n**Top 5 players by level**",
        color=discord.Color.gold(),
        timestamp=discord.utils.utcnow(),
    )
    
    index = 0
    for _ in sorted_levels:
        if index >= 5:
            break
        levels_embed.add_field(
            name=f"#{index + 1} · { _['username'] }",
            value=f"**Level { _['level'] }**",
            inline=False,
        )
        index += 1

    levels_embed.set_footer(text=f"Showing {min(len(sorted_levels), 5)} players")
        
    await i.response.send_message(embed=levels_embed)

@bot.tree.command(name="verify", description="verify yourself!")
async def VerifyCMD(i: discord.Interaction):
    MemberRole = i.guild.get_role(1502276813089673466)
    if MemberRole not in i.user.roles:
        await i.user.add_roles(MemberRole)
        await i.message.delete()


@bot.command()
async def question(ctx, *, question: str):
    if question:
        choices = ["Yes", "No", "Maybe", "Probably", "Maybe yes", "Maybe no"]
        bot_choice = random.choice(choices)
        return await ctx.send(bot_choice)
    else:
        return await ctx.send("Please, ask.")


@bot.tree.command(name="purge", description="purge messages (for admins)")
async def purge(i:discord.Interaction, amount: int):
    if i.user.id == bot.owner_id:
        try:
            await i.channel.purge(limit=amount + 1)
            await i.channel.send("Done!")
        except Exception as exc:
            await sendErr(str(exc))
    else:
        await i.response.send_message("you lack permissions!")

@bot.command()
async def flashdance(ctx: Context):
    if not ctx.author.voice:
        return await ctx.reply("You have to be in a voice channel!")
    vc = await ctx.author.voice.channel.connect()
    vc.play(FFmpegPCMAudio("flashbangdance.mp3"))
    await sleep(9)
    await ctx.voice_client.disconnect()

async def sendErr(message: str = None):
    guild_id = 1345844941397557270
    err_embed = discord.Embed(
        title="⚠️ Error",
        description=(f"**{message}**"),
        color=discord.Color.red(),
        timestamp=discord.utils.utcnow(),
    )
    err_embed.set_footer(text="Error report")
    await bot.get_guild(general_configuration["guild_id"]).get_channel(channel_id_configuration["error_channel"]).send(embed=err_embed)

async def sendCMDErr(message: str = None):
    guild_id = 1345844941397557270
    err_embed = discord.Embed(
        title="⚠️ Error",
        description=(f"**{message}**"),
        color=discord.Color.red(),
        timestamp=discord.utils.utcnow(),
    )
    err_embed.set_footer(text="Error report")
    await bot.get_guild(general_configuration["guild_id"]).get_channel(channel_id_configuration["error_channel"]).send(embed=err_embed)

@bot.tree.command(name="ban", description="ban a user (admin)")
async def ban(i:discord.Interaction, user: discord.Member, reason: str = None):
    if not i.user.id == bot.owner_id:
        return await i.response.send_message("no permission.")
    if not reason:
        reason = "no reason specified"
    if not user:
        return await i.response.send_message("No user specified")

    await user.ban(reason=reason)
    ban_embed = discord.Embed(
        title="User Banned",
        description=f"{user.mention} has been banned.",
        color=discord.Color.red(),
        timestamp=discord.utils.utcnow(),
    )
    ban_embed.add_field(name="User", value=f"{user} (`{user.id}`)", inline=False)
    ban_embed.add_field(name="Reason", value=reason, inline=False)
    ban_embed.set_thumbnail(url=user.display_avatar.url)
    return await user.guild.get_channel(channel_id_configuration["moderation_channel"]).send(embed=ban_embed)


@bot.tree.command(name="tempnick", description="set a temporary nickname for an user")
async def docasnenicks(i: discord.Interaction, user:discord.Member, nick: str):
    user_entry = UsersCollection.find_one({"_id": user.id})
    tempnick_entry = DocasneNicks.find_one({"_id": user.id})
    if user_entry:
        if not tempnick_entry:
            DocasneNicks.insert_one({
                "_id": user.id,
                "appliedby": i.user.id,
                "nickname": nick,
                "time": 600
            })
            try:
                await user.edit(nick=nick)
            except PermissionError:
                await sendCMDErr(f"I don't have the permissions to edit <@{user.id}>'s username in this guild! Command used by: {i.user.mention}, Owner: <@{bot.owner_id}>")
            return await i.response.send_message(f"the user <@{user.id}> will have the nickname '**{nick}**' for 10 mins!")
        else:
            return await i.response.send_message("This user already has a temporary nickname!")
    else:
        return await i.response.send_message("Try again you weren't in my database of users but now you should be")

@tasks.loop(seconds=10)
async def nickttimeloop():
    for entry in DocasneNicks.find():
        if entry["time"] < 0:
            await bot.get_guild(general_configuration["guild_id"]).get_member(entry["_id"]).edit(nick=None)
            DocasneNicks.delete_one({"_id": entry["_id"]})
        DocasneNicks.update_one({"_id": entry["_id"]}, {"$inc": {"time": -10}})

@bot.tree.command(name="nicktimer", description="check your tempnick timer of expiry")
async def nick_timer(i:discord.Interaction):
    entry = DocasneNicks.find_one({"_id": i.user.id})
    if entry:
        return await i.response.send_message(f"{entry["timer"] / 60} minutes left!")
    else:
        return await i.response.send_message("You don't have a temp nickname!")


        
#------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# CODE ENDS HERE!

try:
    if general_configuration["testing_mode"]:
        bot.owner_id = general_configuration["owner_id"]
        bot.command_prefix = general_configuration["cmd_prefix"]
        if __name__ == "__main__":
            bot.run(token=os.getenv("testing"))
        bot.owner_id = general_configuration["owner_id"]
        bot.command_prefix = general_configuration["cmd_prefix"]
    if __name__ == "__main__":
        bot.run(token=os.getenv("tkn"))




except Exception:
    WebhookData = {
        "content": f"Error while running bot. \n ```{traceback.format_exc()}```",
        "username":"Synapse Error Handler Webhook"
    }
    if "Session is closed" in traceback.format_exc():
        exit(1)
    print(f"Error while running bot. \n ```{traceback.format_exc()}```")

    Send_Webhook = requests.post(url=os.getenv("webhook"), json=WebhookData)
    if Send_Webhook.status_code == 204:
        print("Sent webhook about error.")
        exit(1)
    else:
        print("Failed to send webhook, very likely discord's fault.")
        exit(1)


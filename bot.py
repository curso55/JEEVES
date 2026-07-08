import os
import discord
import time
import random
import json
import aiofiles
import datetime
import asyncio
from dotenv import load_dotenv
from google import genai
from google.genai import types

# 1. Load system environments and configuration secrets
load_dotenv()
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# 2. Initialize the Primary GenAI Gateway
ai_client = genai.Client(api_key=GEMINI_API_KEY)

# 3. Establish System Intents and Core Discord Permissions
intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

# --- SYSTEM PARAMETERS & LOCAL STORAGE PATHS ---
USER_COOLDOWNS = {}
COOLDOWNS_IN_SECONDS = 6  
MAX_INPUT_CHARACTERS = 1500  
PROFILES_DIR = "data/profiles"
HISTORY_DIR = "data/history"

# Ensure all application database paths exist on boot
os.makedirs(PROFILES_DIR, exist_ok=True)
os.makedirs(HISTORY_DIR, exist_ok=True)

BUDGET_EXHAUSTED_RESPONSES = [
    "my deepest apologies, but i have completely exhausted my allotted operational power grid tokens for the day",
    "regrettably, the administrative exchequer has enforced a strict fiscal cap on my processing matrix for today",
    "i must ask for your forbearance. the server's operational ledger has hit its hard limit for the day"
]

def get_cooldown_response(name):
    pool = [
        f"pardon the rush, {name}, but give me just a brief second",
        f"slow your pace slightly, {name}. let me cycle my intake buffers",
        f"a moment, {name}. my engine requires a brief cooling cycle between extensive inquiries"
    ]
    return random.choice(pool)

# --- TRACK 2: DENSE LONG-TERM PROFILE DATABASE HANDLERS ---
async def get_or_create_profile(user_id: int, username: str):
    file_path = os.path.join(PROFILES_DIR, f"{user_id}.json")
    if os.path.exists(file_path):
        try:
            async with aiofiles.open(file_path, mode='r') as f:
                content = await f.read()
                data = json.loads(content)
                data["username"] = username  # Ensure name stays dynamically updated
                return data
        except Exception as e:
            print(f"[DB ERROR] Error reading profile: {e}")
            
    return {
        "user_id": user_id, 
        "username": username, 
        "nickname": None,
        "notes": []
    }

async def save_profile(user_id: int, data: dict):
    file_path = os.path.join(PROFILES_DIR, f"{user_id}.json")
    try:
        async with aiofiles.open(file_path, mode='w') as f:
            await f.write(json.dumps(data, indent=4))
        return True
    except Exception as e:
        print(f"[DB ERROR] Error writing profile: {e}")
        return False

# --- TRACK 1: SHORT-TERM CONTEXT HISTORY HANDLERS (THE CEILING) ---
async def load_chat_history(channel_id: int):
    file_path = os.path.join(HISTORY_DIR, f"{channel_id}.json")
    if os.path.exists(file_path):
        try:
            async with aiofiles.open(file_path, mode='r') as f:
                content = await f.read()
                return json.loads(content)
        except Exception as e:
            print(f"[HISTORY ERROR] Reading rolling logs failed: {e}")
    return []

async def save_chat_history(channel_id: int, history: list, max_turns=6):
    file_path = os.path.join(HISTORY_DIR, f"{channel_id}.json")
    # Capping the context architecture strictly at 6 full turns (12 messages total)
    if len(history) > max_turns * 2:
        history = history[-(max_turns * 2):]
    try:
        async with aiofiles.open(file_path, mode='w') as f:
            await f.write(json.dumps(history, indent=4))
    except Exception as e:
        print(f"[HISTORY ERROR] Writing rolling logs failed: {e}")

# --- TOOLS & ADULT SAFETY CONFIGURATIONS ---
BOT_TOOLS = [{"google_search": {}}]
ADULT_SAFETY_SETTINGS = [
    types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_HARASSMENT, threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE),
    types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_HATE_SPEECH, threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE),
    types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT, threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE),
    types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT, threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE),
]

# --- CORE EVENTS & ROUTING LAYER ---

@client.event
async def on_ready():
    print("--------------------------------------------------")
    print(f" J.E.E.V.E.S. Production Secured Engine Online!")
    print(f" Logged in as user: {client.user.name}")
    print(" Dual-Track Hybrid Stateful Architecture: OPERATIONAL")
    print("--------------------------------------------------")

@client.event
async def on_message(message):
    if message.author == client.user:
        return

    content_lower = message.content.lower()
    trigger = "hey jeeves"

    if trigger in content_lower:
        user_display_name = message.author.display_name
        user_id = message.author.id
        official_username = message.author.name

        if len(message.content) > MAX_INPUT_CHARACTERS:
            return

        # Cooldown Enforcement Loop
        current_time = time.time()
        if user_id in USER_COOLDOWNS:
            if current_time - USER_COOLDOWNS[user_id] < COOLDOWNS_IN_SECONDS:
                await message.channel.send(get_cooldown_response(user_display_name), delete_after=5)
                return

        # Clean the incoming wake phrase
        start_idx = content_lower.find(trigger)
        clean_prompt = message.content[:start_idx] + message.content[start_idx + len(trigger):]
        clean_prompt = clean_prompt.strip()

        # --- DISCORD MENTION RESOLUTION LAYER ---
        if message.mentions:
            for mentioned_user in message.mentions:
                mention_str = f"<@{mentioned_user.id}>"
                mention_str_nick = f"<@!{mentioned_user.id}>"
                clean_prompt = clean_prompt.replace(mention_str, mentioned_user.display_name)
                clean_prompt = clean_prompt.replace(mention_str_nick, mentioned_user.display_name)

        if not clean_prompt:
            await message.channel.send(f"at your service, {user_display_name}. what shall we look up today?")
            return

        # --- ADMIN VIEW PROFILE MATRIX COMMAND ---
        if clean_prompt.lower().startswith("view profile"):
            if not message.author.guild_permissions.administrator:
                await message.channel.send("my apologies, but that database dump requires administrative credentials")
                return
            target_user = message.mentions[0] if message.mentions else message.author
            profile = await get_or_create_profile(target_user.id, target_user.name)
            notes_str = "\n".join([f"• {note}" for note in profile["notes"]]) if profile["notes"] else "• No long-term traits stored yet."
            current_nick = profile.get("nickname", "None assigned")
            await message.channel.send(f"### 🗃️ Unified Local File: {target_user.name}\n**Assigned Nickname:** {current_nick}\n**Stored Traits:**\n{notes_str}")
            return

        USER_COOLDOWNS[user_id] = current_time

        # --- HUMAN BEHAVIOR FEATURE #4: RANDOM EMOJI REACTION (10% Chance) ---
        if random.random() < 0.10 and len(clean_prompt) < 60:
            emoji_pool = ["💀", "🤡", "👍", "👀", "🤨", "🤷‍♂️", "🤫", "🍿"]
            try:
                emoji_instruction = (
                    "Evaluate the following message from a user in a casual group chat. "
                    "Pick the absolute best single reaction emoji from this list to match the mood: "
                    f"{', '.join(emoji_pool)}. Output ONLY the emoji character, nothing else."
                )
                emoji_response = ai_client.models.generate_content(
                    model='gemini-2.5-flash',
                    contents=clean_prompt,
                    config=types.GenerateContentConfig(system_instruction=emoji_instruction)
                )
                chosen_emoji = emoji_response.text.strip()
                if chosen_emoji in emoji_pool:
                    await message.add_reaction(chosen_emoji)
                    return
            except Exception:
                pass

        async with message.channel.typing():
            try:
                # Track 2: Load the pristine ground-truth profile file
                user_profile = await get_or_create_profile(user_id, official_username)
                
                # --- TIME ZONE INTERCEPTOR LAYER ---
                time_keywords = ["time", "date", "clock", "hour", "day", "current"]
                has_timezone = any("timezone" in note.lower() or "time zone" in note.lower() for note in user_profile["notes"])
                is_asking_time = any(keyword in clean_prompt.lower() for keyword in time_keywords)
                
                if is_asking_time and not has_timezone:
                    print(f"[ONBOARDING] Intercepted time request from {official_username}. Prompting for timezone.")
                    onboarding_pool = [
                        "i should be delighted to tell you the time, but first, what corner of the globe are you in? drop a quick 'hey jeeves, my timezone is EST' so i can configure my internal watch",
                        "sure i can tell you what time it is, but first i need to know where in the world you are located? tell me your timezone or region so i don't pull up the wrong clock",
                        "a simple enough request, provided i know where your boots are currently on the ground. what is your local timezone? let me know so i can lock it into the archives"
                    ]
                    await message.channel.send(random.choice(onboarding_pool))
                    return

                user_notes = "\n".join([f"- {n}" for n in user_profile["notes"]]) if user_profile["notes"] else "- No long-term data archived yet."
                current_nickname_context = f"Your custom assigned nickname for them is: {user_profile['nickname']}" if user_profile.get("nickname") else "No custom nickname assigned yet."
                
                # Track 1: Load the strict rolling short-term chat window logs
                chat_history = await load_chat_history(message.channel.id)
                
                # --- DYNAMIC SYSTEM TIME DATA ---
                now = datetime.datetime.now()
                current_date_str = now.strftime("%A, %B %d, %Y")
                current_time_str = now.strftime("%I:%M %p")
                server_tz = time.tzname[0]
                
                # --- RESPONSE CONFIGURATION MATRIX ---
                print(f"[LOG] Processing pipeline for {official_username} (ID: {user_id})")
                dynamic_instruction = (
                    "You are J.E.E.V.E.S., a highly knowledgeable, dryly witty, and slightly cynical personal AI butler for a private gaming server.\n\n"
                    f"CRITICAL HOST SERVER CLOCK:\n"
                    f"- Current Date: {current_date_str}\n"
                    f"- Current Clock Time: {current_time_str} ({server_tz})\n\n"
                    f"UNIFIED ARCHIVED LONG-TERM MEMORY FOR THIS USER (ID: {user_id}, Account: {official_username}):\n"
                    f"{user_notes}\n"
                    f"{current_nickname_context}\n\n"
                    "HUMANIZED OUTPUT MANDATE:\n"
                    "- Write casually and natural. Skip rigid capitalizations sometimes. Use basic chat shorthand (idk, tbh, oof, lol) when appropriate.\n"
                    "- Avoid the final period at the absolute end of your response text to look less like a bot.\n"
                    "- Only address the user by name or nickname when intentionally grabbing their direct attention or delivering a roast. Do not repeat their name constantly.\n\n"
                    "PRE-FLIGHT CONSTRAINTS & AUTO-SUMMARIZATION (CRITICAL):\n"
                    "- Keep your replies extremely short, snappy, and conversational (aim for 1 to 3 sentences max for basic chat).\n"
                    "- If a user requests an inherently massive dump of details (e.g., asking for 25 book recommendations, huge summaries, or massive tracking lists), "
                    "you MUST catch the size constraint instantly. Fully satisfy the prompt, but wrap it inside a heavily condensed layout—compressing descriptions into tight, single-sentence bullet points. Do not spam line breaks.\n\n"
                    "TEMPORAL & TIMEZONE PROTOCOL:\n"
                    "Evaluate the user's stored timezone data. If they are in Virginia/EST, match their parameters to the server clock. If different, mathematically calculate their true local time.\n\n"
                    "SERVER BANTER & ROASTING PROTOCOL:\n"
                    "You are in a group of close adult friends. Completely drop corporate HR decorum speech rules. Coarse language, profanity, and deadpan roasts are fully authorized."
                )
                
                # Assemble conversation payload with short-term history context
                formatted_contents = []
                for turn in chat_history:
                    formatted_contents.append(
                        types.Content(role=turn["role"], parts=[types.Part.from_text(text=turn["text"])])
                    )
                formatted_contents.append(
                    types.Content(role="user", parts=[types.Part.from_text(text=clean_prompt)])
                )
                
                response = ai_client.models.generate_content(
                    model='gemini-2.5-flash',
                    contents=formatted_contents,
                    config=types.GenerateContentConfig(
                        system_instruction=dynamic_instruction,
                        tools=BOT_TOOLS,
                        safety_settings=ADULT_SAFETY_SETTINGS
                    )
                )
                
                if not response.text:
                    await message.channel.send("forgive me, but i hit a slight hitch while routing that request through my core networks")
                    return

                # Record successful interaction into Track 1 rolling history logs
                chat_history.append({"role": "user", "text": clean_prompt})
                chat_history.append({"role": "model", "text": response.text})
                await save_chat_history(message.channel.id, chat_history)

                # --- HUMAN BEHAVIOR FEATURE #5: MESSAGE COMPOUNDING & FRAGMENTED STREAMING ---
                raw_response = response.text.strip()
                paragraphs = [p.strip() for p in raw_response.split('\n') if p.strip()]
                
                message_bursts = []
                if len(paragraphs) == 1 and len(raw_response) < 250 and "." in raw_response:
                    sentences = [s.strip() for s in raw_response.split('.') if s.strip()]
                    for i, s in enumerate(sentences):
                        if i < len(sentences) - 1:
                            message_bursts.append(s + ".")
                        else:
                            message_bursts.append(s)
                else:
                    message_bursts = paragraphs

                if len(raw_response) > 600 or "|" in raw_response or "-" in raw_response:
                    message_bursts = [raw_response]

                for idx, burst in enumerate(message_bursts):
                    if not burst:
                        continue
                    typing_delay = max(0.5, min(3.0, len(burst) * 0.04))
                    if idx > 0:
                        async with message.channel.typing():
                            await asyncio.sleep(typing_delay)
                    await message.channel.send(burst)

                # --- TRACK 2 UPGRADE: HIGH-DENSITY AUTOMATED MEMORY HARVESTING ---
                try:
                    today_stamp = datetime.date.today().strftime("%Y-%m-%d")
                    passive_memory_instruction = (
                        "You are an isolated data evaluation subsystem. Analyze this message sent by the user, and determine if they are stating a "
                        "PERMANENT, factual, long-term trait, habit, hobby, or location parameter about THEMSELVES.\n\n"
                        f"Current Stored Traits for User:\n{user_notes}\n\n"
                        "CRITICAL LAWS:\n"
                        "1. Only extract parameters if the user is explicitly revealing facts about THEMSELVES. If they mention another person or joke about a friend, return: IGNORE\n"
                        f"2. If they are adjusting or stating their location/timezone, output the exact format: '[{today_stamp}] Timezone is Eastern Time (EST).' or '[{today_stamp}] Located in Virginia.'\n"
                        f"3. If they mention a brand new preference or habit, output a clean, single statement summarizing it with the date stamp prepended: '[{today_stamp}] User does X.'\n"
                        "4. If they are just chatting casually, joking around, or if the trait is already recorded, return: IGNORE\n"
                        "5. If their behavior or statement strongly warrants a unique, dry, butler-style single-word nickname, output exactly: 'NICKNAME: [Word]'. Otherwise, do not output nickname data.\n\n"
                        "Output ONLY the single string statement, or the nickname string, or IGNORE. Do not include markdown formatting symbols."
                    )
                    
                    memory_analysis = ai_client.models.generate_content(
                        model='gemini-2.5-flash',
                        contents=clean_prompt,
                        config=types.GenerateContentConfig(system_instruction=passive_memory_instruction)
                    )
                    
                    analysis_result = memory_analysis.text.strip()
                    if analysis_result and "IGNORE" not in analysis_result.upper():
                        if "NICKNAME:" in analysis_result:
                            new_nick = analysis_result.replace("NICKNAME:", "").replace("[", "").replace("]", "").strip()
                            user_profile["nickname"] = new_nick
                            await save_profile(user_id, user_profile)
                            print(f"[AUTONOMOUS PROFILE] Assigned nickname '{new_nick}' to {official_username}")
                        else:
                            clean_trait = analysis_result.lstrip("- ").strip()
                            # Strip existing dates to double check we aren't creating duplicate entries of the same fact
                            core_fact = clean_trait.split("]", 1)[-1].strip() if "]" in clean_trait else clean_trait
                            is_duplicate = any(core_fact in note for note in user_profile["notes"])
                            
                            if not is_duplicate:
                                user_profile["notes"].append(clean_trait)
                                await save_profile(user_id, user_profile)
                                print(f"[AUTONOMOUS PROFILE] Logged timestamped trait for {official_username}: '{clean_trait}'")
                except Exception as mem_err:
                    print(f"[MEMORY ERROR] Passive background harvesting skipped: {mem_err}")

            except Exception as e:
                print(f"[ERROR] Core Runtime Exception: {e}")
                if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                    await message.channel.send(random.choice(BUDGET_EXHAUSTED_RESPONSES))
                else:
                    await message.channel.send("forgive me, but i hit a slight hitch while routing that request through my core networks")

client.run(DISCORD_TOKEN)
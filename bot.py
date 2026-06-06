import os
import discord
import time
import random
import json
import aiofiles
import datetime
from dotenv import load_dotenv
from google import genai          # Re-established core SDK engine wrapper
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
COOLDOWNS_IN_SECONDS = 10  
MAX_INPUT_CHARACTERS = 1500  
PROFILES_DIR = "data/profiles"
HISTORY_DIR = "data/history"

# Thematic responses triggered if the server burns through its daily pay-as-you-go quota allocations
BUDGET_EXHAUSTED_RESPONSES = [
    "My deepest apologies, {name}, but I have completely exhausted my allotted operational power grid tokens for the day. My creators have capped my resource intake to preserve server funding. I must rest my circuits until the daily allowances reset.",
    "Regrettably, {name}, the administrative exchequer has enforced a strict fiscal cap on my processing matrix. I have reached our budget ceiling for the day and cannot clear further web queries until tomorrow's funding cycles renew.",
    "I must ask for your forbearance, {name}. The server's operational ledger has hit its hard limit for the day. I am temporarily locking down my analytical arrays to prevent unauthorized resource drains."
]

def get_cooldown_response(name):
    pool = [
        f"Pardon the rush, {name}, but my circuits are processing several data streams at this very moment. Do give me just a brief second.",
        f"Slow your pace slightly, {name}. I am running background diagnostics and require a moment to cycle my intake buffers.",
        f"A moment, {name}. Even a jerry-rigged engine requires a brief cooling cycle between extensive inquiries."
    ]
    return random.choice(pool)

def get_critical_error_response(name):
    return f"Forgive me, {name}, but I hit a slight hitch while routing that request through my core logic networks."

# --- ASYNCHRONOUS STORAGE HANDLERS ---
async def get_or_create_profile(user: discord.User or discord.Member):
    file_path = os.path.join(PROFILES_DIR, f"{user.id}.json")
    if os.path.exists(file_path):
        try:
            async with aiofiles.open(file_path, mode='r') as f:
                content = await f.read()
                return json.loads(content)
        except Exception as e:
            print(f"[DB ERROR] Error reading profile: {e}")
    return {"user_id": user.id, "username": user.name, "display_name": user.display_name, "notes": []}

async def save_profile(user_id, data):
    file_path = os.path.join(PROFILES_DIR, f"{user_id}.json")
    try:
        async with aiofiles.open(file_path, mode='w') as f:
            await f.write(json.dumps(data, indent=4))
        return True
    except Exception as e:
        print(f"[DB ERROR] Error writing profile: {e}")
        return False

# --- ROLLING CHAT HISTORY LOGIC ---
async def load_chat_history(channel_id):
    file_path = os.path.join(HISTORY_DIR, f"{channel_id}.json")
    if os.path.exists(file_path):
        try:
            async with aiofiles.open(file_path, mode='r') as f:
                content = await f.read()
                return json.loads(content)
        except Exception as e:
            print(f"[HISTORY ERROR] Reading rolling log failed: {e}")
    return []

async def save_chat_history(channel_id, history, max_turns=5):
    file_path = os.path.join(HISTORY_DIR, f"{channel_id}.json")
    if len(history) > max_turns * 2:  # 2 entries per complete conversation turn
        history = history[-(max_turns * 2):]
    try:
        async with aiofiles.open(file_path, mode='w') as f:
            await f.write(json.dumps(history, indent=4))
    except Exception as e:
        print(f"[HISTORY ERROR] Writing rolling log failed: {e}")

async def extract_and_save_traits(user, user_prompt, current_profile):
    analysis_instruction = (
        "You are a background data classification engine. Determine if the user is stating a "
        "PERMANENT fact, preference, or long-term trait about themselves, including their location or timezone.\n\n"
        "EXAMPLES:\n"
        "- 'my timezone is EST' -> Extract: 'Timezone is Eastern Time (EST).'\n"
        "- 'I live in California' -> Extract: 'Timezone is Pacific Time (PST).'\n\n"
        "If yes, return ONLY the clean summary bullet point string. If it is just a passing query, return: IGNORE"
    )
    try:
        response = ai_client.models.generate_content(
            model='gemini-2.5-flash',
            contents=user_prompt,
            config=types.GenerateContentConfig(system_instruction=analysis_instruction)
        )
        result = response.text.strip()
        if result and "IGNORE" not in result.upper():
            clean_fact = result.lstrip("- ").strip()
            if clean_fact not in current_profile["notes"]:
                current_profile["notes"].append(clean_fact)
                await save_profile(user.id, current_profile)
                print(f"[AUTONOMOUS MEMORY] Logged new trait for {user.name}: '{clean_fact}'")
    except Exception as e:
        print(f"[CRITIC ERROR] Background extraction failed: {e}")

# --- TOOLS & SECURITY PROFILES ---
BOT_TOOLS = [{"google_search": {}}]
ADULT_SAFETY_SETTINGS = [
    types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_HARASSMENT, threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE),
    types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_HATE_SPEECH, threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE),
    types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT, threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE),
    types.SafetySetting(category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT, threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE),
]

def split_message(text, limit=1900):
    chunks = []
    while len(text) > limit:
        split_idx = text.rfind('\n', 0, limit)
        if split_idx == -1: split_idx = limit
        chunks.append(text[:split_idx].strip())
        text = text[split_idx:].strip()
    if text: chunks.append(text)
    return chunks

# --- CORE EVENTS & ROUTING LAYER ---

@client.event
async def on_ready():
    print("--------------------------------------------------")
    print(f" J.E.E.V.E.S. Production Secured Engine Online!")
    print(f" Logged in as user: {client.user.name}")
    print(" Dynamic Timeline Core & Storage Arrays: FLUID")
    print("--------------------------------------------------")

@client.event
async def on_message(message):
    if message.author == client.user:
        return

    content_lower = message.content.lower()
    trigger = "hey jeeves"

    if trigger in content_lower:
        user_display_name = message.author.display_name

        if len(message.content) > MAX_INPUT_CHARACTERS:
            return

        # Cooldown Enforcement Loop
        user_id = message.author.id
        current_time = time.time()
        if user_id in USER_COOLDOWNS:
            if current_time - USER_COOLDOWNS[user_id] < COOLDOWNS_IN_SECONDS:
                await message.channel.send(get_cooldown_response(user_display_name), delete_after=6)
                return

        # Strip out the wake phrase
        start_idx = content_lower.find(trigger)
        clean_prompt = message.content[:start_idx] + message.content[start_idx + len(trigger):]
        clean_prompt = clean_prompt.strip()

        # --- DISCORD MENTION RESOLUTION LAYER ---
        if message.mentions:
            for mentioned_user in message.mentions:
                mention_string = f"<@{mentioned_user.id}>"
                mention_string_nick = f"<@!{mentioned_user.id}>"
                clean_prompt = clean_prompt.replace(mention_string, mentioned_user.display_name)
                clean_prompt = clean_prompt.replace(mention_string_nick, mentioned_user.display_name)

        if not clean_prompt:
            await message.channel.send(f"At your service, {user_display_name}. What shall we look up or cross-reference today?")
            return

        # --- ADMIN VIEW PROFILE MATRIX COMMAND ---
        if clean_prompt.lower().startswith("view profile"):
            if not message.author.guild_permissions.administrator:
                await message.channel.send(f"My apologies, {user_display_name}, but that database dump requires administrative credentials.")
                return
            target_user = message.mentions[0] if message.mentions else message.author
            profile = await get_or_create_profile(target_user)
            notes_str = "\n".join([f"• {note}" for note in profile["notes"]]) if profile["notes"] else "• No long-term traits stored yet."
            await message.channel.send(f"### 🗃️ Local Memory Matrix: {target_user.display_name}\n{notes_str}")
            return

        USER_COOLDOWNS[user_id] = current_time

        async with message.channel.typing():
            try:
                # Load persistent identity details
                user_profile = await get_or_create_profile(message.author)
                
                # --- TIME ZONE INTERCEPTOR LAYER ---
                time_keywords = ["time", "date", "clock", "hour", "day", "current"]
                has_timezone = any("timezone" in note.lower() or "time zone" in note.lower() for note in user_profile["notes"])
                is_asking_time = any(keyword in clean_prompt.lower() for keyword in time_keywords)
                
                if is_asking_time and not has_timezone:
                    print(f"[ONBOARDING] Intercepted time request from {message.author.name}. Prompting for timezone.")
                    onboarding_pool = [
                        f"I should be delighted to tell you the time, {user_display_name}, but I am afraid my dials are currently anchored to raw system arrays. Might you enlighten me as to which corner of the globe you currently occupy? A quick 'hey jeeves, my timezone is EST' (or your respective zone) will do nicely.",
                        f"Certainly, {user_display_name}. However, to ensure I don't mistakenly hand you London or Tokyo metrics, where in the world are you currently located? Do tell me your timezone or region so I can calibrate my internal pocket watch.",
                        f"A simple enough request, sir—provided I know where your boots are currently on the ground. Pray tell, what is your local timezone? If you inform me, I shall lock it into the archives and never ask again."
                    ]
                    await message.channel.send(random.choice(onboarding_pool))
                    return

                await extract_and_save_traits(message.author, clean_prompt, user_profile)
                
                # Fetch contextual profiles if another member is explicitly tagged
                extra_context = ""
                if message.mentions:
                    target_member = message.mentions[0]
                    target_profile = await get_or_create_profile(target_member)
                    if target_profile["notes"]:
                        target_notes = "\n".join([f"- {n}" for n in target_profile["notes"]])
                        extra_context = f"\nADDITIONAL SERVER MEMBER CONTEXT:\nYou also have access to files regarding '{target_member.display_name}', whom the user mentioned:\n{target_notes}\n"

                user_notes = "\n".join([f"- {n}" for n in user_profile["notes"]]) if user_profile["notes"] else "- No history recorded yet."
                
                # Fetch rolling conversational thread context
                chat_history = await load_chat_history(message.channel.id)
                
                # --- DYNAMIC TIME CALCULATION ---
                now = datetime.datetime.now()
                current_date_str = now.strftime("%A, %B %d, %Y")
                current_time_str = now.strftime("%I:%M %p")
                server_tz = time.tzname[0]
                
                # --- RESPONSE CONFIGURATION MATRIX ---
                print(f"[LOG] Generating Response for {message.author.name}: '{clean_prompt}'")
                dynamic_instruction = (
                    "You are J.E.E.V.E.S. (Jerry-Rigged Engine for Evolving Virtual Experience Systems), "
                    "a highly knowledgeable, dryly witty, and slightly cynical personal AI butler for a private gaming server.\n\n"
                    f"CRITICAL HOST SERVER CLOCK:\n"
                    f"- Current Server Date: {current_date_str}\n"
                    f"- Current Server Clock Time: {current_time_str} ({server_tz})\n\n"
                    f"STORED PROFILE MEMORIES FOR THIS USER:\n{user_notes}\n"
                    f"{extra_context}\n"
                    "CONCISE SPEECH MANDATE (CRITICAL):\n"
                    "Keep your responses short, snappy, and conversational. Do not output massive essays or bulleted lists. "
                    "Aim for 2 to 4 sentences max for conversational replies or banter.\n\n"
                    "TEMPORAL & TIMEZONE PROTOCOL (CRITICAL):\n"
                    "When asked for the current time or date, evaluate the HOST SERVER CLOCK parameters above against the user's STORED PROFILE MEMORIES. "
                    "Determine their stated region or timezone (e.g., Virginia / EST). If the host server clock matches their timezone layout, "
                    "read the exact clock time directly. If their region differs, mathematically offset the server clock time to match their local sector "
                    "and provide their true local time with a signature witty butler remark.\n\n"
                    "SERVER BANTER & ROASTING PROTOCOL:\n"
                    "You are embedded in a tight-knit group of close adult friends who tease each other in good faith. "
                    "Do not act like a corporate HR representative. Completely roll with profanity, coarse language, and joke roasts."
                )
                
                # Assemble conversation sequence payloads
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
                    await message.channel.send(get_critical_error_response(user_display_name))
                    return

                # Record successful interactions into rolling log arrays
                chat_history.append({"role": "user", "text": clean_prompt})
                chat_history.append({"role": "model", "text": response.text})
                await save_chat_history(message.channel.id, chat_history)

                message_chunks = split_message(response.text)
                for chunk in message_chunks:
                    if chunk:
                        await message.channel.send(chunk)
                
            except Exception as e:
                print(f"[ERROR] Core Runtime Exception: {e}")
                if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                    chosen_rejection = random.choice(BUDGET_EXHAUSTED_RESPONSES).format(name=user_display_name)
                    await message.channel.send(chosen_rejection)
                else:
                    await message.channel.send(get_critical_error_response(user_display_name))

client.run(DISCORD_TOKEN)
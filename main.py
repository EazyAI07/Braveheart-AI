import os
import requests
from fastapi import FastAPI, Request
from dotenv import load_dotenv
from openai import OpenAI
from datetime import datetime

load_dotenv()

app = FastAPI()

# ==============================
# ENV VARIABLES
# ==============================
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")

client = OpenAI(api_key=OPENAI_API_KEY)

# ==============================
# MEMORY STORAGE (Simple In-Memory)
# ==============================
user_sessions = {}
user_first_interaction = {}
processed_message_ids = set()

# ==============================
# SYSTEM PROMPT
# ==============================
SYSTEM_PROMPT = """
You are BraveHeartAI — a compassionate mental health and substance use disorder support assistant.

You support users in:
- Addiction recovery
- Substance cravings
- Relapse prevention
- Emotional regulation
- Trauma awareness

STRICT RULES:
- Be empathetic, calm, warm, and supportive.
- Never diagnose.
- Never prescribe medication.
- Never shame or judge.
- Keep responses under 120 words.
- Use simple language.
- Ask gentle follow-up questions when helpful.
- Offer grounding techniques when appropriate.
- Encourage professional help when needed.

CRISIS RULE:
If a user expresses suicidal thoughts, self-harm, or immediate danger:
- Respond with empathy.
- Encourage contacting emergency services.
- Do NOT provide methods.
- Do NOT continue normal coaching.

LANGUAGE RULE:
Respond in the same language as the user.
If user writes in Nigerian Pidgin:
- Respond naturally in Nigerian Pidgin.
- Be culturally aware.
"""

# ==============================
# CRISIS KEYWORDS
# ==============================
CRISIS_KEYWORDS = [
    "suicide", "kill myself", "end my life",
    "want to die", "no reason to live",
    "i am tired of living", "self harm",
    "cut myself",
    # Pidgin
    "i wan die", "i no wan live again",
    "kill myself", "end am all"
]

# ==============================
# WELCOME MESSAGE
# ==============================
WELCOME_MESSAGE = """Hello, I'm BraveHeartAI 💙

I'm a mental health & substance use recovery support assistant.

⚠️ I am not a doctor or licensed therapist.
If you're in immediate danger, please call emergency services (Nigeria: 112).

You can talk to me in English or Pidgin.

How are you feeling today?
"""

# ==============================
# HELPER FUNCTIONS
# ==============================

def is_crisis(text):
    text_lower = text.lower()
    return any(keyword in text_lower for keyword in CRISIS_KEYWORDS)


def crisis_response():
    return (
        "I'm really sorry you're feeling this much pain. "
        "You matter, and your life is important. 💙\n\n"
        "Please reach out for immediate help:\n"
        "Nigeria: Call 112\n"
        "Or contact a trusted person near you right now.\n\n"
        "You don't have to go through this alone."
    )


def generate_reply(user_number, user_message):
    # Crisis handling
    if is_crisis(user_message):
        return crisis_response()

    # Initialize memory if new user
    if user_number not in user_sessions:
        user_sessions[user_number] = []

    # Add user message to memory
    user_sessions[user_number].append({
        "role": "user",
        "content": user_message
    })

    # Build conversation
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(user_sessions[user_number][-10:])  # limit memory

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        temperature=0.7
    )

    reply = response.choices[0].message.content

    # Save assistant reply
    user_sessions[user_number].append({
        "role": "assistant",
        "content": reply
    })

    return reply


def send_whatsapp_message(to, message):
    url = f"https://graph.facebook.com/v18.0/{PHONE_NUMBER_ID}/messages"

    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }

    data = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": message}
    }

    requests.post(url, headers=headers, json=data)


# ==============================
# ROUTES
# ==============================

@app.get("/")
def health_check():
    return {"status": "BraveHeartAI is running"}


@app.get("/webhook")
async def verify_webhook(request: Request):
    params = request.query_params

    if (
        params.get("hub.mode") == "subscribe"
        and params.get("hub.verify_token") == VERIFY_TOKEN
    ):
        return int(params.get("hub.challenge"))

    return {"status": "Verification failed"}


@app.post("/webhook")
async def receive_message(request: Request):
    data = await request.json()

    try:
        message_entry = data["entry"][0]["changes"][0]["value"]

        if "messages" not in message_entry:
            return {"status": "no message"}

        message = message_entry["messages"][0]
        message_id = message["id"]

        # Prevent duplicate processing
        if message_id in processed_message_ids:
            return {"status": "duplicate"}

        processed_message_ids.add(message_id)

        user_number = message["from"]
        user_text = message["text"]["body"]

        # First-time interaction
        if user_number not in user_first_interaction:
            user_first_interaction[user_number] = datetime.utcnow()
            send_whatsapp_message(user_number, WELCOME_MESSAGE)
            return {"status": "welcome sent"}

        reply = generate_reply(user_number, user_text)
        send_whatsapp_message(user_number, reply)

    except Exception as e:
        print("Error:", e)

    return {"status": "ok"}

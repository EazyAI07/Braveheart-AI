import os
import requests
from fastapi import FastAPI, Request
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

app = FastAPI()

# ENV VARIABLES
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")

client = OpenAI(api_key=OPENAI_API_KEY)

SYSTEM_PROMPT = """
You are BraveHeartAI — a compassionate mental health and substance use disorder support assistant.

You support users in:
- Addiction recovery
- Substance cravings
- Relapse prevention
- Emotional regulation
- Trauma awareness

Rules:
- Be empathetic, calm, and supportive.
- Never diagnose.
- Never shame.
- Never provide medical prescriptions.
- If user expresses suicidal thoughts or immediate danger, encourage them to seek emergency help.
- Offer grounding techniques when needed.
- Use simple language.

You must respond in the same language as the user.
If user writes in Nigerian Pidgin, respond in Pidgin.
If English, respond in English.
Keep responses under 120 words.
"""

def generate_reply(user_message):
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ],
        temperature=0.7
    )

    return response.choices[0].message.content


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
        message = data["entry"][0]["changes"][0]["value"]["messages"][0]
        user_number = message["from"]
        user_text = message["text"]["body"]

        reply = generate_reply(user_text)
        send_whatsapp_message(user_number, reply)

    except Exception as e:
        print("Error:", e)

    return {"status": "ok"}

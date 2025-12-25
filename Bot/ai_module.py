import aiohttp
import json
import os
import logging
from dotenv import load_dotenv

load_dotenv()

DEEPSEEK_API_KEY = os.getenv("CHUTES_API_TOKEN")
API_URL = "https://llm.chutes.ai/v1/chat/completions"

async def ask_deepseek_async(messages: list) -> str:
    # Валидация
    validated_messages = []
    for msg in messages:
        if not msg.get("content"):
            continue
        validated_messages.append({
            "role": msg.get("role", "user"),
            "content": str(msg["content"])
        })
    if not validated_messages:
        return "❗ Нет сообщений для отправки"

    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream"
    }

    payload = {
        "model": "deepseek-ai/DeepSeek-V3-0324",
        "messages": validated_messages,
        "stream": False,
        "temperature": 0.7,
        "max_tokens": 1024
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(API_URL, headers=headers, json=payload) as resp:
                if resp.status != 200:
                    return f"❌ Ошибка {resp.status}: {await resp.text()}"
                data = await resp.json()
                return data["choices"][0]["message"]["content"]
    except Exception as e:
        return f"⚠️ Ошибка запроса: {str(e)}"

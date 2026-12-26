import logging
import os
from fastapi import HTTPException
import requests
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
DEFAULT_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")

def generate(
    messages: List[Dict[str, str]], 
    model: str = DEFAULT_MODEL, 
    stream: bool = False, 
    json_mode: bool = False
) -> Dict[str, Any]:
    """
    Model-agnostic wrapper for OpenRouter API.
    """
    if not OPENROUTER_API_KEY:
        raise HTTPException(status_code=503, detail="AI is not configured on this server.")

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:8000",
        "X-Title": "TaskFlow AI",

    }
    
    payload = {
        "model": model,
        "messages": messages,
    }
    
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=30
        )
        if response.status_code == 429:
            raise HTTPException(status_code=429, detail="The AI service is rate limited. Try again shortly.")
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]
    except requests.Timeout:
        logging.warning("AI provider timed out")
        raise HTTPException(status_code=504, detail="The AI service timed out. Try again.")
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        logging.exception("AI provider request failed")
        raise HTTPException(status_code=502, detail="The AI service is unavailable. Try again shortly.")
    return {"content": content, "raw": data}

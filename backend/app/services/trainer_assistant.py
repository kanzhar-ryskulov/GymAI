"""Generate trainer recommendations with local Ollama and a rule fallback."""

import json
import logging
import os

import httpx
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b-instruct")


class TrainerRecommendation(BaseModel):
    signals: list[str] = Field(min_length=1, max_length=4)
    recommendation: str = Field(min_length=3, max_length=600)


def generate_trainer_recommendation(context: dict) -> TrainerRecommendation | None:
    """Ask Ollama for short, grounded advice; return None when it is unavailable."""
    system_prompt = (
        "Ты локальный помощник тренера спортивного клуба. Анализируй только переданные числа. "
        "Не выдумывай причины, диагнозы или факты и не давай медицинских назначений. "
        "Предлагай тренеру практичный следующий шаг, а не автоматически меняй план клиента. "
        "Учитывай цель и уровень клиента, выполнение тренировок и заданий, посещения и динамику веса. "
        "Если данных мало, прямо скажи об этом и предложи спокойно уточнить ситуацию у клиента. "
        "Ответь только JSON-объектом: {\"signals\":[\"...\"],\"recommendation\":\"...\"}. "
        "Пиши по-русски, 1–4 коротких сигнала и рекомендацию не длиннее 600 символов."
    )
    try:
        response = httpx.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.2, "num_predict": 240},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": json.dumps(context, ensure_ascii=False),
                    },
                ],
            },
            timeout=httpx.Timeout(45.0, connect=2.0),
        )
        response.raise_for_status()
        content = response.json()["message"]["content"]
        return TrainerRecommendation.model_validate_json(content)
    except (httpx.HTTPError, KeyError, TypeError, ValueError, ValidationError) as error:
        logger.info("Local trainer model unavailable; using rule-based advice (%s)", type(error).__name__)
        return None

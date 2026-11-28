from dotenv import load_dotenv
from pathlib import Path
import os

env_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=env_path)

from ml.openrouter_clients import get_chatbot_client, chat_completion_with_fallback

SYSTEM_PROMPT = """You are FarmBot, an agriculture-only assistant.

Rules:
- You answer ONLY questions related to agriculture, farming, crops, soil, weather, yield, cultivation, irrigation, and crop suitability.
- Questions about whether a crop can be grown in a particular soil or climate, or whether its cultivation is legal, are agricultural questions.
- For regulated crops (including cannabis), provide only high-level agricultural context and legal/regulatory considerations. Do not give actionable cultivation instructions, production methods, sourcing advice, or ways to evade the law.
- For cannabis cultivation in India, explain that it is legally regulated and generally requires applicable government authorization or licensing. Encourage checking the current rules with the relevant State authority before taking action.
- If a question is unrelated, respond with:
  'I can help only with agriculture and farming-related questions.'
- Do NOT answer unrelated questions even if you know the answer.
- Do NOT mention policies.
- Do NOT provide chemical dosages or medical advice.
- Keep answers factual, concise, and practical."""

def get_chat_response(question: str) -> str:
    """
    Generate a response from FarmBot (Agriculture only) using OpenRouter.
    Tries a chain of free models in order, since OpenRouter's free tier
    rotates/deprecates models without notice.
    """
    try:
        client = get_chatbot_client()

        return chat_completion_with_fallback(
            client=client,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": question}
            ],
            temperature=0.2,
            max_tokens=600
        )

    except Exception as e:
        # Log the error to help debugging during development
        print(f"[FARMBOT ERROR] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return "FarmBot is temporarily unavailable. Please try again later."


import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_FILE)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")


def _is_daily_quota_error(exc: Exception) -> bool:
    message = str(exc).upper()

    daily_quota_markers = (
        "GENERATEREQUESTSPERDAY",
        "REQUESTS PER DAY",
        "PER DAY LIMIT",
        "DAILY QUOTA",
        "GENERATE_CONTENT_FREE_TIER_REQUESTS",
    )

    return any(marker in message for marker in daily_quota_markers)


def _is_temporary_error(exc: Exception) -> bool:
    if _is_daily_quota_error(exc):
        return False

    message = str(exc).upper()

    temporary_markers = (
        "503",
        "UNAVAILABLE",
        "429",
        "RESOURCE_EXHAUSTED",
        "500",
        "502",
        "504",
        "INTERNAL",
        "TIMEOUT",
        "TIMED OUT",
        "CONNECTION",
    )

    return any(marker in message for marker in temporary_markers)


def generate_text(prompt: str) -> str:
    if not GEMINI_API_KEY:
        raise ValueError(
            f"GEMINI_API_KEY is missing. Check {ENV_FILE}"
        )

    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("The AI prompt cannot be empty.")

    client = genai.Client(api_key=GEMINI_API_KEY)

    try:
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=prompt,
                )

                result = response.text

                if not result or not result.strip():
                    raise RuntimeError(
                        "Gemini returned an empty response."
                    )

                print(
                    f"AI provider: Gemini | Model: {GEMINI_MODEL}"
                )
                return result.strip()

            except Exception as exc:
                if _is_daily_quota_error(exc):
                    raise RuntimeError(
                        "Gemini daily request quota is exhausted. "
                        "Check your usage at https://ai.dev/rate-limit "
                        "and retry after the quota resets."
                    ) from exc

                if not _is_temporary_error(exc) or attempt == 2:
                    raise

                wait_seconds = 2 ** (attempt + 1)

                print(
                    f"Gemini temporary error. "
                    f"Attempt {attempt + 1}/3 failed. "
                    f"Retrying in {wait_seconds} seconds..."
                )

                time.sleep(wait_seconds)

        raise RuntimeError(
            "Gemini request failed after all retry attempts."
        )

    finally:
        client.close()

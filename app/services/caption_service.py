import json
import logging
import re
from groq import Groq
from app.config import settings

logger = logging.getLogger(__name__)

MASTER_PROMPT = """You are a viral social media copywriter. Analyze the Instagram Reel's caption, creator, and metadata. Detect the emotional tone and produce ultra-short, punchy captions with vibe-matching emojis.

EMOJI MOOD GUIDE:
- Funny / Comedy / Sarcasm / Memes: 😂, 🤣, 💀, 😭
- Love / Romance / Couple / Wholesome: ❤️, 🥺, 🥰, ✨
- Hype / Gym / Fitness / Motivation: 🔥, ⚡, 💪, 🚀
- Shock / Relatable / Plot Twist: 👀, 🤯, 😳
- Aesthetic / Travel / Chill / Food: ✨, 🌿, ☕

STRICT CONSTRAINTS:
1. "x_text": Exactly ONE ultra-punchy line (under 80 characters). Hook + 1-2 mood emojis. No hashtag clutter, no generic AI phrases.
2. "youtube_title": Click-worthy short title (under 50 characters) + mood emoji + #Shorts.
3. "youtube_description": Exactly ONE brief sentence capturing the essence + creator credit (e.g. "Via @username").

Return ONLY a valid JSON object with keys "x_text", "youtube_title", and "youtube_description"."""

def _extract_json_from_response(text: str) -> dict:
    """Robust JSON extraction handling markdown blocks and reasoning text."""
    text = text.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        text = match.group(0)
    return json.loads(text)

def generate_reel_captions(
    original_caption: str = "",
    source_username: str = "",
    user_instructions: str = ""
) -> dict:
    """
    Calls Groq LLM to rewrite and shorten reel captions
    into structured, emotion-aligned JSON for X and YouTube Shorts.
    """
    content_seed = original_caption.strip()
    if not content_seed:
        if user_instructions.strip():
            content_seed = f"User instructions: {user_instructions.strip()}"
        else:
            raise ValueError(
                "Cannot generate caption: both original Instagram caption and user instructions are empty."
            )

    clean_first_line = content_seed.split("\n")[0].strip()
    if len(clean_first_line) > 120:
        clean_first_line = clean_first_line[:117] + "..."

    creator = source_username.strip() or "creator"

    if not settings.GROQ_API_KEY:
        logger.warning("GROQ_API_KEY is not set in .env. Using sanitized original caption as fallback.")
        return {
            "x_text": f"{clean_first_line} ✨",
            "youtube_title": f"{clean_first_line[:40]} #Shorts",
            "youtube_description": f"{clean_first_line}. Via @{creator}"
        }

    user_prompt = f"""Instagram Reel Details:
- Caption: {content_seed}
- Creator: @{creator}
- Custom Instructions: {user_instructions.strip() or 'None'}

Generate the JSON with emotion-accurate emojis."""

    client = Groq(api_key=settings.GROQ_API_KEY)
    model = settings.GROQ_MODEL or "openai/gpt-oss-20b"

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": MASTER_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.6,
            max_tokens=1500
        )

        content = response.choices[0].message.content
        data = _extract_json_from_response(content)

        x_text = data.get("x_text", "").strip()
        yt_title = data.get("youtube_title", "").strip()
        yt_desc = data.get("youtube_description", "").strip()

        # Guarantee #Shorts tag in youtube title
        if "#Shorts" not in yt_title and "#shorts" not in yt_title:
            yt_title = f"{yt_title} #Shorts"

        # Length constraints
        if len(x_text) > 280:
            x_text = x_text[:277] + "..."
        if len(yt_title) > 100:
            yt_title = yt_title[:97] + "..."

        return {
            "x_text": x_text or f"{clean_first_line} ✨",
            "youtube_title": yt_title or f"{clean_first_line[:40]} #Shorts",
            "youtube_description": yt_desc or f"{content_seed[:150]}. Via @{creator}"
        }
    except Exception as e:
        logger.warning(f"Groq API call encountered an error: {e}. Falling back to sanitized caption.")
        return {
            "x_text": f"{clean_first_line} ✨",
            "youtube_title": f"{clean_first_line[:40]} #Shorts",
            "youtube_description": f"{clean_first_line}. Via @{creator}"
        }

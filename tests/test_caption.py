import json
from unittest.mock import MagicMock, patch
import pytest

from app.services.caption_service import generate_reel_captions
from app.config import settings

def test_missing_caption_and_instructions_raises():
    with pytest.raises(ValueError, match="both original Instagram caption and user instructions are empty"):
        generate_reel_captions(original_caption="", source_username="test", user_instructions="")

@patch("app.services.caption_service.Groq")
def test_groq_json_parsing(mock_groq_class):
    mock_client = MagicMock()
    mock_groq_class.return_value = mock_client

    sample_json = {
        "x_text": "One super short caption 🚀",
        "youtube_title": "Catchy Short Title",
        "youtube_description": "A crisp description."
    }

    mock_response = MagicMock()
    mock_response.choices = [
        MagicMock(message=MagicMock(content=json.dumps(sample_json)))
    ]
    mock_client.chat.completions.create.return_value = mock_response

    with patch.object(settings, "GROQ_API_KEY", "mock_key"):
        result = generate_reel_captions(
            original_caption="Long original reel caption with stories",
            source_username="my_creator",
            user_instructions=""
        )

    assert result["x_text"] == "One super short caption 🚀"
    assert "Catchy Short Title" in result["youtube_title"]
    assert "#Shorts" in result["youtube_title"]
    assert result["youtube_description"] == "A crisp description."

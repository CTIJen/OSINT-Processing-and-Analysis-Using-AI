"""
Tests for story validation logic.
"""

import pytest
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

try:
    from threat_hunting_script_v2 import openai_validate_story, ValidatedStory
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from threat_hunting_script_v2 import openai_validate_story, ValidatedStory


class TestOpenAIValidateStory:
    """Tests for the openai_validate_story function."""
    
    def test_returns_validated_story_on_success(self, mock_openai_client, sample_feed_item):
        """Should return a ValidatedStory on successful validation."""
        threat_actors = ["APT28", "Lazarus Group"]
        article_text = "APT28 has been conducting phishing campaigns..."
        
        result = openai_validate_story(
            client=mock_openai_client,
            model="gpt-4.1-mini",
            max_output_tokens=5000,
            threat_actors=threat_actors,
            item=sample_feed_item,
            article_text=article_text,
            logger=None
        )
        
        assert result is not None
        assert isinstance(result, ValidatedStory)
        assert result.actor == "APT28"
        assert result.is_substantive is True
        assert result.confidence == 0.85
    
    def test_returns_none_on_json_decode_error(self, sample_feed_item):
        """Should return None when API returns invalid JSON."""
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_message = MagicMock()
        mock_message.content = "not valid json"
        mock_choice = MagicMock()
        mock_choice.message = mock_message
        mock_response.choices = [mock_choice]
        mock_client.chat.completions.create.return_value = mock_response
        
        result = openai_validate_story(
            client=mock_client,
            model="gpt-4.1-mini",
            max_output_tokens=5000,
            threat_actors=["APT28"],
            item=sample_feed_item,
            article_text="test article",
            logger=None
        )
        
        assert result is None
    
    def test_returns_none_on_api_error(self, sample_feed_item):
        """Should return None when API call fails."""
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = Exception("API error")
        
        result = openai_validate_story(
            client=mock_client,
            model="gpt-4.1-mini",
            max_output_tokens=5000,
            threat_actors=["APT28"],
            item=sample_feed_item,
            article_text="test article",
            logger=None
        )
        
        assert result is None
    
    def test_uses_rate_limiter_when_configured(self, mock_openai_client, sample_feed_item):
        """Should use rate limiter when one is configured."""
        with patch('threat_hunting_script_v2.get_rate_limiter') as mock_get_limiter:
            mock_limiter = MagicMock()
            mock_get_limiter.return_value = mock_limiter
            
            openai_validate_story(
                client=mock_openai_client,
                model="gpt-4.1-mini",
                max_output_tokens=5000,
                threat_actors=["APT28"],
                item=sample_feed_item,
                article_text="test article",
                logger=None
            )
            
            mock_limiter.acquire.assert_called_once()


class TestValidatedStoryDataclass:
    """Tests for the ValidatedStory dataclass."""
    
    def test_validated_story_fields(self, sample_validated_story):
        """ValidatedStory should have all required fields."""
        assert hasattr(sample_validated_story, 'id')
        assert hasattr(sample_validated_story, 'feed_name')
        assert hasattr(sample_validated_story, 'title')
        assert hasattr(sample_validated_story, 'link')
        assert hasattr(sample_validated_story, 'published')
        assert hasattr(sample_validated_story, 'is_substantive')
        assert hasattr(sample_validated_story, 'actor')
        assert hasattr(sample_validated_story, 'why_relevant')
        assert hasattr(sample_validated_story, 'ttps')
        assert hasattr(sample_validated_story, 'hunting_guidance')
        assert hasattr(sample_validated_story, 'confidence')
        assert hasattr(sample_validated_story, 'notes')

"""
Pytest configuration and shared fixtures for threat hunting script tests.
"""

import pytest
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))


@pytest.fixture
def mock_openai_client():
    """Mock OpenAI client for testing without API calls."""
    client = MagicMock()
    
    # Mock validation response
    validation_response = MagicMock()
    validation_message = MagicMock()
    validation_message.content = '''{
        "is_substantive": true,
        "actor": "APT28",
        "why_relevant": "Article discusses APT28 phishing campaign",
        "ttps": ["Spear phishing", "Credential harvesting"],
        "hunting_guidance": ["Monitor for suspicious emails", "Check authentication logs"],
        "confidence": 0.85,
        "notes": null
    }'''
    validation_choice = MagicMock()
    validation_choice.message = validation_message
    validation_response.choices = [validation_choice]
    
    # Mock dedup response
    dedup_response = MagicMock()
    dedup_message = MagicMock()
    dedup_message.content = '''{
        "clusters": [{
            "cluster_title": "APT28 Phishing Campaign",
            "actor": "APT28",
            "campaign_summary": "APT28 conducting phishing operations",
            "ttps": ["Spear phishing"],
            "hunting_guidance": ["Monitor email logs"],
            "sources": [{"title": "Test Article", "link": "https://example.com", "feed_name": "Test Feed", "published": "2025-01-01"}],
            "confidence": 0.85
        }]
    }'''
    dedup_choice = MagicMock()
    dedup_choice.message = dedup_message
    dedup_response.choices = [dedup_choice]
    
    client.chat.completions.create.return_value = validation_response
    
    return client


@pytest.fixture
def sample_feed_item():
    """Create a sample FeedItem for testing."""
    import datetime as dt
    from threat_hunting_script_v2 import FeedItem
    
    return FeedItem(
        feed_name="Test Feed",
        title="APT28 Launches New Phishing Campaign",
        link="https://example.com/article",
        published=dt.datetime(2025, 1, 15, 12, 0, 0),
        summary="APT28 has been observed conducting phishing attacks targeting government entities.",
        full_text_included=False
    )


@pytest.fixture
def sample_validated_story():
    """Create a sample ValidatedStory for testing."""
    from threat_hunting_script_v2 import ValidatedStory
    
    return ValidatedStory(
        id="abc123",
        feed_name="Test Feed",
        title="APT28 Phishing Campaign",
        link="https://example.com/article",
        published="2025-01-15T12:00:00Z",
        is_substantive=True,
        actor="APT28",
        why_relevant="Discusses APT28 phishing techniques",
        ttps=["Spear phishing", "Credential harvesting"],
        hunting_guidance=["Monitor email logs", "Check for suspicious attachments"],
        confidence=0.85,
        notes=None
    )


@pytest.fixture
def sample_config():
    """Sample configuration dictionary for testing."""
    return {
        "project": {
            "org_name": "Test Organization",
            "timezone": "UTC"
        },
        "openai": {
            "model": "gpt-4.1-mini",
            "max_output_tokens": 5000,
            "requests_per_minute": 60
        },
        "window_hours": 24,
        "threat_actors": ["APT28", "Lazarus Group", "FIN7"],
        "feeds": [
            {
                "name": "Test Feed",
                "url": "https://example.com/feed.xml"
            }
        ],
        "output": {
            "out_dir": "./out",
            "file_prefix": "daily_threat_intel"
        }
    }


@pytest.fixture
def empty_config():
    """Empty/minimal configuration for testing validation."""
    return {}


@pytest.fixture
def invalid_config():
    """Invalid configuration for testing validation errors."""
    return {
        "threat_actors": ["", "  ", None],  # Invalid actors
        "feeds": [{"name": "No URL Feed"}],  # Missing URL
        "window_hours": -5,  # Invalid negative
        "openai": {}  # Missing model
    }

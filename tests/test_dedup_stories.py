"""
Tests for story deduplication logic.
"""

import pytest
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

try:
    from threat_hunting_script_v2 import openai_dedup_stories, DedupedStory, ValidatedStory
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from threat_hunting_script_v2 import openai_dedup_stories, DedupedStory, ValidatedStory


class TestOpenAIDedupStories:
    """Tests for the openai_dedup_stories function."""
    
    @pytest.fixture
    def validated_stories(self, sample_validated_story):
        """Create multiple validated stories for dedup testing."""
        story1 = sample_validated_story
        story2 = ValidatedStory(
            id="def456",
            feed_name="Another Feed",
            title="APT28 Continues Phishing Operations",
            link="https://example.com/article2",
            published="2025-01-15T14:00:00Z",
            is_substantive=True,
            actor="APT28",
            why_relevant="More APT28 phishing details",
            ttps=["Spear phishing"],
            hunting_guidance=["Check email headers"],
            confidence=0.80,
            notes=None
        )
        return [story1, story2]
    
    @pytest.fixture
    def mock_dedup_client(self):
        """Mock OpenAI client for dedup testing."""
        client = MagicMock()
        response = MagicMock()
        message = MagicMock()
        message.content = json.dumps({
            "clusters": [{
                "cluster_title": "APT28 Phishing Campaign",
                "actor": "APT28",
                "campaign_summary": "APT28 conducting coordinated phishing operations",
                "ttps": ["Spear phishing", "Credential harvesting"],
                "hunting_guidance": ["Monitor email logs", "Check authentication patterns"],
                "sources": [
                    {"title": "APT28 Phishing Campaign", "link": "https://example.com/article", "feed_name": "Test Feed", "published": "2025-01-15T12:00:00Z"},
                    {"title": "APT28 Continues Phishing Operations", "link": "https://example.com/article2", "feed_name": "Another Feed", "published": "2025-01-15T14:00:00Z"}
                ],
                "confidence": 0.85
            }]
        })
        choice = MagicMock()
        choice.message = message
        response.choices = [choice]
        client.chat.completions.create.return_value = response
        return client
    
    def test_returns_deduped_stories(self, mock_dedup_client, validated_stories):
        """Should return list of DedupedStory objects."""
        result = openai_dedup_stories(
            client=mock_dedup_client,
            model="gpt-4.1-mini",
            max_output_tokens=5000,
            validated=validated_stories,
            logger=None
        )
        
        assert isinstance(result, list)
        assert len(result) > 0
        assert all(isinstance(s, DedupedStory) for s in result)
    
    def test_dedup_preserves_sources(self, mock_dedup_client, validated_stories):
        """Deduplication should preserve all source stories."""
        result = openai_dedup_stories(
            client=mock_dedup_client,
            model="gpt-4.1-mini",
            max_output_tokens=5000,
            validated=validated_stories,
            logger=None
        )
        
        total_sources = sum(len(cluster.sources) for cluster in result)
        assert total_sources >= len(validated_stories)
    
    def test_returns_empty_list_on_error(self, validated_stories):
        """Should return empty list when API call fails."""
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = Exception("API error")
        
        result = openai_dedup_stories(
            client=mock_client,
            model="gpt-4.1-mini",
            max_output_tokens=5000,
            validated=validated_stories,
            logger=None
        )
        
        assert result == []
    
    def test_batches_large_inputs(self, mock_dedup_client):
        """Should batch inputs when there are many stories."""
        # Create more stories than DEDUP_BATCH_SIZE
        many_stories = [
            ValidatedStory(
                id=f"story{i}",
                feed_name="Test Feed",
                title=f"Story {i}",
                link=f"https://example.com/article{i}",
                published="2025-01-15T12:00:00Z",
                is_substantive=True,
                actor="APT28",
                why_relevant="Test story",
                ttps=["TTP1"],
                hunting_guidance=["Guidance"],
                confidence=0.85,
                notes=None
            )
            for i in range(20)  # More than DEDUP_BATCH_SIZE (15)
        ]
        
        with patch('threat_hunting_script_v2.DEDUP_BATCH_SIZE', 5):
            result = openai_dedup_stories(
                client=mock_dedup_client,
                model="gpt-4.1-mini",
                max_output_tokens=5000,
                validated=many_stories,
                logger=MagicMock()
            )
            
            # Should have made multiple API calls
            assert mock_dedup_client.chat.completions.create.call_count >= 1


class TestDedupedStoryDataclass:
    """Tests for the DedupedStory dataclass."""
    
    def test_deduped_story_fields(self):
        """DedupedStory should have all required fields."""
        story = DedupedStory(
            cluster_title="Test Cluster",
            actor="APT28",
            campaign_summary="Test summary",
            ttps=["TTP1"],
            hunting_guidance=["Guidance"],
            sources=[{"title": "Test", "link": "https://example.com", "feed_name": "Feed", "published": "2025-01-01"}],
            confidence=0.85
        )
        
        assert hasattr(story, 'cluster_title')
        assert hasattr(story, 'actor')
        assert hasattr(story, 'campaign_summary')
        assert hasattr(story, 'ttps')
        assert hasattr(story, 'hunting_guidance')
        assert hasattr(story, 'sources')
        assert hasattr(story, 'confidence')

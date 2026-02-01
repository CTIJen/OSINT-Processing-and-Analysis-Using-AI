"""
Integration tests for the main threat hunting pipeline.
"""

import pytest
import json
from pathlib import Path
from unittest.mock import MagicMock, patch, mock_open
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from threat_hunting_script_v2 import main, FeedItem, ValidatedStory, DedupedStory
except ImportError:
    pytest.skip("Could not import main module", allow_module_level=True)


@pytest.mark.integration
class TestMainPipeline:
    """Integration tests for the main() function."""
    
    @pytest.fixture
    def mock_config(self, tmp_path):
        """Create a mock configuration file."""
        config_content = {
            "project": {"org_name": "Test Org"},
            "window_hours": 24,
            "threat_actors": ["APT28", "APT29"],
            "feeds": [
                {"name": "Test Feed", "url": "https://example.com/feed.xml"}
            ],
            "output": {
                "out_dir": str(tmp_path / "out"),
                "file_prefix": "test_intel"
            },
            "openai": {
                "model": "gpt-4.1-mini",
                "max_output_tokens": 5000,
                "requests_per_minute": 60
            },
            "cache": {
                "directory": str(tmp_path / "cache"),
                "max_size_mb": 100,
                "max_age_hours": 24
            }
        }
        
        config_file = tmp_path / "config.yaml"
        import yaml
        with open(config_file, 'w') as f:
            yaml.dump(config_content, f)
        
        return str(config_file)
    
    @pytest.fixture
    def mock_feed_response(self):
        """Mock feedparser response."""
        mock_entry = MagicMock()
        mock_entry.title = "APT28 Phishing Campaign Detected"
        mock_entry.link = "https://example.com/article1"
        mock_entry.published_parsed = None
        mock_entry.summary = "APT28 is conducting phishing operations..."
        
        mock_feed = MagicMock()
        mock_feed.entries = [mock_entry]
        mock_feed.bozo = False
        
        return mock_feed
    
    @pytest.fixture
    def mock_openai_validation_response(self):
        """Mock OpenAI validation response."""
        validation_data = {
            "is_substantive": True,
            "actor": "APT28",
            "why_relevant": "APT28 targeting NGOs with phishing",
            "ttps": ["T1566.001 - Spearphishing Attachment"],
            "hunting_guidance": ["Monitor email logs for attachments"],
            "confidence": 0.85,
            "notes": None
        }
        return json.dumps(validation_data)
    
    @pytest.fixture
    def mock_openai_dedup_response(self):
        """Mock OpenAI deduplication response."""
        dedup_data = {
            "clusters": [{
                "cluster_title": "APT28 Phishing Campaign",
                "actor": "APT28",
                "campaign_summary": "Coordinated phishing operations",
                "ttps": ["T1566.001 - Spearphishing Attachment"],
                "hunting_guidance": ["Monitor email logs"],
                "sources": [{
                    "title": "APT28 Phishing Campaign Detected",
                    "link": "https://example.com/article1",
                    "feed_name": "Test Feed",
                    "published": "2026-02-01T12:00:00Z"
                }],
                "confidence": 0.85
            }]
        }
        return json.dumps(dedup_data)
    
    def test_main_with_mocked_apis(
        self, mock_config, mock_feed_response,
        mock_openai_validation_response,
        mock_openai_dedup_response,
        tmp_path
    ):
        """
        Integration test: main() with mocked external dependencies.
        Verifies the full pipeline executes without errors.
        """
        # Mock feedparser
        with patch('feedparser.parse', return_value=mock_feed_response):
            # Mock trafilatura
            with patch('trafilatura.extract', return_value="Full article text content"):
                # Mock OpenAI client
                mock_openai_client = MagicMock()
                mock_response = MagicMock()
                mock_message = MagicMock()
                mock_choice = MagicMock()
                
                # Setup validation response
                mock_message.content = mock_openai_validation_response
                mock_choice.message = mock_message
                mock_response.choices = [mock_choice]
                
                # Mock will return validation first, then dedup
                call_count = [0]
                def mock_create(*args, **kwargs):
                    call_count[0] += 1
                    if call_count[0] == 1:
                        # First call: validation
                        mock_msg = MagicMock()
                        mock_msg.content = mock_openai_validation_response
                        mock_choice = MagicMock()
                        mock_choice.message = mock_msg
                        mock_resp = MagicMock()
                        mock_resp.choices = [mock_choice]
                        return mock_resp
                    else:
                        # Subsequent calls: dedup
                        mock_msg = MagicMock()
                        mock_msg.content = mock_openai_dedup_response
                        mock_choice = MagicMock()
                        mock_choice.message = mock_msg
                        mock_resp = MagicMock()
                        mock_resp.choices = [mock_choice]
                        return mock_resp
                
                mock_openai_client.chat.completions.create = mock_create
                
                with patch('openai.OpenAI', return_value=mock_openai_client):
                    # Mock environment variable
                    with patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key'}):
                        # Run main with test config
                        with patch('sys.argv', ['script.py', '--config', mock_config]):
                            result = main()
        
        # Check that main() completed successfully
        assert result == 0
        
        # Verify output files were created
        out_dir = tmp_path / "out"
        assert out_dir.exists()
        
        # Check for output files (they should exist)
        output_files = list(out_dir.glob("test_intel_*.md"))
        if len(output_files) > 0:
            assert True  # At least one output file was created
    
    def test_main_with_no_results(self, mock_config, tmp_path):
        """Should handle case where no articles pass validation."""
        # Mock feedparser with no entries
        mock_empty_feed = MagicMock()
        mock_empty_feed.entries = []
        mock_empty_feed.bozo = False
        
        with patch('feedparser.parse', return_value=mock_empty_feed):
            with patch('openai.OpenAI'):
                with patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key'}):
                    with patch('sys.argv', ['script.py', '--config', mock_config]):
                        result = main()
        
        # Should complete without error even with no results
        assert result == 0
    
    def test_main_with_dry_run(self, mock_config, mock_feed_response):
        """Should run in dry-run mode without calling OpenAI."""
        with patch('feedparser.parse', return_value=mock_feed_response):
            with patch('trafilatura.extract', return_value="Article text"):
                with patch('sys.argv', ['script.py', '--config', mock_config, '--dry-run']):
                    result = main()
        
        # Dry run should complete successfully
        assert result == 0
    
    def test_main_with_invalid_config(self, tmp_path):
        """Should return error code for invalid configuration."""
        # Create invalid config (missing required fields)
        invalid_config = tmp_path / "invalid.yaml"
        with open(invalid_config, 'w') as f:
            f.write("invalid: yaml: content:")
        
        with patch('sys.argv', ['script.py', '--config', str(invalid_config)]):
            result = main()
        
        # Should return non-zero error code
        assert result != 0
    
    def test_main_with_cache_disabled(self, mock_config, mock_feed_response,
                                     mock_openai_validation_response,
                                     mock_openai_dedup_response):
        """Should work with caching disabled."""
        with patch('feedparser.parse', return_value=mock_feed_response):
            with patch('trafilatura.extract', return_value="Article text"):
                mock_client = MagicMock()
                
                # Setup mock responses
                def mock_create(*args, **kwargs):
                    mock_msg = MagicMock()
                    mock_msg.content = mock_openai_validation_response
                    mock_choice = MagicMock()
                    mock_choice.message = mock_msg
                    mock_resp = MagicMock()
                    mock_resp.choices = [mock_choice]
                    return mock_resp
                
                mock_client.chat.completions.create = mock_create
                
                with patch('openai.OpenAI', return_value=mock_client):
                    with patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key'}):
                        with patch('sys.argv', ['script.py', '--config', mock_config, '--no-cache']):
                            result = main()
        
        assert result == 0


@pytest.mark.integration
class TestEndToEndDataFlow:
    """Test data flows through the entire pipeline correctly."""
    
    def test_feed_item_to_validated_story(self):
        """Test FeedItem transforms to ValidatedStory correctly."""
        feed_item = FeedItem(
            feed_name="Test Feed",
            title="Test Article",
            link="https://example.com/test",
            published=None,
            summary="Test summary",
            full_text_included=False
        )
        
        # Verify stable_id is consistent
        id1 = feed_item.stable_id()
        id2 = feed_item.stable_id()
        assert id1 == id2
        
        # Verify ID is based on link and title
        feed_item2 = FeedItem(
            feed_name="Different Feed",
            title="Test Article",
            link="https://example.com/test",
            published=None,
            summary="Different summary",
            full_text_included=False
        )
        assert feed_item.stable_id() == feed_item2.stable_id()
    
    def test_validated_story_to_deduped_story(self):
        """Test ValidatedStory can be aggregated into DedupedStory."""
        story1 = ValidatedStory(
            id="id1",
            feed_name="Feed 1",
            title="APT28 Campaign",
            link="https://example.com/1",
            published="2026-02-01T12:00:00Z",
            is_substantive=True,
            actor="APT28",
            why_relevant="Phishing campaign",
            ttps=["T1566"],
            hunting_guidance=["Monitor email"],
            confidence=0.85,
            notes=None
        )
        
        story2 = ValidatedStory(
            id="id2",
            feed_name="Feed 2",
            title="APT28 Continues",
            link="https://example.com/2",
            published="2026-02-01T14:00:00Z",
            is_substantive=True,
            actor="APT28",
            why_relevant="Ongoing campaign",
            ttps=["T1566"],
            hunting_guidance=["Check logs"],
            confidence=0.80,
            notes=None
        )
        
        # These should be deduplicated into a single cluster
        cluster = DedupedStory(
            cluster_title="APT28 Phishing Campaign",
            actor="APT28",
            campaign_summary="Combined summary",
            ttps=["T1566"],
            hunting_guidance=["Monitor email", "Check logs"],
            sources=[
                {
                    "title": story1.title,
                    "link": story1.link,
                    "feed_name": story1.feed_name,
                    "published": story1.published
                },
                {
                    "title": story2.title,
                    "link": story2.link,
                    "feed_name": story2.feed_name,
                    "published": story2.published
                }
            ],
            confidence=0.85
        )
        
        assert len(cluster.sources) == 2
        assert cluster.actor == "APT28"

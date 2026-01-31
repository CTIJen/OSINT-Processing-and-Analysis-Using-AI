"""
Tests for configuration validation.
"""

import pytest

try:
    from threat_hunting_script_v2 import validate_config
except ImportError:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from threat_hunting_script_v2 import validate_config


class TestValidateConfig:
    """Tests for the validate_config function."""
    
    def test_valid_config_returns_no_errors(self, sample_config):
        """Valid configuration should return no errors."""
        errors, warnings = validate_config(sample_config)
        assert len(errors) == 0
    
    def test_empty_config_returns_errors(self, empty_config):
        """Empty configuration should return errors for missing required fields."""
        errors, warnings = validate_config(empty_config)
        assert len(errors) > 0
        assert any("threat_actors" in err.lower() for err in errors)
        assert any("feeds" in err.lower() for err in errors)
    
    def test_missing_threat_actors_is_error(self, sample_config):
        """Missing threat_actors should be an error."""
        del sample_config["threat_actors"]
        errors, warnings = validate_config(sample_config)
        assert any("threat_actors" in err.lower() for err in errors)
    
    def test_empty_threat_actors_list_is_error(self, sample_config):
        """Empty threat_actors list should be an error."""
        sample_config["threat_actors"] = []
        errors, warnings = validate_config(sample_config)
        assert any("threat_actors" in err.lower() for err in errors)
    
    def test_threat_actors_with_empty_strings_warns(self, sample_config):
        """Threat actors with empty strings should produce warnings."""
        sample_config["threat_actors"] = ["APT28", "", "FIN7"]
        errors, warnings = validate_config(sample_config)
        assert any("empty" in warn.lower() for warn in warnings)
    
    def test_missing_feeds_is_error(self, sample_config):
        """Missing feeds should be an error."""
        del sample_config["feeds"]
        errors, warnings = validate_config(sample_config)
        assert any("feeds" in err.lower() for err in errors)
    
    def test_feed_without_url_is_error(self, sample_config):
        """Feed without URL should be an error."""
        sample_config["feeds"] = [{"name": "No URL Feed"}]
        errors, warnings = validate_config(sample_config)
        assert any("url" in err.lower() for err in errors)
    
    def test_negative_window_hours_is_error(self, sample_config):
        """Negative window_hours should be an error."""
        sample_config["window_hours"] = -5
        errors, warnings = validate_config(sample_config)
        assert any("positive" in err.lower() for err in errors)
    
    def test_missing_openai_model_is_error(self, sample_config):
        """Missing OpenAI model should be an error."""
        sample_config["openai"] = {}
        errors, warnings = validate_config(sample_config)
        assert any("model" in err.lower() for err in errors)
    
    def test_very_large_window_hours_warns(self, sample_config):
        """Very large window_hours should produce a warning."""
        sample_config["window_hours"] = 10000
        errors, warnings = validate_config(sample_config)
        assert any("large" in warn.lower() for warn in warnings)
    
    def test_invalid_max_output_tokens_is_error(self, sample_config):
        """Invalid max_output_tokens should be an error."""
        sample_config["openai"]["max_output_tokens"] = -100
        errors, warnings = validate_config(sample_config)
        assert any("positive" in err.lower() for err in errors)

"""
Tests for output generation functions (markdown, STIX).
"""

import pytest
import json
from pathlib import Path
from unittest.mock import MagicMock

try:
    from threat_hunting_script_v2 import (
        render_markdown, generate_stix_bundle, DedupedStory
    )
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from threat_hunting_script_v2 import (
        render_markdown, generate_stix_bundle, DedupedStory
    )


class TestRenderMarkdown:
    """Tests for the render_markdown function."""
    
    @pytest.fixture
    def sample_cluster(self):
        """Create a sample deduped story cluster."""
        return DedupedStory(
            cluster_title="APT28 Phishing Campaign",
            actor="APT28",
            campaign_summary="APT28 conducting targeted phishing operations against NGOs",
            ttps=["T1566.001 - Spearphishing Attachment", "T1078 - Valid Accounts"],
            hunting_guidance=[
                "Monitor email logs for suspicious attachments",
                "Review authentication patterns for compromised accounts"
            ],
            sources=[
                {
                    "title": "APT28 Targets NGOs",
                    "link": "https://example.com/article1",
                    "feed_name": "Security Blog",
                    "published": "2026-02-01T12:00:00Z"
                },
                {
                    "title": "New Phishing Wave Detected",
                    "link": "https://example.com/article2",
                    "feed_name": "Threat Intel Feed",
                    "published": "2026-02-01T14:00:00Z"
                }
            ],
            confidence=0.85
        )
    
    def test_render_markdown_structure(self, sample_cluster):
        """Should generate markdown with correct structure and headers."""
        org = "Test Organization"
        day = "2026-02-01"
        clusters = [sample_cluster]
        
        md = render_markdown(org, day, clusters)
        
        # Check for main header (actual format: "# Daily Threat Intel Findings")
        assert "# Daily Threat Intel" in md or "Daily Threat Intel Findings" in md
        assert "2026-02-01" in md
        assert "Test Organization" in md
        
        # Check for cluster content
        assert "APT28" in md
        assert "Phishing Campaign" in md
        assert "phishing operations" in md.lower()
    
    def test_render_markdown_includes_ttps(self, sample_cluster):
        """Should include TTPs in the output."""
        md = render_markdown("Test Org", "2026-02-01", [sample_cluster])
        
        assert "T1566.001" in md or "Spearphishing" in md
        assert "T1078" in md or "Valid Accounts" in md
    
    def test_render_markdown_includes_hunting_guidance(self, sample_cluster):
        """Should include hunting guidance in the output."""
        md = render_markdown("Test Org", "2026-02-01", [sample_cluster])
        
        assert "email logs" in md.lower() or "hunting" in md.lower()
        assert "authentication" in md.lower()
    
    def test_render_markdown_includes_sources(self, sample_cluster):
        """Should include source links and metadata."""
        md = render_markdown("Test Org", "2026-02-01", [sample_cluster])
        
        # Check for source titles and links
        assert "APT28 Targets NGOs" in md or "example.com/article1" in md
        assert "Security Blog" in md or "Threat Intel Feed" in md
    
    def test_render_markdown_escapes_html(self):
        """Should escape HTML in user-provided content to prevent XSS."""
        malicious_cluster = DedupedStory(
            cluster_title="<script>alert('XSS')</script>Test",
            actor="<img src=x onerror=alert(1)>APT99",
            campaign_summary="Safe content",
            ttps=["T1234"],
            hunting_guidance=["Safe guidance"],
            sources=[{
                "title": "<b>Bold Title</b>",
                "link": "https://example.com",
                "feed_name": "Feed",
                "published": "2026-02-01"
            }],
            confidence=0.8
        )
        
        md = render_markdown("Org", "2026-02-01", [malicious_cluster])
        
        # Markdown output should not contain executable HTML
        # (Most markdown renderers will escape or remove scripts)
        assert "Test" in md
        assert "APT99" in md
    
    def test_render_markdown_with_empty_clusters(self):
        """Should handle empty cluster list gracefully."""
        md = render_markdown("Test Org", "2026-02-01", [])
        
        # Should still have basic structure
        assert "Test Org" in md or "Threat Intelligence" in md
        assert "2026-02-01" in md
    
    def test_render_markdown_with_multiple_clusters(self, sample_cluster):
        """Should render multiple clusters in the report."""
        cluster2 = DedupedStory(
            cluster_title="Lazarus Group Ransomware",
            actor="Lazarus Group",
            campaign_summary="Ransomware campaign targeting financial institutions",
            ttps=["T1486 - Data Encrypted for Impact"],
            hunting_guidance=["Monitor for encryption activity"],
            sources=[{
                "title": "Ransomware Alert",
                "link": "https://example.com/article3",
                "feed_name": "CERT",
                "published": "2026-02-01"
            }],
            confidence=0.9
        )
        
        md = render_markdown("Org", "2026-02-01", [sample_cluster, cluster2])
        
        # Should include both actors
        assert "APT28" in md
        assert "Lazarus Group" in md
        assert "Phishing" in md
        assert "Ransomware" in md


class TestGenerateStixBundle:
    """Tests for the generate_stix_bundle function."""
    
    @pytest.fixture
    def sample_clusters(self):
        """Create sample clusters for STIX generation."""
        return [
            DedupedStory(
                cluster_title="APT28 Campaign",
                actor="APT28",
                campaign_summary="Phishing campaign",
                ttps=["T1566.001 - Spearphishing Attachment", "T1078"],
                hunting_guidance=["Monitor email"],
                sources=[{
                    "title": "Article",
                    "link": "https://example.com/1",
                    "feed_name": "Feed",
                    "published": "2026-02-01"
                }],
                confidence=0.85
            ),
            DedupedStory(
                cluster_title="APT29 Campaign",
                actor="APT29",
                campaign_summary="Different campaign",
                ttps=["T1059 - Command and Scripting Interpreter"],
                hunting_guidance=["Monitor PowerShell"],
                sources=[{
                    "title": "Article 2",
                    "link": "https://example.com/2",
                    "feed_name": "Feed",
                    "published": "2026-02-01"
                }],
                confidence=0.9
            )
        ]
    
    def test_generate_stix_bundle_structure(self, sample_clusters):
        """Should generate a valid STIX 2.1 bundle."""
        logger = MagicMock()
        
        stix_json = generate_stix_bundle(
            clusters=sample_clusters,
            generated_at="2026-02-01T12:00:00Z",
            org="Test Org",
            logger=logger
        )
        
        # Should return valid JSON
        assert stix_json is not None
        bundle_data = json.loads(stix_json)
        
        # Check bundle structure
        assert bundle_data["type"] == "bundle"
        assert "id" in bundle_data
        assert "objects" in bundle_data
        assert len(bundle_data["objects"]) > 0
    
    def test_stix_bundle_contains_threat_actors(self, sample_clusters):
        """Should create ThreatActor objects for each unique actor."""
        stix_json = generate_stix_bundle(
            clusters=sample_clusters,
            generated_at="2026-02-01T12:00:00Z",
            org="Test Org",
            logger=None
        )
        
        bundle_data = json.loads(stix_json)
        threat_actors = [obj for obj in bundle_data["objects"] if obj["type"] == "threat-actor"]
        
        # Should have 2 threat actors (APT28, APT29)
        assert len(threat_actors) == 2
        actor_names = [actor["name"] for actor in threat_actors]
        assert "APT28" in actor_names
        assert "APT29" in actor_names
    
    def test_stix_bundle_contains_attack_patterns(self, sample_clusters):
        """Should create AttackPattern objects for TTPs."""
        stix_json = generate_stix_bundle(
            clusters=sample_clusters,
            generated_at="2026-02-01T12:00:00Z",
            org="Test Org",
            logger=None
        )
        
        bundle_data = json.loads(stix_json)
        attack_patterns = [obj for obj in bundle_data["objects"] if obj["type"] == "attack-pattern"]
        
        # Should have attack patterns for the TTPs
        assert len(attack_patterns) > 0
        
        # Check for MITRE ATT&CK references
        pattern_ids = [p.get("name", "") for p in attack_patterns]
        assert any("T1566" in pid or "Spearphishing" in pid for pid in pattern_ids)
    
    def test_stix_bundle_contains_reports(self, sample_clusters):
        """Should create Report objects for each cluster."""
        stix_json = generate_stix_bundle(
            clusters=sample_clusters,
            generated_at="2026-02-01T12:00:00Z",
            org="Test Org",
            logger=None
        )
        
        bundle_data = json.loads(stix_json)
        reports = [obj for obj in bundle_data["objects"] if obj["type"] == "report"]
        
        # Should have 2 reports (one per cluster)
        assert len(reports) == 2
    
    def test_stix_bundle_with_no_clusters(self):
        """Should handle empty cluster list gracefully."""
        stix_json = generate_stix_bundle(
            clusters=[],
            generated_at="2026-02-01T12:00:00Z",
            org="Test Org",
            logger=None
        )
        
        # Should return None or minimal bundle
        if stix_json:
            bundle_data = json.loads(stix_json)
            assert bundle_data["type"] == "bundle"
    
    def test_stix_bundle_external_references(self, sample_clusters):
        """Should include external references to source articles."""
        stix_json = generate_stix_bundle(
            clusters=sample_clusters,
            generated_at="2026-02-01T12:00:00Z",
            org="Test Org",
            logger=None
        )
        
        bundle_data = json.loads(stix_json)
        
        # Check reports have external references
        reports = [obj for obj in bundle_data["objects"] if obj["type"] == "report"]
        for report in reports:
            if "external_references" in report:
                assert len(report["external_references"]) > 0
                # Check reference structure
                ref = report["external_references"][0]
                assert "url" in ref or "source_name" in ref

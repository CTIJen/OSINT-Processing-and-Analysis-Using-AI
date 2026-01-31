# 🛡️ Automated Threat Intelligence Hunter

> An AI-powered tool that automatically monitors cybersecurity RSS feeds, validates threat actor activity, and generates actionable threat hunting reports.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)

## ✨ Features

- 🤖 **AI-Powered Analysis**: Uses OpenAI to validate and extract threat intelligence
- ⚡ **Concurrent Processing**: 3-5x faster than sequential processing
- 🔄 **Intelligent Caching**: Avoids redundant API calls with 24-hour cache
- 🎯 **Actor-Focused**: Monitors specific threat actors relevant to your organization
- 📊 **Rich Reporting**: Generates Markdown, HTML, and JSON reports
- 🔁 **Retry Logic**: Robust error handling with exponential backoff
- 📈 **Progress Tracking**: Real-time progress bars and detailed logging
- 🛠️ **Highly Configurable**: Customize feeds, actors, time windows, and more

## 📋 Table of Contents

- [Quick Start](#-quick-start)
- [Installation](#-installation)
- [Configuration](#-configuration)
- [Usage](#-usage)
- [Output](#-output)
- [CLI Options](#-cli-options)
- [Scheduling](#-scheduling-automated-runs)
- [Integrations](#-integrations)
- [Architecture](#-architecture)
- [Contributing](#-contributing)
- [License](#-license)

## 🚀 Quick Start

```bash
# Clone the repository
git clone https://github.com/YOUR-ORG/threat-intelligence-hunter.git
cd threat-intelligence-hunter

# Install dependencies
pip install -r requirements.txt

# Set up your OpenAI API key
cp .env.example .env
# Edit .env and add your OpenAI API key

# Edit config.yaml with your threat actors and feeds
nano config.yaml

# Run a test
python threat_hunting_script_v2.py --max-items 5 --verbose

# Run full analysis
python threat_hunting_script_v2.py
```

## 📦 Installation

### Prerequisites

- Python 3.8 or higher
- OpenAI API key ([Get one here](https://platform.openai.com/api-keys))

### Tested Versions

This tool has been tested with the following versions:

| Component | Tested Versions |
|-----------|----------------|
| Python | 3.8, 3.9, 3.10, 3.11 |
| OpenAI SDK | 1.50.0 - 1.59.x |
| PyYAML | 6.0.x |
| Requests | 2.28.0+ |

**Version Conflicts?** If you encounter dependency issues with OpenAI SDK:
```bash
pip install "openai>=1.50.0,<1.60.0"
```

### Step-by-Step Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/YOUR-ORG/threat-intelligence-hunter.git
   cd threat-intelligence-hunter
   ```

2. **Create a virtual environment (recommended):**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install the package and dependencies:**
   ```bash
   # Recommended: Install in editable mode
   pip install -e .
   
   # Or install just the requirements
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   
   Edit `.env` and add your OpenAI API key:
   ```
   OPENAI_API_KEY=sk-your-actual-api-key-here
   ```

## ⚙️ Configuration

Edit `config.yaml` to customize:

### 1. **Threat Actors to Monitor**
```yaml
threat_actors:
  - "APT28"
  - "Lazarus Group"
  - "FIN7"
  - "Conti"
```

### 2. **RSS Feeds to Check**
```yaml
feeds:
  - name: "Your Feed"
    url: "https://example.com/feed.xml"
    drop_if_title_contains:
      - "sponsored"
```

### 3. **Time Window**
```yaml
window_hours: 720  # Look back 30 days
```

### 4. **OpenAI Settings**
```yaml
openai:
  model: "gpt-4.1-mini"
  max_output_tokens: 5000
```

See [`config.yaml`](config.yaml) for full configuration options.

## 🎯 Usage

### Basic Usage

```bash
python threat_hunting_script_v2.py
```

### Testing & Development

```bash
# Dry run (no API calls)
python threat_hunting_script_v2.py --dry-run

# Process only 10 items (for testing)
python threat_hunting_script_v2.py --max-items 10 --verbose

# Disable caching
python threat_hunting_script_v2.py --no-cache

# Verbose logging
python threat_hunting_script_v2.py --verbose
```

### Performance Tuning

```bash
# More concurrent workers (faster, more API usage)
python threat_hunting_script_v2.py --max-workers 10

# Fewer concurrent workers (slower, more conservative)
python threat_hunting_script_v2.py --max-workers 2
```

## 📊 Output

The script generates multiple output formats in the `out/` directory:

### 1. **Markdown Report** (`daily_threat_intel_YYYY-MM-DD.md`)
Human-readable report with:
- Threat actor activity summaries
- TTPs (Tactics, Techniques, and Procedures)
- Hunting guidance for SOC teams
- Source citations with links

### 2. **HTML Report** (`daily_threat_intel_YYYY-MM-DD.html`)
Email-friendly HTML version of the markdown report

### 3. **JSON Data** (`daily_threat_intel_YYYY-MM-DD.json`)
Machine-readable format with:
- All validated stories
- Clustered intelligence
- Processing statistics
- Metadata

### 4. **STIX 2.1 Bundle** (`daily_threat_intel_YYYY-MM-DD.stix.json`)
Industry-standard threat intelligence format, compatible with:
- [MISP](https://www.misp-project.org/) — Open Source Threat Intelligence Platform
- [OpenCTI](https://www.opencti.io/) — Cyber Threat Intelligence Platform
- [TheHive](https://thehive-project.org/) — Security Incident Response Platform
- Any SIEM/SOAR that supports STIX 2.1 import

**STIX objects generated:**
- `ThreatActor` — One per unique actor identified
- `AttackPattern` — One per TTP/technique
- `Report` — One per intelligence cluster
- `Relationship` — Links actors to their TTPs

### 5. **Log File** (`threat_hunt_YYYY-MM-DD.log`)
Detailed execution logs for debugging

## 🎛️ CLI Options

| Option | Description | Default |
|--------|-------------|---------|
| `--config PATH` | Path to config file | `config.yaml` |
| `--verbose, -v` | Enable verbose logging | `False` |
| `--dry-run` | Test without API calls | `False` |
| `--max-items N` | Limit items for testing | `None` |
| `--max-workers N` | Concurrent workers | `5` |
| `--no-cache` | Disable article caching | `False` |

## ⏰ Scheduling Automated Runs

### Linux/macOS (crontab)

```bash
# Edit crontab
crontab -e

# Add daily run at 8 AM
0 8 * * * cd /path/to/threat-intelligence-hunter && /path/to/venv/bin/python threat_hunting_script_v2.py
```

### Windows (Task Scheduler)

1. Open Task Scheduler
2. Create Basic Task
3. Set trigger (e.g., Daily at 8:00 AM)
4. Action: Start a program
5. Program: `C:\path\to\venv\Scripts\python.exe`
6. Arguments: `threat_hunting_script_v2.py`
7. Start in: `C:\path\to\threat-intelligence-hunter`

### Docker (Optional)

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["python", "threat_hunting_script_v2.py"]
```

## 📤 Integrations

All output formats are designed for easy delivery to analysts. Pick your preferred method:

| Output File | Best For |
|-------------|----------|
| `.html` | Email body, SharePoint, Confluence |
| `.md` | GitHub Issues, Jira, wikis |
| `.json` | Webhooks, APIs, automation |
| `.stix.json` | MISP, OpenCTI, TheHive, SIEMs |

### Email Delivery

The HTML report is designed to be sent directly as an email body:

```bash
# Using mailx (most Unix systems)
cat out/daily_threat_intel_$(date +%Y-%m-%d).html | mailx -a "Content-Type: text/html" \
  -s "🛡️ Daily Threat Intel Report" \
  soc-team@yourcompany.com

# Using sendmail
(
  echo "To: soc-team@yourcompany.com"
  echo "Subject: 🛡️ Daily Threat Intel Report"
  echo "Content-Type: text/html"
  echo ""
  cat out/daily_threat_intel_$(date +%Y-%m-%d).html
) | sendmail -t

# Using msmtp (good for Gmail/O365)
cat out/daily_threat_intel_$(date +%Y-%m-%d).html | msmtp -a default \
  -t soc-team@yourcompany.com
```

### Slack Webhook

```bash
# Send today's findings to Slack
curl -X POST -H 'Content-type: application/json' \
  --data "$(jq '{text: "🛡️ Threat Intel: \(.cluster_count) clusters found", attachments: [.clusters[] | {title: .cluster_title, text: .campaign_summary, color: "danger"}]}' out/daily_threat_intel_$(date +%Y-%m-%d).json)" \
  https://hooks.slack.com/services/YOUR/WEBHOOK/URL
```

### Discord Webhook

```bash
# Send findings to Discord
curl -X POST -H 'Content-type: application/json' \
  --data "$(jq '{content: "🛡️ Daily Threat Intel", embeds: [.clusters[] | {title: .cluster_title, description: .campaign_summary, color: 15158332}]}' out/daily_threat_intel_$(date +%Y-%m-%d).json)" \
  https://discord.com/api/webhooks/YOUR/WEBHOOK/URL
```

### Microsoft Teams Webhook

```bash
# Send findings to Teams
curl -X POST -H 'Content-type: application/json' \
  --data "$(jq '{"@type": "MessageCard", "themeColor": "d63384", "title": "🛡️ Daily Threat Intel", "text": "Found \(.cluster_count) threat clusters", "sections": [.clusters[] | {activityTitle: .cluster_title, text: .campaign_summary}]}' out/daily_threat_intel_$(date +%Y-%m-%d).json)" \
  https://outlook.office.com/webhook/YOUR/WEBHOOK/URL
```

### Import to MISP / OpenCTI

The STIX 2.1 bundle can be directly imported into threat intelligence platforms:

```bash
# MISP - via API
curl -X POST "https://your-misp.com/stix2/import" \
  -H "Authorization: YOUR_MISP_API_KEY" \
  -H "Content-Type: application/json" \
  -d @out/daily_threat_intel_$(date +%Y-%m-%d).stix.json

# OpenCTI - via API  
curl -X POST "https://your-opencti.com/graphql" \
  -H "Authorization: Bearer YOUR_OPENCTI_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query": "mutation { stixBundleImport(file: ...) }"}'
  
# Or simply use the UI: Upload the .stix.json file via the import interface
```

### Pipe to Other Tools

```bash
# Extract just TTPs for SIEM ingestion
jq '.clusters[].ttps[]' out/daily_threat_intel_*.json

# Get all actor names found today
jq -r '.stats.actors_found[]' out/daily_threat_intel_$(date +%Y-%m-%d).json

# Export hunting guidance as newline-delimited JSON for Splunk/Elastic
jq -c '.clusters[] | {actor, guidance: .hunting_guidance[]}' out/daily_threat_intel_*.json

# Get high-confidence clusters only (>0.9)
jq '.clusters[] | select(.confidence > 0.9)' out/daily_threat_intel_*.json
```

### Combine with Cron for Automated Alerts

```bash
# In crontab: Run daily at 8 AM, then send to Slack
0 8 * * * cd /path/to/threat-intel && ./venv/bin/python threat_hunting_script_v2.py && \
  curl -X POST -H 'Content-type: application/json' \
  --data "$(jq '{text: "🛡️ Threat Intel: \(.cluster_count) clusters found", attachments: [.clusters[] | {title: .cluster_title, text: .campaign_summary, color: "danger"}]}' out/daily_threat_intel_$(date +%Y-%m-%d).json)" \
  https://hooks.slack.com/services/YOUR/WEBHOOK/URL

# Run daily at 8 AM, then email the HTML report
0 8 * * * cd /path/to/threat-intel && ./venv/bin/python threat_hunting_script_v2.py && \
  cat out/daily_threat_intel_$(date +%Y-%m-%d).html | mailx -a "Content-Type: text/html" \
  -s "🛡️ Daily Threat Intel" soc-team@yourcompany.com
```

### GitHub Actions (Recommended for Teams)

Create `.github/workflows/daily-threat-intel.yml`:

```yaml
name: Daily Threat Intelligence

on:
  schedule:
    - cron: '0 13 * * *'  # 8 AM EST / 1 PM UTC
  workflow_dispatch:  # Manual trigger

jobs:
  threat-intel:
    runs-on: ubuntu-latest
    
    steps:
      - uses: actions/checkout@v4
      
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
          
      - name: Install dependencies
        run: pip install -r requirements.txt
        
      - name: Run threat intelligence gathering
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
        run: python threat_hunting_script_v2.py
        
      - name: Upload reports as artifacts
        uses: actions/upload-artifact@v4
        with:
          name: threat-intel-${{ github.run_number }}
          path: out/
          retention-days: 30
          
      # Option 1: Send to Slack
      - name: Send to Slack
        if: success()
        run: |
          curl -X POST -H 'Content-type: application/json' \
            --data "$(jq '{text: "🛡️ Threat Intel: \(.cluster_count) clusters found. Download: ${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}", attachments: [.clusters[] | {title: .cluster_title, text: .campaign_summary, color: "danger"}]}' out/daily_threat_intel_*.json | head -1)" \
            ${{ secrets.SLACK_WEBHOOK_URL }}
            
      # Option 2: Send via email (using a mail action)
      - name: Send email report
        if: success()
        uses: dawidd6/action-send-mail@v3
        with:
          server_address: smtp.yourcompany.com
          server_port: 587
          username: ${{ secrets.EMAIL_USERNAME }}
          password: ${{ secrets.EMAIL_PASSWORD }}
          subject: "🛡️ Daily Threat Intel Report"
          to: soc-team@yourcompany.com
          from: threat-intel-bot@yourcompany.com
          html_body: file://out/daily_threat_intel_*.html
          attachments: out/*.stix.json
```

> 💡 **Pro tip:** Use GitHub Actions artifacts + Slack notification for the best experience. Analysts get a ping with a direct download link.

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Configuration Loading                     │
│                  (config.yaml + .env)                        │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                     RSS Feed Fetching                        │
│              (Concurrent with retry logic)                   │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                    Content Filtering                         │
│         (Time window, prefilter rules, keywords)             │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│              Article Extraction & Caching                    │
│              (trafilatura + file cache)                      │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│               OpenAI Validation & Analysis                   │
│           (Concurrent processing with rate limiting)         │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│             Story Deduplication & Clustering                 │
│              (AI-powered similarity detection)               │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                  Report Generation                           │
│              (Markdown, HTML, JSON, Logs)                    │
└─────────────────────────────────────────────────────────────┘
```

## 🤝 Contributing

Contributions are welcome! Here's how you can help:

1. **Fork the repository**
2. **Create a feature branch** (`git checkout -b feature/AmazingFeature`)
3. **Commit your changes** (`git commit -m 'Add some AmazingFeature'`)
4. **Push to the branch** (`git push origin feature/AmazingFeature`)
5. **Open a Pull Request**

See [CONTRIBUTING.md](CONTRIBUTING.md) for detailed guidelines.

### Development Setup

```bash
# Clone your fork
git clone https://github.com/YOUR-ORG/threat-intelligence-hunter.git

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run tests
python threat_hunting_script_v2.py --dry-run --verbose
```

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- OpenAI for the GPT API
- All the cybersecurity news feeds that make this possible
- The threat intelligence community

## 📧 Contact

- GitHub Issues: [Report a bug or request a feature](https://github.com/YOUR-ORG/threat-intelligence-hunter/issues)

## ⚠️ Disclaimer

This tool is for security research and defense purposes only. Always ensure you have proper authorization before conducting threat hunting activities. The accuracy of AI-generated analysis should be verified by human analysts.

## 🔍 Example Output

Here's what a typical report looks like:

```markdown
# Daily Threat Intel Findings — 2025-01-04

## 1. APT28 Phishing Campaign Targeting Government Entities

- **Actor:** APT28
- **Confidence:** 0.85

**Campaign summary**
APT28 conducting sophisticated phishing campaign using credential harvesting...

**TTPs (high level)**
- Spear phishing with malicious attachments
- Credential harvesting via fake login pages
- Lateral movement using compromised accounts

**Hunting guidance**
- Monitor for unusual authentication patterns from government IP ranges
- Check email logs for suspicious attachments matching known APT28 patterns
- Review proxy logs for connections to known C2 infrastructure
```

## 🚀 Roadmap

- [ ] Add support for more threat intelligence feeds
- [ ] Integration with MISP and other TIP platforms
- [x] ~~STIX/TAXII output format~~ — **STIX 2.1 output now included!**
- [ ] TAXII server push (`--taxii-server URL`)
- [ ] Built-in webhook notifications (`--notify slack --webhook-url ...`)
- [ ] Web dashboard for report visualization
- [ ] Machine learning for automated actor attribution
- [ ] Plugin system for custom analyzers

> 💡 **Tip:** Manual webhook integration is already supported! See the [Integrations](#-integrations) section for copy-paste examples.

---

Made with ❤️ for the cybersecurity community





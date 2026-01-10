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
- [Architecture](#-architecture)
- [Contributing](#-contributing)
- [License](#-license)

## 🚀 Quick Start

```bash
# Clone the repository
git clone https://github.com/yourusername/threat-intelligence-hunter.git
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

### Step-by-Step Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/yourusername/threat-intelligence-hunter.git
   cd threat-intelligence-hunter
   ```

2. **Create a virtual environment (recommended):**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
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

The script generates three types of output in the `out/` directory:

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

### 4. **Log File** (`threat_hunt_YYYY-MM-DD.log`)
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
git clone https://github.com/yourusername/threat-intelligence-hunter.git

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

- GitHub Issues: [Report a bug or request a feature](https://github.com/yourusername/threat-intelligence-hunter/issues)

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
- [ ] STIX/TAXII output format
- [ ] Webhook notifications
- [ ] Web dashboard for report visualization
- [ ] Machine learning for automated actor attribution
- [ ] Plugin system for custom analyzers

---

Made with ❤️ for the cybersecurity community





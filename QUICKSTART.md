# Quick Start Guide - Threat Hunting Script v2

## 5-Minute Setup

### Step 1: Install Dependencies
```bash
cd /path/to/threat-intelligence-hunter

# Recommended: Install as editable package
pip install -e .

# Or just install requirements
# pip install -r requirements.txt
```

### Step 2: Set API Key
```bash
# Option A: Export variable
export OPENAI_API_KEY="sk-your-key-here"

# Option B: Create .env file
echo 'OPENAI_API_KEY=sk-your-key-here' > .env
```

### Step 3: Test Configuration
```bash
python threat_hunting_script_v2.py --dry-run --verbose
```

### Step 4: Run First Test
```bash
python threat_hunting_script_v2.py --max-items 5 --verbose
```

### Step 5: Full Run
```bash
python threat_hunting_script_v2.py
```

## Output Location
Check `out/` directory for:
- `daily_threat_intel_YYYY-MM-DD.md` - Report
- `daily_threat_intel_YYYY-MM-DD.json` - Data
- `threat_hunt_YYYY-MM-DD.log` - Logs

## Common Commands

### Development & Testing
```bash
# Dry run (no API calls)
python threat_hunting_script_v2.py --dry-run

# Test with 10 items
python threat_hunting_script_v2.py --max-items 10

# Verbose output
python threat_hunting_script_v2.py --verbose

# Disable cache
python threat_hunting_script_v2.py --no-cache
```

### Production
```bash
# Standard run
python threat_hunting_script_v2.py

# More concurrent workers
python threat_hunting_script_v2.py --max-workers 10

# Conservative (slower, more reliable)
python threat_hunting_script_v2.py --max-workers 2
```

### Schedule Daily Run
```bash
# Add to crontab (runs at 8 AM daily)
0 8 * * * cd /path/to/Two && /path/to/venv/bin/python threat_hunting_script_v2.py
```

## Troubleshooting

### "Missing OPENAI_API_KEY"
```bash
export OPENAI_API_KEY="your-key"
```

### Slow Performance
```bash
# Reduce workers
python threat_hunting_script_v2.py --max-workers 2
```

### Check Logs
```bash
tail -f out/threat_hunt_*.log
```

### Clear Cache
```bash
rm -rf .cache/
```

## Configuration

Edit `config.yaml`:

```yaml
# Add your threat actors
threat_actors:
  - "YourActor1"
  - "YourActor2"

# Add your feeds
feeds:
  - name: "Feed Name"
    url: "https://example.com/feed.xml"

# Adjust time window (hours)
window_hours: 720  # 30 days
```

## What's Different from Original?

| Feature | Original | v2 |
|---------|----------|-----|
| Speed | Sequential | 3-5x faster (concurrent) |
| Errors | Crash on fail | Retry & continue |
| Feedback | Minimal | Progress bars |
| Caching | None | 24-hour cache |
| Logging | print() | Professional logs |
| Testing | Hard | --dry-run, --max-items |

## Next Steps

1. ✅ Review output in `out/` directory
2. ✅ Check logs for any issues
3. ✅ Customize `config.yaml` for your needs
4. ✅ Schedule automated runs
5. ✅ Share reports with team

## Need Help?

- Check `README.md` for detailed docs
- Review `IMPROVEMENTS.md` for technical details
- Examine logs in `out/` directory
- Run with `--verbose` for debugging


#!/usr/bin/env python3
"""
test_setup.py - Verify installation and dependencies
"""

import sys

def check_imports():
    """Check all required imports."""
    print("Checking imports...")
    errors = []
    
    try:
        import dotenv
        print("  ✓ python-dotenv")
    except ImportError:
        errors.append("python-dotenv")
        print("  ✗ python-dotenv - MISSING")
    
    try:
        import yaml
        print("  ✓ PyYAML")
    except ImportError:
        errors.append("PyYAML")
        print("  ✗ PyYAML - MISSING")
    
    try:
        import feedparser
        print("  ✓ feedparser")
    except ImportError:
        errors.append("feedparser")
        print("  ✗ feedparser - MISSING")
    
    try:
        import trafilatura
        print("  ✓ trafilatura")
    except ImportError:
        errors.append("trafilatura")
        print("  ✗ trafilatura - MISSING")
    
    try:
        import requests
        print("  ✓ requests")
    except ImportError:
        errors.append("requests")
        print("  ✗ requests - MISSING")
    
    try:
        import dateutil
        print("  ✓ python-dateutil")
    except ImportError:
        errors.append("python-dateutil")
        print("  ✗ python-dateutil - MISSING")
    
    try:
        import openai
        print("  ✓ openai")
    except ImportError:
        errors.append("openai")
        print("  ✗ openai - MISSING")
    
    try:
        import tenacity
        print("  ✓ tenacity")
    except ImportError:
        errors.append("tenacity")
        print("  ✗ tenacity - MISSING")
    
    try:
        import tqdm
        print("  ✓ tqdm")
    except ImportError:
        errors.append("tqdm")
        print("  ✗ tqdm - MISSING")
    
    return errors


def check_config():
    """Check configuration file."""
    print("\nChecking configuration...")
    try:
        import yaml
        with open("config.yaml", "r") as f:
            cfg = yaml.safe_load(f)
        
        if cfg.get("threat_actors"):
            print(f"  ✓ {len(cfg['threat_actors'])} threat actors configured")
        else:
            print("  ⚠ No threat actors configured")
        
        if cfg.get("feeds"):
            print(f"  ✓ {len(cfg['feeds'])} feeds configured")
        else:
            print("  ⚠ No feeds configured")
        
        if cfg.get("openai", {}).get("model"):
            print(f"  ✓ OpenAI model: {cfg['openai']['model']}")
        else:
            print("  ⚠ No OpenAI model specified")
        
        return True
    except FileNotFoundError:
        print("  ✗ config.yaml not found")
        return False
    except Exception as e:
        print(f"  ✗ Error reading config: {e}")
        return False


def check_api_key():
    """Check for API key."""
    print("\nChecking API key...")
    import os
    from dotenv import load_dotenv
    load_dotenv()
    
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        print(f"  ✓ OPENAI_API_KEY found (length: {len(api_key)} chars)")
        return True
    else:
        print("  ⚠ OPENAI_API_KEY not set")
        print("    Set it with: export OPENAI_API_KEY='your-key'")
        print("    Or create a .env file with: OPENAI_API_KEY=your-key")
        return False


def check_directories():
    """Check required directories."""
    print("\nChecking directories...")
    import os
    
    for dirname in ["out", ".cache"]:
        if os.path.exists(dirname):
            print(f"  ✓ {dirname}/ exists")
        else:
            print(f"  ⚠ {dirname}/ not found (will be created)")
    
    return True


def main():
    print("=" * 60)
    print("Threat Hunting Script v2 - Setup Verification")
    print("=" * 60)
    
    missing_imports = check_imports()
    config_ok = check_config()
    api_key_ok = check_api_key()
    dirs_ok = check_directories()
    
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    
    if missing_imports:
        print(f"✗ Missing dependencies: {', '.join(missing_imports)}")
        print("  Run: pip install -r requirements.txt")
        return 1
    else:
        print("✓ All dependencies installed")
    
    if not config_ok:
        print("✗ Configuration issues detected")
        return 1
    else:
        print("✓ Configuration looks good")
    
    if not api_key_ok:
        print("⚠ API key not set (required for actual runs)")
        print("  For testing, you can use: --dry-run")
    else:
        print("✓ API key configured")
    
    print("\n" + "=" * 60)
    print("Next Steps:")
    print("=" * 60)
    
    if missing_imports:
        print("1. Install dependencies:")
        print("   pip install -r requirements.txt")
    elif not api_key_ok:
        print("1. Set your API key:")
        print("   export OPENAI_API_KEY='your-key'")
        print("2. Test the script:")
        print("   python threat_hunting_script_v2.py --dry-run")
    else:
        print("✓ Setup complete!")
        print("\nReady to run:")
        print("  python threat_hunting_script_v2.py --max-items 5 --verbose")
    
    return 0 if not missing_imports and config_ok else 1


if __name__ == "__main__":
    sys.exit(main())


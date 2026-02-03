# Contributing to Threat Intelligence Hunter

Thank you for your interest in contributing to this project! We welcome contributions from the community.

## How to Contribute

### Reporting Bugs

If you find a bug, please open an issue with:
- A clear, descriptive title
- Steps to reproduce the behavior
- Expected vs actual behavior
- Your environment (Python version, OS, etc.)
- Relevant log files (remember to redact sensitive information!)

### Suggesting Enhancements

Enhancement suggestions are welcome! Please open an issue with:
- A clear description of the enhancement
- Why this enhancement would be useful
- Example use cases

### Pull Requests

1. **Fork the repository** and create your branch from `main`
   ```bash
   git checkout -b feature/amazing-feature
   ```

2. **Make your changes**
   - Write clear, commented code
   - Follow existing code style (PEP 8 for Python)
   - Add docstrings to new functions
   - Update documentation if needed

3. **Test your changes**
   ```bash
   # Run unit tests
   pytest tests/ -v
   
   # Test basic functionality
   python threat_hunting_script_v2.py --dry-run
   
   # Test with limited items
   python threat_hunting_script_v2.py --max-items 5
   ```

4. **Commit your changes**
   ```bash
   git commit -m "feat: add amazing feature"
   ```
   
   Use conventional commit messages:
   - `feat:` - New feature
   - `fix:` - Bug fix
   - `docs:` - Documentation changes
   - `refactor:` - Code refactoring
   - `test:` - Adding tests
   - `chore:` - Maintenance tasks

5. **Push to your fork**
   ```bash
   git push origin feature/amazing-feature
   ```

6. **Open a Pull Request**
   - Provide a clear description of changes
   - Reference any related issues
   - Wait for review

## Code Style Guidelines

### Python Code
- Follow [PEP 8](https://pep8.org/) style guide
- Use meaningful variable and function names
- Add type hints where appropriate
- Keep functions focused and modular
- Maximum line length: 100 characters (flexible)

### Documentation
- Update README.md if adding features
- Add docstrings to new functions
- Comment complex logic
- Keep examples up to date

### Configuration
- Don't hardcode API keys or sensitive data
- Use environment variables for secrets
- Provide example configurations

## Security

If you discover a security vulnerability, please:
1. **DO NOT** open a public issue
2. Email the maintainers directly
3. Provide details to help reproduce the issue
4. Allow time for a fix before public disclosure

## Testing

Before submitting a PR, please test:

```bash
# Configuration validation
python threat_hunting_script_v2.py --dry-run --verbose

# Limited item processing
python threat_hunting_script_v2.py --max-items 5 --verbose

# Cache functionality
python threat_hunting_script_v2.py --max-items 3
python threat_hunting_script_v2.py --max-items 3  # Should use cache

# No cache mode
python threat_hunting_script_v2.py --max-items 3 --no-cache
```

## Development Tips

### Setting Up Development Environment

```bash
# Clone your fork
git clone https://github.com/YOUR_USERNAME/OSINT-Processing-and-Analysis-Using-AI.git
cd OSINT-Processing-and-Analysis-Using-AI

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install in editable mode with dev dependencies
pip install -e ".[dev]"

# Set up environment
cp .env.example .env
# Edit .env with your test API key
```

### Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_config.py -v

# Run with coverage report
pytest tests/ --cov=threat_hunting_script_v2 --cov-report=html
```

### Useful Commands

```bash
# Check code style
python -m flake8 threat_hunting_script_v2.py --max-line-length=100

# Format code (if you have black installed)
black threat_hunting_script_v2.py

# Clear cache for testing
rm -rf .cache/

# Check for API keys in code (IMPORTANT!)
grep -r "sk-" . --exclude-dir=.git --exclude-dir=venv --exclude-dir=.cache
```

## Areas Looking for Contributions

We especially welcome contributions in these areas:

- [ ] Additional output formats (CSV, STIX, etc.)
- [ ] More RSS feed sources
- [ ] Enhanced filtering options
- [ ] Performance optimizations
- [ ] Unit tests and integration tests
- [ ] Docker containerization improvements
- [ ] Documentation improvements
- [ ] Example configurations for different use cases
- [ ] Integration with SIEM/SOAR platforms
- [ ] Threat actor database expansion

## Questions?

If you have questions about contributing:
- Open an issue with the "question" label
- Check existing issues and discussions
- Review the documentation in the repo

## Code of Conduct

### Our Standards

- Be respectful and inclusive
- Welcome newcomers
- Focus on constructive feedback
- Assume good intentions
- Keep discussions professional

### Unacceptable Behavior

- Harassment or discriminatory language
- Trolling or insulting comments
- Publishing others' private information
- Other unprofessional conduct

Thank you for contributing to making threat intelligence more accessible!


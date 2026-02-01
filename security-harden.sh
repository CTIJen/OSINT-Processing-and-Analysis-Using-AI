#!/bin/bash
# security-harden.sh
# Quick security hardening script for production deployments

set -e

echo "🔒 Applying security hardening..."

# Set restrictive permissions on cache and checkpoint directories
if [ -d ".cache" ]; then
    chmod 700 .cache
    find .cache -type f -exec chmod 600 {} \; 2>/dev/null || true
    echo "✅ Secured .cache directory"
fi

if [ -d ".checkpoints" ]; then
    chmod 700 .checkpoints
    find .checkpoints -type f -exec chmod 600 {} \; 2>/dev/null || true
    echo "✅ Secured .checkpoints directory"
fi

# Set restrictive permissions on config
if [ -f "config.yaml" ]; then
    chmod 600 config.yaml
    echo "✅ Secured config.yaml"
fi

# Set restrictive permissions on output directory
if [ -d "out" ]; then
    chmod 700 out
    find out -type f -exec chmod 600 {} \; 2>/dev/null || true
    echo "✅ Secured out directory"
fi

# Verify no API keys in code
echo "🔍 Checking for hardcoded API keys..."
if grep -r "sk-[a-zA-Z0-9]\{40,\}" . \
    --exclude-dir=.git \
    --exclude-dir=.cache \
    --exclude-dir=venv \
    --exclude-dir=.venv \
    --exclude="*.md" \
    --exclude="*.yml" \
    --exclude="*.yaml" \
    2>/dev/null; then
    echo "⚠️  WARNING: Potential API key found in code!"
    exit 1
fi
echo "✅ No hardcoded API keys detected"

# Check for world-readable sensitive files
echo "🔍 Checking file permissions..."
WORLD_READABLE=$(find . -type f -perm -004 \
    ! -path "./.git/*" \
    ! -name "*.md" \
    ! -name "*.py" \
    ! -name "*.sh" \
    ! -name "*.txt" \
    ! -path "./tests/*" \
    2>/dev/null || true)

if [ -n "$WORLD_READABLE" ]; then
    echo "⚠️  Warning: World-readable files found:"
    echo "$WORLD_READABLE"
else
    echo "✅ No world-readable sensitive files"
fi

echo ""
echo "✅ Security hardening complete!"
echo ""
echo "Summary of applied hardening:"
echo "  - Cache directory: 0700 (owner-only access)"
echo "  - Checkpoint directory: 0700 (owner-only access)"
echo "  - Config file: 0600 (owner read/write only)"
echo "  - Output directory: 0700 (owner-only access)"
echo "  - No API keys detected in code"
echo ""
echo "For additional security recommendations, see SECURITY_REVIEW.md"

#!/usr/bin/env bash
set -euo pipefail

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

SERVICE_NAME="opencode-bot"
INSTALL_DIR="/opt/opencode-bot"
SERVICE_FILE="deploy/opencode-bot.service"
ENV_FILE=".env"

log_info()  { echo -e "${GREEN}[INFO]${NC}  $1"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC}  $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# Must run as root
if [[ $EUID -ne 0 ]]; then
    log_error "This script must be run as root (sudo)"
    exit 1
fi

# Check we're in the project directory
if [[ ! -f "pyproject.toml" ]]; then
    log_error "Run this script from the project root directory"
    exit 1
fi

# Check .env exists
if [[ ! -f "$ENV_FILE" ]]; then
    log_error ".env file not found. Copy .env.example to .env and fill it in."
    exit 1
fi

# Validate required .env fields
log_info "Checking .env configuration..."
REQUIRED_VARS=("BOT_TOKEN" "BOT_ID")
MISSING=0
for var in "${REQUIRED_VARS[@]}"; do
    value=$(grep "^${var}=" "$ENV_FILE" | head -1 | cut -d'=' -f2-)
    if [[ -z "$value" ]]; then
        log_error "$var is empty in .env"
        MISSING=1
    fi
done
if [[ $MISSING -eq 1 ]]; then
    log_error "Fill in all required fields in .env and try again"
    exit 1
fi

# Check opencode is installed
if ! command -v opencode &> /dev/null; then
    log_warn "opencode CLI not found in PATH"
    log_warn "Make sure it's installed: https://github.com/nicepkg/opencode"
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check Python 3.12+
PYTHON_VERSION=$(python3 --version 2>&1 | grep -oP '\d+\.\d+' || echo "0.0")
PYTHON_MAJOR=$(echo "$PYTHON_VERSION" | cut -d. -f1)
PYTHON_MINOR=$(echo "$PYTHON_VERSION" | cut -d. -f2)
if [[ $PYTHON_MAJOR -lt 3 ]] || [[ $PYTHON_MAJOR -eq 3 && $PYTHON_MINOR -lt 12 ]]; then
    log_error "Python 3.12+ required (found $PYTHON_VERSION)"
    exit 1
fi
log_info "Python $PYTHON_VERSION OK"

# Install to /opt/opencode-bot
log_info "Installing to $INSTALL_DIR..."
mkdir -p "$INSTALL_DIR"
cp -r ./* "$INSTALL_DIR/"
cp .env "$INSTALL_DIR/" 2>/dev/null || true

# Create venv and install dependencies
log_info "Creating virtual environment..."
cd "$INSTALL_DIR"
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]" --quiet

# Create dedicated user
if ! id "$SERVICE_NAME" &>/dev/null; then
    log_info "Creating system user: $SERVICE_NAME"
    useradd --system --no-create-home --shell /usr/sbin/nologin "$SERVICE_NAME"
fi

# Set ownership
chown -R "$SERVICE_NAME:$SERVICE_NAME" "$INSTALL_DIR"
# .env needs to be readable by the service user
chmod 600 "$INSTALL_DIR/.env"

# Install systemd service
log_info "Installing systemd service..."
cp "$SERVICE_FILE" /etc/systemd/system/
systemctl daemon-reload

# Enable and start
log_info "Enabling and starting service..."
systemctl enable "$SERVICE_NAME"
systemctl start "$SERVICE_NAME"

# Wait and check
sleep 2
if systemctl is-active --quiet "$SERVICE_NAME"; then
    log_info "Service started successfully!"
    log_info "View logs:  journalctl -u $SERVICE_NAME -f"
    log_info "Stop:      systemctl stop $SERVICE_NAME"
    log_info "Restart:   systemctl restart $SERVICE_NAME"
else
    log_error "Service failed to start. Check logs:"
    journalctl -u "$SERVICE_NAME" --no-pager -n 20
    exit 1
fi

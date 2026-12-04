#!/usr/bin/env bash
set -euo pipefail

# Colors & symbols
BOLD='\033[1m'
DIM='\033[2m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
RED='\033[0;31m'
NC='\033[0m'

OK="${GREEN}✔${NC}"
INFO="${CYAN}→${NC}"
WARN="${YELLOW}⚠${NC}"
ERR="${RED}✘${NC}"

# Paths
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$SCRIPT_DIR")"
VENV="$ROOT/.venv"
STAMP="$VENV/.last_install"

cd "$ROOT"

# Banner
echo -e "${CYAN}${BOLD}"
cat << 'EOF'
  __  __            _        _   __  __            _
 |  \/  |          | |      | | |  \/  |          | |
 | \  / | __ _ _ __| | _____| |_| \  / | __ _ _ __| |_
 | |\/| |/ _` | '__| |/ / _ \ __| |\/| |/ _` | '__| __|
 | |  | | (_| | |  |   <  __/ |_| |  | | (_| | |  | |_
 |_|  |_|\__,_|_|  |_|\_\___|\__|_|  |_|\__,_|_|   \__|
EOF
echo -e "${NC}${DIM}  marketplace api — development mode${NC}"
echo ""

# Virtual environment
if [ ! -d "$VENV" ]; then
    echo -e " ${INFO} No virtualenv found — creating one..."
    python3 -m venv "$VENV"
    echo -e " ${OK} Virtualenv created"
fi

if [ ! -f "$STAMP" ] || [ requirements.txt -nt "$STAMP" ]; then
    echo -e " ${INFO} Syncing dependencies from requirements.txt..."
    "$VENV/bin/pip" install -q -r requirements.txt
    touch "$STAMP"
    echo -e " ${OK} Dependencies up to date"
else
    echo -e " ${OK} Dependencies already in sync"
fi

# Database migrations
echo -e " ${INFO} Running Alembic migrations..."
if "$VENV/bin/alembic" upgrade head; then
    echo -e " ${OK} Database schema is current"
else
    echo -e " ${ERR} Migration failed — check alembic output above"
    exit 1
fi

#  Ready    
echo ""
echo -e " ${BOLD}Server starting...${NC}"
echo -e " ${DIM}────────────────────────────────────${NC}"
echo -e "  App   ${CYAN}http://localhost:8000${NC}"
echo -e "  Docs  ${CYAN}http://localhost:8000/api/docs${NC}"
echo -e "  Quit  Ctrl+C"
echo -e " ${DIM}────────────────────────────────────${NC}"
echo ""

# Cleanup on exit
cleanup() {
    echo ""
    echo -e " ${WARN} Shutting down..."
    jobs -p | xargs -r kill 2>/dev/null || true
    echo -e " ${OK} Done. Goodbye."
}
trap cleanup EXIT INT TERM

# Launch
"$VENV/bin/uvicorn" app.main:app \
    --reload \
    --host 0.0.0.0 \
    --port 8000 \
    --log-level info
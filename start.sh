#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
#  CineHub — Start Script
#  Usage:  bash start.sh
# ─────────────────────────────────────────────────────────────
set -e

# ── 1. Create data directory if it doesn't exist ─────────────
mkdir -p ./data/db
echo "📁 Data directory ready: ./data/db"

# ── 2. Start MongoDB in background with our config ───────────
#  --nojournal removes the "waiting for snapshot" delay on dev
#  Use mongod.cfg for full config; --nojournal is the key flag
echo "🍃 Starting MongoDB..."
mongod --config mongod.cfg --fork 2>/dev/null || \
mongod --dbpath ./data/db --logpath ./data/mongod.log --fork --nojournal 2>/dev/null || \
echo "⚠️  Could not fork MongoDB (may already be running or no fork support). Trying foreground..."

# Give MongoDB a moment to initialize
sleep 2

# ── 3. Activate virtual environment if it exists ─────────────
if [ -d "venv" ]; then
  echo "🐍 Activating virtual environment..."
  source venv/bin/activate
fi

# ── 4. Install dependencies if needed ────────────────────────
pip install -r requirements.txt -q

# ── 5. Start Flask ────────────────────────────────────────────
echo ""
echo "🎬 Starting CineHub..."
echo "   Open: http://localhost:5000"
echo ""
python app.py

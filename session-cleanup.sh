#!/bin/bash
# ============================================================
# SESSION CLEANUP — Run before OpenClaw starts
# Prevents context overflow by purging stale/oversized sessions
# ============================================================

SESSION_DIR="/home/node/.openclaw/agents/main/sessions"
SESSIONS_INDEX="$SESSION_DIR/sessions.json"
MAX_AGE_HOURS=24
MAX_SIZE_KB=500

echo "🧹 Session cleanup starting..."

# Exit early if session dir doesn't exist yet
if [ ! -d "$SESSION_DIR" ]; then
  echo "  No session directory found — nothing to clean"
  exit 0
fi

# 1. Remove all .lock files (stale locks from unclean shutdown)
LOCK_COUNT=$(find "$SESSION_DIR" -name "*.lock" -type f 2>/dev/null | wc -l)
if [ "$LOCK_COUNT" -gt 0 ]; then
  find "$SESSION_DIR" -name "*.lock" -type f -delete
  echo "  Removed $LOCK_COUNT stale .lock files"
fi

# 2. Remove session files older than 24h
OLD_COUNT=$(find "$SESSION_DIR" -name "*.jsonl" -type f -mmin +$((MAX_AGE_HOURS * 60)) 2>/dev/null | wc -l)
if [ "$OLD_COUNT" -gt 0 ]; then
  find "$SESSION_DIR" -name "*.jsonl" -type f -mmin +$((MAX_AGE_HOURS * 60)) -delete
  echo "  Removed $OLD_COUNT session files older than ${MAX_AGE_HOURS}h"
fi

# 3. Remove session files larger than 500KB
LARGE_COUNT=0
for f in "$SESSION_DIR"/*.jsonl 2>/dev/null; do
  [ -f "$f" ] || continue
  SIZE_KB=$(du -k "$f" | cut -f1)
  if [ "$SIZE_KB" -gt "$MAX_SIZE_KB" ]; then
    rm -f "$f"
    LARGE_COUNT=$((LARGE_COUNT + 1))
    echo "  Removed oversized session: $(basename "$f") (${SIZE_KB}KB)"
  fi
done
if [ "$LARGE_COUNT" -gt 0 ]; then
  echo "  Removed $LARGE_COUNT oversized session files (>${MAX_SIZE_KB}KB)"
fi

# 4. Rebuild sessions.json to only reference surviving session files
if [ -f "$SESSIONS_INDEX" ]; then
  SURVIVING_IDS=""
  for f in "$SESSION_DIR"/*.jsonl 2>/dev/null; do
    [ -f "$f" ] || continue
    # Extract session ID from filename (strip path and .jsonl extension)
    SURVIVING_IDS="$SURVIVING_IDS|$(basename "$f" .jsonl)"
  done

  if [ -z "$SURVIVING_IDS" ]; then
    # No sessions remain — reset index
    echo '{"sessions":[]}' > "$SESSIONS_INDEX"
    echo "  sessions.json reset (no surviving sessions)"
  else
    # Filter sessions.json to only keep entries whose IDs match surviving files
    PATTERN="${SURVIVING_IDS#|}"  # strip leading pipe
    if command -v node > /dev/null 2>&1; then
      # Use node (available in OpenClaw image) for reliable JSON filtering
      node -e "
        const fs = require('fs');
        const keep = new Set('${PATTERN}'.split('|'));
        const data = JSON.parse(fs.readFileSync('${SESSIONS_INDEX}', 'utf8'));
        if (data.sessions) {
          const before = data.sessions.length;
          data.sessions = data.sessions.filter(s => keep.has(s.id || s.sessionId));
          const after = data.sessions.length;
          fs.writeFileSync('${SESSIONS_INDEX}', JSON.stringify(data, null, 2));
          console.log('  sessions.json pruned: ' + before + ' → ' + after + ' entries');
        }
      "
    else
      echo "  Warning: node not found, clearing sessions.json entirely"
      echo '{"sessions":[]}' > "$SESSIONS_INDEX"
    fi
  fi
fi

# 5. Also clean oversized sessions.json itself
if [ -f "$SESSIONS_INDEX" ]; then
  INDEX_SIZE_KB=$(du -k "$SESSIONS_INDEX" | cut -f1)
  if [ "$INDEX_SIZE_KB" -gt 200 ]; then
    echo '{"sessions":[]}' > "$SESSIONS_INDEX"
    echo "  sessions.json was ${INDEX_SIZE_KB}KB — reset to empty"
  fi
fi

echo "🧹 Session cleanup complete"

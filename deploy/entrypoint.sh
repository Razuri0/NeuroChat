#!/bin/sh
# Runs the bot and keeps it up to date with GitHub.
# A new commit that does not compile, or crashes within 90 seconds, is skipped and the last good one keeps running.
set -u

REPO_URL="${REPO_URL:-https://github.com/Razuri0/NeuroChat}"
CODE_DIR="${CODE_DIR:-/app/code}"
STATE_DIR="${NEUROCHAT_DATA:-/data}"
CHECK_EVERY="${CHECK_EVERY:-300}"
GOOD_AFTER="${GOOD_AFTER:-90}"
GOOD="$STATE_DIR/.last_good"
BAD="$STATE_DIR/.bad_commit"

mkdir -p "$STATE_DIR"
[ -d "$CODE_DIR/.git" ] || git clone "$REPO_URL" "$CODE_DIR" || exit 1
cd "$CODE_DIR" || exit 1

BOT=""
trap 'echo "Stopping"; [ -n "$BOT" ] && kill "$BOT" 2>/dev/null; wait; exit 0' TERM INT

remote_head() { git fetch -q origin main 2>/dev/null && git rev-parse origin/main; }
is_bad() { [ "$(cat "$BAD" 2>/dev/null)" = "$1" ]; }

TARGET=$(remote_head) || TARGET=$(git rev-parse HEAD)
if is_bad "$TARGET" && [ -s "$GOOD" ]; then
    TARGET=$(cat "$GOOD")
fi
git checkout -q --detach -f "$TARGET" && git clean -fdq || exit 1
echo "Starting commit $(git log -1 --format='%h %s')"

mark_bad() {
    if [ -s "$GOOD" ] && [ "$(cat "$GOOD")" != "$TARGET" ]; then
        echo "Commit $TARGET is broken, going back to the last good one"
        echo "$TARGET" > "$BAD"
    fi
}

if ! python -m compileall -q . ; then
    mark_bad
    exit 1
fi
if [ -z "${SKIP_PIP:-}" ]; then
    pip install -q --root-user-action=ignore --upgrade --no-cache-dir -r requirements.txt 'discord.py[voice]' \
        || echo "pip failed, trying with what is installed"
fi

python NeuroChat.py &
BOT=$!
STARTED=$(date +%s)
LAST_CHECK=$STARTED

while kill -0 "$BOT" 2>/dev/null; do
    sleep 5 &
    wait $!
    NOW=$(date +%s)
    if [ $((NOW - STARTED)) -ge "$GOOD_AFTER" ] && [ "$(cat "$GOOD" 2>/dev/null)" != "$TARGET" ] && kill -0 "$BOT" 2>/dev/null; then
        echo "$TARGET" > "$GOOD"
    fi
    if [ $((NOW - LAST_CHECK)) -ge "$CHECK_EVERY" ]; then
        LAST_CHECK=$NOW
        NEW=$(remote_head) || continue
        if [ "$NEW" != "$TARGET" ] && ! is_bad "$NEW"; then
            echo "New commit $NEW, restarting"
            kill "$BOT"
            wait "$BOT"
            exit 0   # Docker starts the container again, which loads the new commit
        fi
    fi
done

wait "$BOT"
CODE=$?
echo "Bot exited with code $CODE"
[ $(($(date +%s) - STARTED)) -lt "$GOOD_AFTER" ] && mark_bad
exit 1

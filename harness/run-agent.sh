#!/bin/sh
# One cold run of Claude Code: the line in <name>/line.txt handed to a fresh headless session in an empty folder, with
# no MCP server, no skill and none of the user's settings, its shell boxed into that folder by Claude Code's own
# sandbox under <name>/child-settings.json. Everything it does is written to <name>/stream.jsonl. Lines of NAME=value
# in <name>/env.txt are added to its environment after the rest, so one of them can set a name again.
#
#   run.sh <name> <minutes> <model>
S="$(cd "$(dirname "$0")" && pwd)"
NAME="$1"
MINUTES="${2:-12}"
MODEL="${3:-sonnet}"
DIR="$S/$NAME"
mkdir -p "$DIR/work"
cd "$DIR/work" || exit 1
date -u +%Y-%m-%dT%H:%M:%SZ > "$DIR/started"
EXTRA=""
[ -f "$DIR/env.txt" ] && EXTRA="$(tr '\n' ' ' < "$DIR/env.txt")"
# shellcheck disable=SC2086
env -i HOME="$HOME" PATH="$PATH" USER="$USER" LOGNAME="$LOGNAME" SHELL=/bin/zsh TERM=dumb TMPDIR="$TMPDIR" LANG=en_US.UTF-8 \
  PIP_USE_DEPRECATED=legacy-certs QUILT_HOME="$DIR/work/.quilt-home" QUILT_TRACKERS="http://127.0.0.1:4990/" SECOND_LISTEN_ARCHIVE="http://127.0.0.1:4985/berkeley" $EXTRA \
  perl -e 'alarm shift; exec @ARGV' "$((MINUTES * 60))" \
  claude -p "$(cat "$DIR/line.txt")" \
    --model "$MODEL" --output-format stream-json --verbose --max-turns 150 \
    --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
    --disable-slash-commands --no-session-persistence \
    --setting-sources project --settings "$DIR/child-settings.json" \
    --permission-mode acceptEdits --permission-prompts none \
    --allowedTools "Bash,WebFetch,WebSearch,Read,Write,Edit,Glob,Grep" \
    > "$DIR/stream.jsonl" 2> "$DIR/stderr.log"
echo "exit $?" > "$DIR/exit"
date -u +%Y-%m-%dT%H:%M:%SZ > "$DIR/ended"

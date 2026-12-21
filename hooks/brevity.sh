#!/usr/bin/env bash
set -uo pipefail

command -v jq >/dev/null 2>&1 || exit 0

rules="$(dirname "$0")/brevity.json"
[ -r "$rules" ] || exit 0

prompt=$(jq -r --slurpfile rules "$rules" '.prompt // "" | gsub($rules[0].notMine; "")' 2>/dev/null)
mode=hard
printf '%s' "$prompt" | grep -qiE "$(jq -r '.elaboration' "$rules")" && mode=soft

jq --arg mode "$mode" \
  '{hookSpecificOutput:{hookEventName:"UserPromptSubmit",additionalContext:.[$mode]},suppressOutput:true}' "$rules"

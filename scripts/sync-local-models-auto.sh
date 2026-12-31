#!/usr/bin/env bash
set -euo pipefail
before=$(grep -m1 -E '^[[:space:]]*model:' ~/claudeconfig/delegate/config.yml 2>/dev/null || true)
python3 ~/claudeconfig/scripts/sync-local-models.py --commit
after=$(grep -m1 -E '^[[:space:]]*model:' ~/claudeconfig/delegate/config.yml 2>/dev/null || true)
if [ -n "$before" ] && [ "$before" != "$after" ] && systemctl --user is-active --quiet llama-keepwarm.service 2>/dev/null; then
    systemctl --user restart llama-keepwarm.service
fi
git -C ~/dotfiles push -q || true
git -C ~/claudeconfig push -q || true

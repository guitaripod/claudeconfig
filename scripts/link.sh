#!/bin/bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
CLAUDE_DIR="$HOME/.claude"

mkdir -p "$CLAUDE_DIR"

link_abs() {
    local src="$1"
    local dest="$2"

    if [ ! -e "$src" ]; then
        echo "  skip $dest (not in repo)"
        return
    fi

    if [ -L "$dest" ]; then
        if [ "$(readlink "$dest")" = "$src" ]; then
            echo "  ok   $dest"
            return
        fi
        rm "$dest"
    elif [ -e "$dest" ]; then
        local backup="$dest.bak.$(date +%s)"
        echo "  back $dest -> $backup"
        mv "$dest" "$backup"
    fi

    mkdir -p "$(dirname "$dest")"
    ln -s "$src" "$dest"
    echo "  link $dest"
}

echo "=== Linking ~/claudeconfig -> ~/.claude/ ==="
for rel in CLAUDE.md settings.json statusline-command.sh hooks skills workflows agents; do
    link_abs "$REPO_DIR/$rel" "$CLAUDE_DIR/$rel"
done

echo "=== Linking enabled Claude plugin skills ==="
bash "$REPO_DIR/scripts/link-plugin-skills.sh"

OPENCODE_DIR="$HOME/.config/opencode"
if [ -d "$OPENCODE_DIR" ]; then
    rel="../../claudeconfig"
    [ "$REPO_DIR" = "$HOME/claudeconfig" ] || rel="$REPO_DIR"
    ln -sfn "$rel/CLAUDE.md" "$OPENCODE_DIR/AGENTS.md"
    ln -sfn "$rel/opencode/plugin" "$OPENCODE_DIR/plugin"
    [ -L "$OPENCODE_DIR/tools" ] && rm "$OPENCODE_DIR/tools"
    ln -sfn "$rel/opencode/command" "$OPENCODE_DIR/command"
    echo "  link $OPENCODE_DIR/{AGENTS.md,plugin,command}"
fi

echo "=== Linking memory stores (private repo ~/claudememory) ==="
if [ ! -d "$HOME/claudememory/.git" ]; then
    memory_url="$(git -C "$REPO_DIR" remote get-url origin | sed 's/claudeconfig/claudememory/')"
    git clone -q "$memory_url" "$HOME/claudememory" && echo "  clone $memory_url" \
        || echo "  skip (cannot clone $memory_url; needs GitHub access to the private repo)"
fi
[ -x "$HOME/claudememory/scripts/link.sh" ] && "$HOME/claudememory/scripts/link.sh"

echo "=== Linking delegate config ==="
link_abs "$REPO_DIR/delegate/config.yml" "$HOME/.config/delegate/config.yml"

echo "=== Linking omp extensions ==="
link_abs "$REPO_DIR/omp/extensions/delegate.ts" "$HOME/.omp/agent/extensions/delegate.ts"
link_abs "$REPO_DIR/omp/extensions/workflow.ts" "$HOME/.omp/agent/extensions/workflow.ts"
link_abs "$REPO_DIR/omp/extensions/follow-through.ts" "$HOME/.omp/agent/extensions/follow-through.ts"
link_abs "$REPO_DIR/omp/mcp.json" "$HOME/.omp/agent/mcp.json"

echo "=== Linking workflow shims into omp commands ==="
mkdir -p "$HOME/.omp/agent/commands"
for shim in flyr hinta-best kaytetty-best; do
    link_abs "$REPO_DIR/opencode/command/$shim.md" "$HOME/.omp/agent/commands/$shim.md"
done

ensure_lightpanda() {
    "$REPO_DIR/scripts/update-lightpanda.sh" | sed 's/^/  /' || echo "  WARN: lightpanda update failed"
}

install_lightpanda_systemd_timer() {
    command -v systemctl >/dev/null || { echo "  skip lightpanda-update timer (no systemd)"; return; }
    local unit_dir="$HOME/.config/systemd/user"
    mkdir -p "$unit_dir"
    cat > "$unit_dir/lightpanda-update.service" <<UNIT
[Unit]
Description=Install the latest Lightpanda release
StartLimitIntervalSec=6h
StartLimitBurst=6

[Service]
Type=oneshot
ExecStart=$REPO_DIR/scripts/update-lightpanda.sh
Restart=on-failure
RestartSec=30min
Nice=10
UNIT
    cat > "$unit_dir/lightpanda-update.timer" <<UNIT
[Unit]
Description=Daily Lightpanda update

[Timer]
OnCalendar=*-*-* 05:17:00
RandomizedDelaySec=30min
Persistent=true

[Install]
WantedBy=timers.target
UNIT
    systemctl --user daemon-reload
    systemctl --user enable --now lightpanda-update.timer >/dev/null 2>&1
    echo "  timer lightpanda-update.timer ($(systemctl --user is-active lightpanda-update.timer))"
}

install_lightpanda_launchd_agent() {
    local label="com.guitaripod.lightpanda-update"
    local plist="$HOME/Library/LaunchAgents/$label.plist"
    mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
    cat > "$plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key><string>$label</string>
    <key>ProgramArguments</key>
    <array><string>/bin/bash</string><string>$REPO_DIR/scripts/update-lightpanda.sh</string></array>
    <key>StartCalendarInterval</key>
    <dict><key>Hour</key><integer>5</integer><key>Minute</key><integer>17</integer></dict>
    <key>RunAtLoad</key><true/>
    <key>StandardOutPath</key><string>$HOME/Library/Logs/lightpanda-update.log</string>
    <key>StandardErrorPath</key><string>$HOME/Library/Logs/lightpanda-update.log</string>
</dict>
</plist>
PLIST
    launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
    launchctl bootstrap "gui/$(id -u)" "$plist"
    echo "  agent $label (daily 05:17)"
}

install_lightpanda_updater() {
    case "$(uname -s)" in
        Linux) install_lightpanda_systemd_timer ;;
        Darwin) install_lightpanda_launchd_agent ;;
    esac
}

register_lightpanda_mcp() {
    command -v claude >/dev/null || { echo "  skip lightpanda MCP (claude not installed)"; return; }
    if claude mcp get lightpanda >/dev/null 2>&1; then
        echo "  ok   lightpanda MCP (Claude Code)"
    else
        claude mcp add -s user lightpanda -- "$HOME/.cargo/bin/lightpanda" mcp >/dev/null && echo "  add  lightpanda MCP (Claude Code)"
    fi
}

echo "=== Ensuring lightpanda (headless browser MCP) ==="
ensure_lightpanda
install_lightpanda_updater
register_lightpanda_mcp

echo "=== Linking report commands ==="
for tool in brevity-report delegation-report memory-lint repeat-report; do
    link_abs "$REPO_DIR/scripts/$tool.py" "$HOME/.local/bin/$tool"
done
echo "=== Done ==="

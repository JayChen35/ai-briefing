#!/usr/bin/env bash
# Install into distinct systemd accounts. No timers are enabled here.
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ $EUID -ne 0 ]]; then
  printf '%s\n' 'Run sudo bash pi/install.sh from the repo root on the Pi.'
  exit 2
fi
if [[ ! -d /run/systemd/system ]]; then
  printf '%s\n' 'Run the installer on a Raspberry Pi OS host booted with systemd.'
  exit 2
fi
for timer in ai-briefing-catchup.timer ai-briefing-watch.timer ai-briefing-editor.socket; do
  if systemctl is-active --quiet "$timer"; then
    printf 'Stop %s before replacing its installed files.\n' "$timer"
    exit 2
  fi
done
if [[ -n "$(systemctl list-units --type=service --state=running --no-legend 'ai-briefing-*.service')" ]]; then
  printf '%s\n' 'Wait for the active briefing service to finish, then rerun the installer.'
  exit 2
fi
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  printf '%s\n' 'Install Python 3.11 or later on the Pi first.'
  exit 2
fi
if ! getent group aibrief-ipc >/dev/null; then
  groupadd --system aibrief-ipc
fi
for spec in 'aibrief-mail:/var/lib/ai-briefing' 'aibrief-editor:/var/lib/ai-briefing-editor'; do
  user="${spec%%:*}"
  home="${spec#*:}"
  if ! getent passwd "$user" >/dev/null; then
    useradd --system --user-group --home-dir "$home" --no-create-home --shell /usr/sbin/nologin "$user"
  fi
  expected="$(getent passwd "$user" | cut -d: -f6-7)"
  if [[ "$expected" != "$home:/usr/sbin/nologin" || "$(id -gn "$user")" != "$user" ]]; then
    printf '%s is already in use with a different setup.\n' "$user"
    exit 2
  fi
done
install -d -m 0755 /opt/ai-briefing /opt/ai-briefing/app \
  /opt/ai-briefing/app/{config,fixtures,llm,templates}
install -d -m 0750 /etc/ai-briefing
chmod 0750 /etc/ai-briefing
# The root-owned config directory is traversable by the editor account for the optional key.
chgrp aibrief-editor /etc/ai-briefing
install -d -m 0700 -o aibrief-mail -g aibrief-mail /var/lib/ai-briefing
install -d -m 0700 -o aibrief-editor -g aibrief-editor /var/lib/ai-briefing-editor /var/lib/ai-briefing-editor/work
install -m 0644 app/*.py /opt/ai-briefing/app/
install -m 0644 app/config/*.json /opt/ai-briefing/app/config/
install -m 0644 app/fixtures/*.json /opt/ai-briefing/app/fixtures/
install -m 0644 app/llm/* /opt/ai-briefing/app/llm/
install -m 0644 app/templates/*.html /opt/ai-briefing/app/templates/
python3 -m venv /opt/ai-briefing/.venv
/opt/ai-briefing/.venv/bin/python -m pip install -r requirements.txt
first_day="$(python3 -c 'from datetime import datetime,timedelta; from zoneinfo import ZoneInfo; print(datetime.now(ZoneInfo("America/Los_Angeles")).date()+timedelta(days=1))')"
if [[ ! -e /etc/ai-briefing/mail.env ]]; then
  install -m 0600 /dev/null /etc/ai-briefing/mail.env
  tee /etc/ai-briefing/mail.env >/dev/null <<CONFIG
BRIEFING_GMAIL_ADDRESS=your-address@gmail.com
BRIEFING_FIRST_DAY=$first_day
BRIEFING_TZ=America/Los_Angeles
BRIEFING_EDITOR=off
BRIEFING_EDITOR_SOCKET=/run/ai-briefing-editor.sock
CONFIG
fi
if [[ ! -e /etc/ai-briefing/editor.env ]]; then
  install -m 0600 /dev/null /etc/ai-briefing/editor.env
  tee /etc/ai-briefing/editor.env >/dev/null <<'CONFIG'
BRIEFING_EDITOR=codex
BRIEFING_EDITOR_BIN=/var/lib/ai-briefing-editor/.local/bin/codex
# BRIEFING_EDITOR_MODEL=choose-a-model-if-needed
# For Claude Code instead, set BRIEFING_EDITOR=claude, the binary path, and:
# BRIEFING_EDITOR_KEY_FILE=/etc/ai-briefing/anthropic.key
CONFIG
fi
install -m 0755 pi/enable.sh /opt/ai-briefing/enable.sh
install -m 0644 pi/systemd/* /etc/systemd/system/
systemctl daemon-reload
printf '%s\n' 'Installed the briefing and the editor service. Set your Gmail address and authorize before enabling timers.'

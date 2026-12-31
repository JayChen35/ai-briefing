#!/usr/bin/env bash
# Confirm personal mail authorization and quiet watch baselines, then start timers.
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  printf '%s\n' 'Run sudo bash enable.sh after the commissioning email works.'
  exit 2
fi
if [[ ! -r /etc/ai-briefing/gmail.json ]]; then
  printf '%s\n' 'Install the personal Gmail credential before enabling timers.'
  exit 2
fi
editor="$(sed -n 's/^BRIEFING_EDITOR=//p' /etc/ai-briefing/mail.env)"
case "$editor" in
  off) ;;
  codex|claude)
    if [[ "$editor" != "$(sed -n 's/^BRIEFING_EDITOR=//p' /etc/ai-briefing/editor.env)" ]]; then
      printf '%s\n' 'Set the same editor in mail.env and editor.env.'
      exit 2
    fi
    systemctl enable --now ai-briefing-editor.socket
    ;;
  *) printf '%s\n' 'Set BRIEFING_EDITOR to off, codex, or claude in mail.env.'; exit 2 ;;
esac
systemctl start ai-briefing-mail@gmail-check.service
systemctl start ai-briefing-mail@watch.service
systemctl enable --now ai-briefing-catchup.timer ai-briefing-watch.timer
systemctl list-timers --all 'ai-briefing-*'

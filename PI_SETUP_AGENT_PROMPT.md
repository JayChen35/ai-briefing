# PI SETUP AGENT PROMPT

Install and commission the AI Briefing server on this Raspberry Pi from the repo root. Execute the local steps and check their results. Ask me to take over when the Pi needs physical setup, sudo authentication, personal Gmail consent, editor sign-in, or confirmation in Instinct. Resume after each handoff. Keep all credentials out of chat and version control.

## Install the shared app

Check Raspberry Pi OS, architecture, systemd, Python 3.11 or later, network access, disk space, and the local clock. Use Raspberry Pi OS Lite 64-bit and at least 4 GB RAM if using a model editor. For headless setup use SSH on the home network.

If AI Briefing is already installed, inspect the timers and service configuration first. Verify a healthy installation before deciding whether to reinstall. For an update, pause the services as described below and keep the existing mail configuration, archive, and send receipts.

Install any missing dependencies, then run the installer from the repo root.

```bash
sudo apt update
sudo apt install git python3 python3-venv ca-certificates curl
sudo bash pi/install.sh
sudoedit /etc/ai-briefing/mail.env
```

Confirm the separate `aibrief-mail` and `aibrief-editor` users. Set `BRIEFING_GMAIL_ADDRESS` to my exact personal Gmail address. The Pi sends from and to that same address. Confirm `BRIEFING_FIRST_DAY` for the every-other-day schedule at noon Pacific. The installer defaults to tomorrow in Pacific time and creates timers without starting them.

## Connect personal Gmail

If `/etc/ai-briefing/gmail.json` exists, use it to verify identity and send authorization. Otherwise guide me through the [Gmail API desktop OAuth setup](https://developers.google.com/workspace/gmail/api/quickstart/python#authorize_credentials_for_a_desktop_application). This requires a Desktop app OAuth client with the Gmail API enabled. Use the personal Gmail account and the app's send-only Gmail scope plus basic identity. If the OAuth app is External and still in Testing, keep the test-user and refresh-token lifetime rules in mind when setting up a recurring service. [OAuth token lifetime](https://developers.google.com/identity/protocols/oauth2#expiration)

From the repo root on the computer where I can sign in through a browser, install the requirements in a virtual environment and run the authorization helper. Substitute the client JSON path and personal address, then transfer the resulting credential to my Pi over SSH.

**Windows PowerShell**

```powershell
py -m venv "$env:USERPROFILE\.ai-briefing-gmail-venv"
& "$env:USERPROFILE\.ai-briefing-gmail-venv\Scripts\python.exe" -m pip install -r requirements.txt
& "$env:USERPROFILE\.ai-briefing-gmail-venv\Scripts\python.exe" app/authorize_local_gmail.py "C:\path\to\desktop-client.json" --gmail you@gmail.com --out "$env:USERPROFILE\ai-briefing-gmail.json"
scp "$env:USERPROFILE\ai-briefing-gmail.json" piuser@briefing-pi.local:~/
```

**Linux or macOS**

```bash
python3 -m venv ~/.ai-briefing-gmail-venv
~/.ai-briefing-gmail-venv/bin/python -m pip install -r requirements.txt
~/.ai-briefing-gmail-venv/bin/python app/authorize_local_gmail.py ~/Downloads/desktop-client.json --gmail you@gmail.com --out ~/ai-briefing-gmail.json
scp ~/ai-briefing-gmail.json piuser@briefing-pi.local:~/
```

On the Pi, put the credential in root-only storage if it was just transferred. Verify the identity and authorization and inspect the log. Once verified, have me remove any transfer copy that I do not need for private backup.

```bash
sudo install -o root -g root -m 0600 ~/ai-briefing-gmail.json /etc/ai-briefing/gmail.json
sudo systemctl start ai-briefing-mail@gmail-check.service
sudo journalctl -u ai-briefing-mail@gmail-check.service -n 20 --no-pager
```

## Set up the editor

Use Codex by default if it is available to my personal account. Install or reuse it as the dedicated editor user and guide me through its browser sign-in. Keep the editor's credentials separate from the mail account. The shared app supplies the model instructions and output schema automatically. [Codex headless authentication](https://developers.openai.com/codex/auth#device-code-authentication)

```bash
sudo -H -u aibrief-editor bash -c 'cd && curl -fsSLo codex-install.sh https://chatgpt.com/codex/install.sh && sh codex-install.sh'
sudo -H -u aibrief-editor /var/lib/ai-briefing-editor/.local/bin/codex -c 'cli_auth_credentials_store="file"' login --device-auth
```

Set `BRIEFING_EDITOR=codex` in `/etc/ai-briefing/mail.env`. Confirm `editor.env` has the matching editor and its binary path. If I choose Claude Code, install it under `aibrief-editor`, set `BRIEFING_EDITOR=claude` in both files, and point `BRIEFING_EDITOR_BIN` to `/var/lib/ai-briefing-editor/.local/bin/claude`. Ask me to enter my key privately in `/etc/ai-briefing/anthropic.key`. Create the key file only if missing, with owner `root`, group `aibrief-editor`, and mode `0640`. This uses Claude Code's metered, tool-free mode. [Claude Code setup](https://code.claude.com/docs/en/setup)

If I choose the deterministic fallback, set `BRIEFING_EDITOR=off` in the mail configuration. The release watcher runs independently of the editor. When an editor is enabled, verify it on bundled evidence and check that it returns valid cards. This may use one inference call.

```bash
sudo systemctl start ai-briefing-editor.socket
sudo systemctl start ai-briefing-mail@editor-test.service
sudo journalctl -u ai-briefing-mail@editor-test.service -u 'ai-briefing-editor@*.service' -n 30 --no-pager
```

## Commission and start delivery

Have me apply [INSTINCT_GMAIL_HANDOFF_PROMPT.md](INSTINCT_GMAIL_HANDOFF_PROMPT.md) to Instinct. If using a Gmail filter, match either approved sender and subjects beginning `[AI Briefing]`. Apply the AI Briefing label and optionally mark as read and skip the inbox. Leave `[AI Alert]` outside that filter. Send the sample issue and separately labeled replay.

```bash
sudo systemctl start ai-briefing-mail@gmail-test.service
sudo systemctl start ai-briefing-mail@alert-test.service
```

Check the send receipts and ask me to verify both emails and iMessages. Tell me if Instinct requires manual retrieval. Confirm any Dot pilot or other deployment has stopped before enabling Pi production delivery.

```bash
sudo bash /opt/ai-briefing/enable.sh
systemctl list-timers --all 'ai-briefing-*'
```

Report the first issue date, time zone, alert cadence, commissioning results, and any unavailable sources. The Pi monitors major first-party OpenAI and Anthropic model releases every 30 minutes. Startup records a quiet baseline for reachable sources, and the timers resume after reboot.

## Maintain the Pi

Keep credentials under `/etc/ai-briefing` and back up `/var/lib/ai-briefing` privately to preserve issued briefs, coverage snapshots, and send receipts. If a send times out after dispatch, check Gmail Sent before clearing a delivery claim. Keep the claim if the email was already sent.

To update the installation, pause it, run `sudo bash pi/install.sh` from the repo root, verify the changed path, and re-enable it. Use these commands to inspect or pause it.

```bash
sudo journalctl -u 'ai-briefing-mail@*.service' -n 60 --no-pager
sudo systemctl disable --now ai-briefing-catchup.timer ai-briefing-watch.timer ai-briefing-editor.socket
```

If I want the approved sample counted in topic memory, record it once with the date I received it.

```bash
sudo -H -u aibrief-mail /opt/ai-briefing/.venv/bin/python -B /opt/ai-briefing/app/render_sample.py --seed-history /var/lib/ai-briefing --seen-day 2026-12-30
```

# AI Briefing on a Raspberry Pi

Your Pi checks public AI sources and emails your personal Gmail every other day at noon Pacific. It checks official OpenAI and Anthropic sources separately every 30 minutes for major model launches. Instinct turns each Catch-up email into a private File and sends a one-line iMessage. Breaking alerts have their own email and iMessage. The only network connections the Pi needs are outbound. There is no public briefing site or inbound webhook.

## 1. Install on the Pi

Use Raspberry Pi OS Lite (64-bit), a 64-bit Pi with at least 4 GB RAM for either editor option, and Python 3.11 or later. In Raspberry Pi Imager, set a hostname, your username, networking, and SSH with your public key if you want headless setup. Keep the Pi on your home network with no router port forwarding. The local code manages collection and delivery. Codex and Claude Code call their hosted models over the internet. [Raspberry Pi setup](https://www.raspberrypi.com/documentation/computers/getting-started.html)

From your computer, copy the ZIP to the Pi with SSH. Replace `piuser` and `briefing-pi.local` with your username and hostname. You can use its LAN IP if needed.

```bash
scp AI_Briefing_Pi.zip piuser@briefing-pi.local:~/
ssh piuser@briefing-pi.local
```

On the Pi:

```bash
sudo apt update
sudo apt install python3 python3-venv ca-certificates curl unzip
unzip AI_Briefing_Pi.zip
cd AI_Briefing_Pi
sudo bash install.sh
sudoedit /etc/ai-briefing/mail.env
```

Set `BRIEFING_GMAIL_ADDRESS` to your personal Gmail address. `BRIEFING_FIRST_DAY` is the first Catch-up date and anchors the two-day interval across month boundaries. The installer defaults to tomorrow in Pacific time. If you activate later, set it to your desired first date and enable the timers before noon Pacific that day. The installation creates separate Linux accounts for mail and editing and leaves the timers off.

## 2. Connect personal Gmail

Use your personal project `ai-briefing-519402` for the Gmail API and Google sign-in. The Pi runs both jobs, so you can do this from the browser without installing `gcloud` or deploying cloud compute. For this workflow the Gmail API Standard Tier carries no Google Cloud charges. [Gmail API usage limits](https://developers.google.com/workspace/gmail/api/reference/quota)

1. [Enable Gmail API](https://console.cloud.google.com/apis/library/gmail.googleapis.com?project=ai-briefing-519402) while signed into personal Gmail.
2. In [Google Auth Platform](https://console.cloud.google.com/auth/overview?project=ai-briefing-519402), configure Branding and select **External** under Audience. The authorization uses **gmail.send** plus basic identity to check which Gmail address signed in.
3. Under **Clients**, create a **Desktop app** client and download its JSON. For ongoing use, set the External app to **In production** before authorizing. In **Testing**, add your personal address as a test user and expect to reauthorize after publishing. Google normally expires refresh tokens for this scope after seven days in Testing. [Google desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app) · [Refresh token rules](https://developers.google.com/identity/protocols/oauth2#expiration) · [Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)

Unzip the bundle on the computer where you can open Google sign-in. From its `AI_Briefing_Pi` folder, run one of the following. Replace the downloaded JSON path and the example email. Select the same personal account in the browser. Give the output file a name you can locate when copying to the Pi.

**Windows PowerShell**

```powershell
py -m venv .gmail-venv
.\.gmail-venv\Scripts\python.exe -m pip install -r requirements.txt
.\.gmail-venv\Scripts\python.exe app/authorize_local_gmail.py "C:\path\to\desktop-client.json" --gmail you@gmail.com --out "$env:USERPROFILE\ai-briefing-gmail.json"
scp "$env:USERPROFILE\ai-briefing-gmail.json" piuser@briefing-pi.local:~/
```

**macOS or Linux**

```bash
python3 -m venv .gmail-venv
.gmail-venv/bin/python -m pip install -r requirements.txt
.gmail-venv/bin/python app/authorize_local_gmail.py ~/Downloads/desktop-client.json --gmail you@gmail.com --out ~/ai-briefing-gmail.json
scp ~/ai-briefing-gmail.json piuser@briefing-pi.local:~/
```

On the Pi, put the refresh credential in root-only storage and check it. After the check succeeds, delete the transfer copy in your Pi home directory. Keep the original only in private storage if you need it for recovery. Keep credentials out of shared folders, version control, and agent prompts.

```bash
sudo install -o root -g root -m 0600 ~/ai-briefing-gmail.json /etc/ai-briefing/gmail.json
sudo systemctl start ai-briefing-mail@gmail-check.service
sudo journalctl -u ai-briefing-mail@gmail-check.service -n 20 --no-pager
```

## 3. Pick one editor

**Codex** is the place to start if your personal ChatGPT plan includes Codex and you want to use that allowance. Install it and authorize it as the dedicated editor user so the login belongs to that service. Device authorization gives you a URL and code to open in your own browser. [Codex installer](https://developers.openai.com/codex/quickstart) · [Headless device authorization](https://developers.openai.com/codex/auth#device-code-authentication)

```bash
sudo -H -u aibrief-editor bash -c 'cd && curl -fsSLo codex-install.sh https://chatgpt.com/codex/install.sh && sh codex-install.sh'
sudo -H -u aibrief-editor /var/lib/ai-briefing-editor/.local/bin/codex -c 'cli_auth_credentials_store="file"' login --device-auth
sudoedit /etc/ai-briefing/mail.env
```

Set `BRIEFING_EDITOR=codex` in `mail.env`. The installer sets the matching provider and binary path in `editor.env`.

**Claude Code** is an alternative. This package uses its bare, tool-free mode with a personal Anthropic API key and metered API usage. [Claude Code setup](https://code.claude.com/docs/en/setup) · [Headless mode](https://code.claude.com/docs/en/headless) · [CLI options](https://code.claude.com/docs/en/cli-reference)

```bash
sudo -H -u aibrief-editor bash -c 'cd && curl -fsSLo claude-install.sh https://claude.ai/install.sh && bash claude-install.sh'
sudo test -e /etc/ai-briefing/anthropic.key || sudo install -o root -g aibrief-editor -m 0640 /dev/null /etc/ai-briefing/anthropic.key
sudoedit /etc/ai-briefing/anthropic.key
sudoedit /etc/ai-briefing/editor.env /etc/ai-briefing/mail.env
```

Set `BRIEFING_EDITOR=claude` in both environment files. In `editor.env`, set `BRIEFING_EDITOR_BIN=/var/lib/ai-briefing-editor/.local/bin/claude`. The default key path is `/etc/ai-briefing/anthropic.key`.

Verify the editor using bundled evidence. This may use one inference call. It prints a count of validated cards.

```bash
sudo systemctl start ai-briefing-editor.socket
sudo systemctl start ai-briefing-mail@editor-test.service
sudo journalctl -u ai-briefing-mail@editor-test.service -u 'ai-briefing-editor@*.service' -n 30 --no-pager
```

You can also leave `BRIEFING_EDITOR=off`. The Pi then sends a basic source-based Catch-up without model-written lessons. That path also keeps working when an enabled editor is unavailable. Breaking-alert selection always uses publisher evidence and deterministic rules.

## 4. Give Instinct the plain-text prompt and test both paths

Paste [Instinct.txt](Instinct.txt) into Instinct once, with your personal Gmail connected. Ask it to confirm the Gmail arrival trigger or recurring Gmail check it actually saved. A trigger is what makes the flow unattended. The email body already contains the detailed instructions to build each issue.

Update your Gmail filter to match the personal sender and subjects beginning **[AI Briefing] Catch-up**. You can apply your existing **AI Briefing** label, mark these messages as read, and skip the inbox. Keep **[AI Alert]** outside that filter. Instinct’s check should include archived and already-read mail. [Gmail filters](https://support.google.com/mail/answer/6579)

From the Pi, send the accepted sample and a clearly labeled mock alert separately:

```bash
sudo systemctl start ai-briefing-mail@gmail-test.service
sudo systemctl start ai-briefing-mail@alert-test.service
```

The Catch-up test sends at most once per day. The alert test sends once per installation archive. Confirm both in Gmail. Then wait for Instinct’s saved trigger or polling schedule and verify you receive a one-line iMessage with the private File link and a separate 🚨 TEST REPLAY iMessage. If Instinct only offers manual retrieval, you can still automate the Pi and Gmail, and the Instinct step will require opening the conversation.

## 5. Enable both schedules

```bash
sudo bash /opt/ai-briefing/enable.sh
systemctl list-timers --all 'ai-briefing-*'
```

Activation verifies Gmail and establishes a quiet baseline for each reachable release source. The release watcher checks published announcements for a new flagship model at the next half-hour tick. It may take longer if a publisher delays its announcement or Instinct polls Gmail less frequently. The Pi needs power and a network connection. Timers resume after reboot. A missed wake-up may trigger once on restart, with the Catch-up date gate still applied.

## How the workflow stays consistent

| Component | Responsibility |
| --- | --- |
| `app/sources.json` | Active OpenAI and Anthropic sources, arXiv AI and robotics feeds, independent newsletters, and selected GitHub projects. The separate curated-links list is a reference. Edit the active feed list to change automatic coverage. |
| `app/briefing.py` | Ranks evidence from the last two days, de-emphasizes routine aerospace news, and keeps individual maintainer threads out of the main cards. Public X links found in source material stay in a separate conversation-leads section. |
| `app/editor_prompt.txt` and `app/editorial-schema.json` | Editable reporting instructions and the structured output contract. Python validates evidence IDs and output before building the issue. The editor receives only selected public evidence and compact coverage history. |
| `app/reader.py` and `app/issue_template.html` | Repeatable Catch-up layout and Gmail packet. Fixed-height swipe cards, relevant sourced charts where available, labeled source chips, and concise methods and terminology in the expandable deep dive. |
| `app/release_watch.py` | First-party flagship release rules for OpenAI and Anthropic. Commentary, routine updates, and public X leads stay out of breaking alerts. |
| `/var/lib/ai-briefing` | Private issue archive, exact sent packets, coverage snapshots, and send receipts. Seven days of story deduplication and 21 days of concept memory survive restarts. Codex or Claude Code runs under a separate account without access to this directory or to Gmail credentials. |

To edit sources, output rules, or editorial framing, change the corresponding file in the unpacked folder and reinstall after pausing. The private state and service configuration persist independently of your code. For optional memory of the approved RSI sample, run this once using the date you actually received it. Replace the example date. The sample’s concepts age out on the same schedule as future concepts.

```bash
sudo -H -u aibrief-mail /opt/ai-briefing/.venv/bin/python -B /opt/ai-briefing/app/render_sample.py --seed-history /var/lib/ai-briefing --seen-day 2026-12-30
```

## Status, backup, and pause

```bash
sudo journalctl -u 'ai-briefing-mail@*.service' -n 60 --no-pager
sudo systemctl disable --now ai-briefing-catchup.timer ai-briefing-watch.timer ai-briefing-editor.socket
```

Leave one deployment sending at a time. Keep a private backup of `/var/lib/ai-briefing` to carry history and send receipts to a replacement Pi. A send that times out after dispatch leaves a claim under `deliveries/`. Check Gmail Sent before moving a claim out of the way. If the message is already in Sent, keep the claim to prevent a second copy. To update the package, pause it, rerun `install.sh`, and re-enable it after verifying the relevant changes.

For a local preview, open `app/AI_Briefing_Sample.html` from the extracted folder. To run the offline tests on a Pi or another Linux machine:

```bash
python3 -m venv .test-venv
.test-venv/bin/python -m pip install -r requirements.txt
.test-venv/bin/python -B -m unittest discover -s app -q
PYTHONPATH=app .test-venv/bin/python -B -m unittest discover -s tests -q
```

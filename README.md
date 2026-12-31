# AI Briefing

The shared app collects and ranks stories, renders Catch-up issues, and formats email for Instinct. Run it on a Raspberry Pi or give Dot the same repo as its briefing specification. Instinct turns approved emails into private Files and iMessage notifications.

## Copy-paste prompts

| File | Where to paste it |
| --- | --- |
| **[PI_SETUP_AGENT_PROMPT.md](PI_SETUP_AGENT_PROMPT.md)** | Give this to Codex or another coding agent running from the repo root on the Pi. |
| **[DOT_BRIEFING_PROMPT.md](DOT_BRIEFING_PROMPT.md)** | Give this to Dot to run the dated briefing pilot. |
| **[INSTINCT_GMAIL_HANDOFF_PROMPT.md](INSTINCT_GMAIL_HANDOFF_PROMPT.md)** | Give this to Instinct once to set up Gmail intake and iMessage delivery. |

Replace the email placeholders in the copied Dot and Instinct prompts. Keep the public repo copy generic.

## Repo map

| Path | What lives there |
| --- | --- |
| [app/](app/) | The one briefing engine, renderer, Gmail delivery code, and history logic. Start with [briefing.py](app/briefing.py) for the runner and [reader.py](app/reader.py) for the output. |
| [app/config/](app/config/) | Sources, topic rules, and the concept vocabulary. |
| [app/llm/](app/llm/) | Internal model instructions and schema. The app reads the [editor instructions](app/llm/BRIEFING_EDITOR_INSTRUCTIONS.md) during synthesis and the [Instinct layout instructions](app/llm/INSTINCT_FILE_LAYOUT_INSTRUCTIONS.md) when building each email. |
| [app/templates/](app/templates/) | The standalone HTML renderer template. |
| [app/fixtures/](app/fixtures/) | Recorded evidence for offline runs and tests. |
| [pi/](pi/) | Installer, startup checks, and systemd units that run the shared app on the Pi. |
| [tests/](tests/) | Offline tests for the shared engine and Pi integration. |
| [requirements.txt](requirements.txt) | Python dependencies for Gmail authorization and delivery. |

Generate the approved sample HTML from the repo root and open the resulting file in a browser. This runs offline.

```bash
python3 -B app/render_sample.py --output /tmp/ai-briefing-sample.html
```

Use `--format instinct` with a text output path to preview the same issue as a Gmail packet. Run the tests with `PYTHONPATH=app python3 -B -m unittest discover -s tests`.

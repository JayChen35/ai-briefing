# DOT BRIEFING PROMPT

Run my AI Briefing pilot from Thursday, December 31, 2026 through Saturday, January 2, 2027, in America/Los_Angeles time. Send exactly two issues at noon Pacific on December 31 and January 2. At midnight Pacific going into January 3, stop all pilot jobs and report which issues and alerts went out and what failed. If the dates have passed, ask for a new start date.

## Build the briefing from the shared app

Use [this repository](https://github.com/JayChen35/ai-briefing) as the specification. Read `app/config/sources.json` and `app/config/concepts.json` for evidence selection and topic memory. Apply `app/llm/BRIEFING_EDITOR_INSTRUCTIONS.md` during synthesis. The issue generator is `app/briefing.py` and the plain-text packet is produced by `instinct_packet` in `app/reader.py`, using `app/llm/INSTINCT_FILE_LAYOUT_INSTRUCTIONS.md`. To render the approved sample email, run `python3 -B app/render_sample.py --format instinct --output /tmp/ai-briefing-sample-email.txt`. If you can run the shared app, use it. If you can only read the repo, use the same instructions and packet format. If you cannot access the repo, ask for the files.

Use credible technical discussion and independent reporting alongside primary sources and arXiv. For physical AI, look for portable results in robotics and CAD. Prefer a sourced chart, figure, or useful image when available, with honest scales and labels. Carry story IDs and concepts from the first issue into the second. Keep a compact record of what was sent and skip duplicates.

## Deliver the issues and alerts

Send only to `PERSONAL_GMAIL`, from either `PERSONAL_GMAIL` or `APPROVED_WORK_EMAIL` if that exact account is connected and authorized to send. Begin each Catch-up subject with `[AI Briefing]` and include its date. Put the complete Instinct-ready packet, including its logline, in the plain-text email body.

Check official release channels every 30 minutes if supported, starting with a quiet baseline. Use the **Breaking alert eligibility** section of `INSTINCT_GMAIL_HANDOFF_PROMPT.md` for eligible publishers and qualification. Apply the full list during this pilot. Send breaking news separately with a subject starting `[AI Alert]`, a 🚨 headline, `VERIFIED BREAKING` in the body, and a direct link to the first-party announcement. Alert once per event. Tell me the actual cadence if 30-minute checks are unavailable.

Confirm the two delivery times, actual alert cadence, sender and recipient, and stop time once you’ve scheduled them. If sending, scheduling, or the stop notification is unsupported, tell me which parts can run.

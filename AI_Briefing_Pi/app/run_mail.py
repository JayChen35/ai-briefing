"""Run one on-device briefing task from the mail service."""

import os
import sys

import briefing
import gmail_delivery


COMMANDS = {
    "issue": ["issue", "--scheduled", "--send"],
    "watch": ["watch", "--send"],
    "gmail-check": ["gmail-check"],
    "gmail-test": ["gmail-test"],
}


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in (*COMMANDS, "editor-test", "alert-test"):
        raise SystemExit("Choose issue, watch, gmail-check, gmail-test, alert-test, or editor-test")
    job = sys.argv[1]
    state = os.environ.get("STATE_DIRECTORY", "/var/lib/ai-briefing")
    if job == "alert-test":
        sender = gmail_delivery.GmailSender.from_env()
        archive = briefing.Archive(state, None)
        gmail_delivery.deliver_once(
            archive,
            sender,
            "commissioning/alert-test",
            "[AI Alert] 🚨 TEST REPLAY · Delivery check",
            "VERIFIED BREAKING · TEST REPLAY · DELIVERY CHECK ONLY\n\n"
            "🚨 TEST REPLAY: This is a test of the breaking-alert path.\n"
            "Source link for testing: https://www.anthropic.com/news\n\n"
            "Keep TEST REPLAY in the iMessage and bold the test headline if supported.\n",
        )
        return
    if job == "editor-test":
        if os.environ.get("BRIEFING_EDITOR", "off") == "off" or not os.environ.get("BRIEFING_EDITOR_SOCKET"):
            raise SystemExit("Configure and enable the editor socket before testing it.")
        fixture = briefing.HERE / "fixtures/rsi.json"
        result = briefing.use_model(briefing.parse_fixture(fixture), [])
        print(f"Editor returned {len(result['cards'])} valid cards from the bundled fixture.")
        return
    args = list(COMMANDS[job])
    if job == "issue" and os.environ.get("BRIEFING_EDITOR", "off") != "off":
        args += ["--use-model"]
    sys.argv[1:] = args + ["--archive", state, "--bucket", ""]
    briefing.main()


if __name__ == "__main__":
    main()

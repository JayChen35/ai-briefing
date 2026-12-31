"""Render the edited RSI retrospective offline, with hand-checked visuals."""

from argparse import ArgumentParser
from datetime import date
from pathlib import Path

from briefing import Archive, dumps
from learning_history import snapshot
from reader import instinct_packet, render
from sample_issue import sample_issue


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--format", choices=("html", "instinct", "alert-replay"), default="html")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--seed-history", type=Path, metavar="ARCHIVE",
                        help="Record the sample lessons as previously published in a local archive")
    parser.add_argument("--seen-day", type=date.fromisoformat, help="Date to record for the sample")
    args = parser.parse_args()
    issue = sample_issue()
    if args.format == "alert-replay":
        issue["breaking"] = {
            "headline":"Anthropic releases Claude Opus and Sonnet 5.6",
            "date":"Dec 21, 2026",
            "evidence_id":"release",
            "replay":True,
        }
    if args.format in ("instinct", "alert-replay"):
        name = "AI_Briefing_Alert_Test.txt" if args.format == "alert-replay" else "AI_Briefing_Instinct.txt"
        target = args.output or Path(name)
        target.write_text(instinct_packet(issue), encoding="utf-8")
    else:
        target = args.output or Path("AI_Briefing_Sample.html")
        target.write_text(render(issue), encoding="utf-8")
    if args.seed_history:
        marker = snapshot(issue)
        marker["day"] = (args.seen_day or date.fromisoformat(issue["day"])).isoformat()
        marker["stories"] = []
        # The optional sample marker cannot occupy a live issue slot.
        archive = Archive(args.seed_history)
        if not archive.put_once("coverage/sample.json", dumps(marker)):
            print("Existing sample coverage: coverage/sample.json")

"""Render the edited RSI retrospective offline, with hand-checked visuals."""

from argparse import ArgumentParser
from datetime import date
from pathlib import Path

from briefing import Archive, dumps
from learning_history import snapshot
from reader import instinct_packet, render


EVIDENCE = [
    ("pilot","Anthropic pilot","https://www.anthropic.com/news/piloting-a-speed-limit","primary","Safety"),
    ("godel","Waiting for Gödel","https://arxiv.org/abs/2612.06167","preprint","Research"),
    ("metr","METR’s internal R&D assessment","https://metr.org/blog/2026-11-05-anthropic-ai-rd-acceleration-assessment/","independent","Safety"),
    ("horizon","METR’s time-horizon method","https://metr.org/time-horizons/","independent","Methods"),
    ("cad","CADAgentBench","https://arxiv.org/abs/2612.06015","preprint","Physical AI"),
    ("robot","Physical Intelligence’s π₁ report","https://www.pi.website/blog/pi1","primary","Physical AI"),
    ("release","Claude 5.6 release","https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6","primary","Frontier"),
    ("benchmark","Artificial Analysis benchmark","https://artificialanalysis.ai/models/claude-opus-5-6","independent","Frontier"),
    ("roundup","Release-day conversation roundup","https://www.advanceintelligence.ai/2026-12-21","commentary","Builders")
]


def flow(label, steps, caption):
    return {"kind":"flow","label":label,"steps":[{"label":title,"detail":body} for title,body in steps],"caption":caption}


CARDS = [
    {"id":"pilot","headline":"Anthropic tested a two-week AI R&D pause",
     "why":"A new internal model could still be used for safety work while Anthropic delayed selected uses for capabilities research.",
     "caveat":"The pause applied to specific work inside the lab.",
     "related_ids":["release"],
     "visual":{"kind":"timeline","label":"Two tracks during the internal pilot",
        "start":"Model trigger","end":"Day 14","lanes":[
            {"label":"Capabilities work","status":"Selected uses on hold","tone":"hold"},
            {"label":"Safety work","status":"Permitted uses continued","tone":"open"}],
        "caption":"The waiting period covered selected capabilities work."}},
    {"id":"godel","headline":"A better harness faces a second test",
     "why":"Agents improved their harnesses on tasks. When the edited agents had to produce the next improvement, gains were inconsistent.",
     "caveat":"Five models and three benchmarks. The study kept model weights fixed.",
     "visual":flow("The comparison that isolates editing ability",
        [("Two editors","Original and edited agent"),("Same targets","Copies of the same harnesses"),("Same budget","Compare the gains from their edits")],
        "Study design from Waiting for Gödel.")},
    {"id":"metr","headline":"METR looked for acceleration inside a working lab",
     "why":"The assessors used internal Anthropic data and interviews to investigate where AI was already speeding up research.",
     "caveat":"Unusual access to one lab gave METR detailed evidence and limited comparability across labs.",
     "related_ids":["horizon"],
     "visual":{"kind":"range","label":"Acceleration in METR’s AECI trend",
        "low":1.5,"high":2.8,"value":1.9,"min":1.0,"max":3.0,
        "caption":"95% confidence interval. AECI tracks capabilities relevant to AI R&D."}},
    {"id":"cad","headline":"A CAD agent can pass its checks and still fail the part",
     "why":"Agents built and tested designs in a CAD sandbox. A separate judge rebuilt the part and checked loads the agent hadn’t seen.",
     "caveat":"That separation is what makes the benchmark useful for engineering workflows.",
     "visual":{"kind":"bars","label":"Best design feasibility on CADAgentBench",
        "scale":100,"axis":"0–100% feasibility",
        "rows":[{"label":"Visible load checks alone","display":"98%","value":98},
                {"label":"Final judge with held-out loads","display":"70%","value":70}],
        "caption":"Redrawn from the paper’s design-track results. The comparison shows top feasibility under each set of checks."}},
    {"id":"robot","headline":"A robot lab measures how far a run gets",
     "why":"Physical Intelligence reported just under seven minutes for π₁ on its physical task horizon, up from 39 seconds for π₀.₇.",
     "caveat":"The reported threshold is 50% of task steps completed.",
     "related_ids":["horizon"],
     "visual":{"kind":"bars","label":"Physical task horizon · lab-reported",
        "rows":[{"label":"π₀.₇","display":"39 sec","value":39},
                {"label":"π₁","display":"Just under 7 min","value":420,"limit":True}],
        "scale":420, "axis":"0–420 seconds", "caption":"Duration is measured by expert teleoperation. The dashed end marks an upper bound near seven minutes."}}
]


def lesson(concept,title,method,example,check,ids):
    return {"concept":concept,"title":title,"method":method,"example":example,"check":check,"ids":ids}


LESSONS = [
    lesson("editor-target","Editor–target crossover",
           "Give the original and modified agents copies of the same target harness. Match the editing budget. Compare the downstream score improvements from the edits each produces.",
           "Illustrative example. Both editors start from a harness that scores 40. Original editor gets it to 48 and modified editor to 54. The estimated editing advantage is 6 points on that target, before repeating the test across others.",
           "A strong target can have little headroom. Testing both editors on several common targets helps separate the editor’s skill from how easy the target was to improve.",
           ["godel"]),
    lesson("time-horizon","METR’s 50% versus 80% time horizon",
           "Plot whether agents complete tasks against the time human experts take on those tasks. Fit a success-probability curve. Read the human task duration where it crosses the chosen reliability threshold.",
           "Illustrative example. A 50% horizon of one hour and an 80% horizon of 15 minutes describes different reliability levels on the same task suite.",
           "Read the x-axis as human-expert task duration. Record agent runtime separately, and ask which tasks, setup, and reliability threshold produced the horizon.",
           ["horizon","metr"]),
    lesson("holdout-verifier","An in-loop solver and an isolated verifier",
           "The agent uses solver feedback to improve a part. The isolated verifier rebuilds the submission and applies extra tests away from the agent’s optimization loop.",
           "In the paper’s nose-wheel fork example, the final judge rebuilds a clean STEP solid and evaluates ten load cases, including withheld cases.",
           "For a real design review, ask which load cases were visible to the optimizer. Report feasibility separately from how much mass it removed.",
           ["cad"]),
    lesson("partial-progress","Step progress versus episode success",
           "Physical Intelligence annotates which steps completed and fits the fraction completed against the time an expert takes on the same robot. The 50% crossing is its physical horizon.",
           "In a six-step toy task, completing three steps in every run yields 50% step progress and 0% full-episode success. The two metrics answer different questions.",
           "Read the y-axis before comparing robot and software horizons. Report mean step progress and full-episode success as separate quantities.",
           ["robot","horizon"]),
    lesson("deployment-tripwire","The trigger and the scope of a safety pause",
           "A trigger determines when a waiting period starts. The scope determines what teams can and cannot do during it. Both need a rule before a lab can test compliance.",
           "Anthropic started its 14-day pilot after an internal model showed a clearer edge in some R&D-related abilities than on overall early evaluations. Selected capabilities work paused while permitted safety work continued.",
           "Look for how borderline cases are decided, what counts as restricted work, and what evidence was collected before the pause ended.",
           ["pilot"]),
]

SOURCE_CHIPS = {
    "pilot": ("Anthropic", "Anthropic · Safety pilot"),
    "godel": ("arXiv", "arXiv · Waiting for Gödel"),
    "metr": ("METR", "METR · R&D assessment"),
    "horizon": ("METR", "METR · Horizon method"),
    "cad": ("arXiv", "arXiv · CADAgentBench"),
    "robot": ("Physical Intelligence", "Physical Intelligence · π₁ report"),
    "release": ("Anthropic", "Anthropic · Claude 5.6 release"),
    "benchmark": ("Artificial Analysis", "Artificial Analysis · Benchmark"),
    "roundup": ("Advance Intelligence", "Advance Intelligence · Roundup"),
}


def sample_issue():
    return {"schema_version":2,"day":"2026-12-30",
            "editorial":{"headline":"The next improvement",
                         "deck":"A retrospective on long-horizon agents, how to measure progress, and whether improvements compound.",
                         "cards":CARDS,"deep_dive":LESSONS},
            "logline":"Five stories on AI self-improvement, from Anthropic’s internal safety pause to the tests that reveal where CAD agents and robots fall short.",
            "evidence":[{"id":key,"source":name,"url":url,"tier":tier,"topic":topic,
                         "publisher":SOURCE_CHIPS[key][0],"chip_label":SOURCE_CHIPS[key][1]}
                        for key,name,url,tier,topic in EVIDENCE],
            "social_leads":[{"evidence_id":"roundup","related_ids":["benchmark"],"url":"https://x.com/ArtificialAnlys/status/2135099265554997386"}],
            "coverage_failures":[]}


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

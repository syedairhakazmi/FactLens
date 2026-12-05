"""
Runner for the Wikipedia trap set (wiki_trap_battery.py).

Runs every claim through the English pipeline (app.pipeline.run_pipeline) and writes a report that shows, for each claim, the
verdict AND the Wikipedia sentence that decided it with its relevance score, so a right verdict reached from an off-topic sentence
is visible. Writes tests/wiki_trap_results.md and tests/wiki_trap_results.json (both UTF-8) and the raw trace tests/wiki_trap_trace.jsonl.

Usage (from backend/, with the backend stopped so the GPU is free):
    python3.11 -m tests.run_wiki_trap_set
    python3.11 -m tests.run_wiki_trap_set --wikipedia-only     (skip the corpora so EVERY claim goes to Wikipedia: a stress test
                                                                of the Wikipedia judging, not the real pipeline; the report says so)
    FACTLENS_WIKI_MIN_RELEVANCE=-4 python3.11 -m tests.run_wiki_trap_set     (same run with the relevance rule on)
Needs the internet (Wikipedia). Uses no Groq.
"""

import json
import os
import sys
import time
import traceback
from collections import Counter, defaultdict

if hasattr (sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure (encoding = "utf-8", errors = "replace")
        sys.stderr.reconfigure (encoding = "utf-8", errors = "replace")
    except Exception:
        pass

HERE = os.path.dirname (os.path.abspath (__file__))
sys.path.insert (0, os.path.join (HERE, ".."))
sys.path.insert (0, HERE)

os.environ.setdefault ("FACTLENS_WIKI_CONTACT", "https://github.com/syedairhakazmi/FactLens")
TRACE_PATH = os.path.join (HERE, "wiki_trap_trace.jsonl")
RESULTS_MD = os.path.join (HERE, "wiki_trap_results.md")
RESULTS_JSON = os.path.join (HERE, "wiki_trap_results.json")
os.environ ["FACTLENS_WIKI_TRACE"] = TRACE_PATH

import app  # noqa: F401  (sets USE_TF=0 before transformers is imported)
from app.pipeline import run_pipeline
import app.pipeline as pipeline_module
from wiki_trap_battery import CASES

WIKIPEDIA_ONLY = "--wikipedia-only" in sys.argv
if WIKIPEDIA_ONLY:
    pipeline_module.retrieve = lambda *args, **kwargs: []
    pipeline_module.retrieve_translated = lambda *args, **kwargs: []

def sub_verdicts (pipeline_result):
    found = []
    for item in pipeline_result.claims:
        if item.status == "Fact" and item.verification is not None:
            found.append (item.verification.verdict)
        else:
            found.append (item.status)
    return found

def grade (truth, overall):
    if truth == "true":
        return "RIGHT" if overall == "Supported" else ("WRONG" if overall == "Refuted" else "NEI")
    return "RIGHT" if overall == "Refuted" else ("WRONG" if overall == "Supported" else "NEI")

def new_trace_records (offset):
    if not os.path.exists (TRACE_PATH):
        return []
    with open (TRACE_PATH, "rb") as file:
        file.seek (offset)
        text = file.read ().decode ("utf-8", errors = "replace")
    return [json.loads (line) for line in text.splitlines () if line.strip ()]

def deciding_row (record):
    return next ((row for row in record ["candidates"] if row ["id"] == record ["deciding_id"]), None)

def main ():
    print ("Wikipedia trap set: " + str (len (CASES)) + " claims" + (" (wikipedia-only stress test)" if WIKIPEDIA_ONLY else ""))
    print ("relevance cutoff: " + (os.environ.get ("FACTLENS_WIKI_MIN_RELEVANCE") or "off"))
    if os.path.exists (TRACE_PATH):
        os.remove (TRACE_PATH)
    run_pipeline ("Paris is the capital of France.")          # warm-up: loads the models before the first timed claim
    if os.path.exists (TRACE_PATH):
        os.remove (TRACE_PATH)
    results = []
    started = time.time ()
    for number, case in enumerate (CASES, 1):
        offset = os.path.getsize (TRACE_PATH) if os.path.exists (TRACE_PATH) else 0
        try:
            outcome = run_pipeline (case ["text"])
            overall = outcome.overall_verdict
            subs = sub_verdicts (outcome)
        except Exception:
            overall, subs = "CRASH", []
            traceback.print_exc ()
        records = new_trace_records (offset)
        wikipedia = []
        for record in records:
            row = deciding_row (record)
            wikipedia.append ({"claim": record ["claim"], "verdict": record ["verdict"],
                               "page": row ["title"] if row else None, "sentence": row ["sentence"] if row else None,
                               "relevance": row ["relevance"] if row else None,
                               "entailment": row ["entailment"] if row else None, "contradiction": row ["contradiction"] if row else None})
        decided_by_wikipedia = any (item ["verdict"] in ("Supported", "Refuted") for item in wikipedia)
        results.append ({"text": case ["text"], "cat": case ["cat"], "truth": case ["truth"], "group": case ["group"],
                         "overall": overall, "subs": subs, "grade": grade (case ["truth"], overall),
                         "decided_by": "wikipedia" if decided_by_wikipedia else ("corpus" if wikipedia == [] else "wikipedia (no verdict)"),
                         "wikipedia": wikipedia})
        print ("  %3d/%d %-5s %-19s %s" % (number, len (CASES), results [-1] ["grade"], overall, case ["text"] [:70]), flush = True)

    # pairs: a claim and its negation must not both be Supported or both Refuted
    groups = defaultdict (list)
    for item in results:
        if item ["group"]:
            groups [item ["group"]].append (item)
    violations = [name for name, members in groups.items ()
                  if len (members) == 2 and members [0] ["overall"] == members [1] ["overall"] and members [0] ["overall"] in ("Supported", "Refuted")]

    counts = Counter (item ["grade"] for item in results)
    by_cat = defaultdict (Counter)
    for item in results:
        by_cat [item ["cat"]] [item ["grade"]] += 1
    lines = ["# Wikipedia trap set results", "",
             "Run: " + time.strftime ("%Y-%m-%d %H:%M") + " | " + str (len (results)) + " claims in " + str (int (time.time () - started)) + " s | "
             + ("**wikipedia-only stress test (corpora skipped)**" if WIKIPEDIA_ONLY else "real pipeline (corpora first, Wikipedia as the last resort)")
             + " | relevance cutoff: " + (os.environ.get ("FACTLENS_WIKI_MIN_RELEVANCE") or "off"), "",
             "RIGHT = the verdict matches the label. WRONG = the opposite verdict. NEI = Not Enough Evidence (or not a claim).", "",
             "| Category | RIGHT | WRONG | NEI |", "|---|---|---|---|"]
    for cat, counter in by_cat.items ():
        lines.append ("| %s | %d | %d | %d |" % (cat, counter ["RIGHT"], counter ["WRONG"], counter ["NEI"]))
    lines += ["| **total** | **%d** | **%d** | **%d** |" % (counts ["RIGHT"], counts ["WRONG"], counts ["NEI"]), "",
              "Pairs where a claim and its negation got the same Supported/Refuted verdict: " + (", ".join (violations) if violations else "none"), "",
              "## WRONG verdicts", ""]
    wrong = [item for item in results if item ["grade"] == "WRONG"]
    if not wrong:
        lines.append ("none")
    for item in wrong:
        lines.append ("- **" + item ["text"] + "** (label " + item ["truth"] + ") -> " + item ["overall"] + ", decided by " + item ["decided_by"])
        for entry in item ["wikipedia"]:
            if entry ["verdict"] in ("Supported", "Refuted"):
                lines.append ("  - Wikipedia page **" + str (entry ["page"]) + "**, relevance " + str (entry ["relevance"]) + ": " + str (entry ["sentence"]) [:240])
    lines += ["", "## Every claim", "",
              "'On topic?' is blank for you to fill in: does the evidence sentence really bear on the claim (y/n)?", "",
              "| # | Claim | Label | Verdict | Grade | Decided by | Relevance | Wikipedia page | Evidence sentence | On topic? |", "|---|---|---|---|---|---|---|---|---|---|"]
    for number, item in enumerate (results, 1):
        entry = next ((e for e in item ["wikipedia"] if e ["verdict"] in ("Supported", "Refuted")), item ["wikipedia"] [0] if item ["wikipedia"] else None)
        lines.append ("| %d | %s | %s | %s | %s | %s | %s | %s | %s | |" % (
            number, item ["text"], item ["truth"], item ["overall"], item ["grade"], item ["decided_by"],
            "" if not entry or entry ["relevance"] is None else entry ["relevance"], "" if not entry else (entry ["page"] or ""),
            "" if not entry or not entry ["sentence"] else entry ["sentence"].replace ("|", "/") [:150]))
    with open (RESULTS_MD, "w", encoding = "utf-8") as file:
        file.write ("\n".join (lines) + "\n")
    with open (RESULTS_JSON, "w", encoding = "utf-8") as file:
        json.dump (results, file, ensure_ascii = False, indent = 1)
    print ("\nRIGHT %d | WRONG %d | NEI %d | pairs with the same verdict: %d" % (counts ["RIGHT"], counts ["WRONG"], counts ["NEI"], len (violations)))
    print ("report: " + RESULTS_MD)

if __name__ == "__main__":
    main ()

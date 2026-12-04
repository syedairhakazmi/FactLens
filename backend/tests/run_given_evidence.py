"""
Runner for the given-evidence set (wiki_given_evidence_set.py).

For every case the one given sentence is the ONLY evidence handed to the real Wikipedia judging code
(app.verification.wikipedia_verifier.verify_with_wikipedia): retrieval, the network and Wikipedia's own search are bypassed, so what
is measured is the judging rules alone. Uses the NLI model and the relevance model (GPU if free); no internet, no Groq.

Usage (from backend/, backend stopped so the GPU is free):
    python3.11 -m tests.run_given_evidence
    FACTLENS_WIKI_MIN_RELEVANCE=-4 python3.11 -m tests.run_given_evidence      (same cases with the relevance rule on)
Writes tests/given_evidence_results.md and .json (UTF-8) and prints a summary with a cutoff table.
"""

import json
import os
import sys
import time
import statistics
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

TRACE_PATH = os.path.join (HERE, "given_evidence_trace.jsonl")

import app  # noqa: F401  (sets USE_TF=0 before transformers is imported)
import app.pipeline  # noqa: F401  (same import order as the other runners)
import app.verification.wikipedia_verifier as wv
from app.retrieval.searcher import RetrievedPassage
from wiki_given_evidence_set import CASES, grade

def judge (claim, sentence, number):
    # the verdict of the real Wikipedia judging code when `sentence` is the only candidate
    passage = RetrievedPassage (text = "Given evidence: " + sentence, source = "Given evidence", bm25_score = 1.0, embedding_score = 0.0,
                                combined_score = 1.0, passage_id = "given_" + str (number), title = "Given evidence")
    wv.retrieve_wikipedia = lambda claim_text, top_k = 8: [passage]
    wv.fetch_wikipedia_passages = lambda claim_text: []        # no page records: the "unknown entity" early exit is skipped too
    wv.is_enabled = lambda: True
    offset = os.path.getsize (TRACE_PATH) if os.path.exists (TRACE_PATH) else 0
    result, _deciding = wv.verify_with_wikipedia (claim)
    row = None
    if os.path.exists (TRACE_PATH):
        with open (TRACE_PATH, "rb") as file:
            file.seek (offset)
            lines = [line for line in file.read ().decode ("utf-8", errors = "replace").splitlines () if line.strip ()]
        if lines:
            candidates = json.loads (lines [-1]) ["candidates"]
            row = candidates [0] if candidates else None
    return result.verdict, row, result.reason

def main ():
    # set here, not at import: the data checks import this module and must not change the environment of other tests
    os.environ ["FACTLENS_WIKI_TRACE"] = TRACE_PATH
    os.environ ["FACTLENS_WIKI_CONTEXT"] = "0"          # the given sentence is judged as written: no coreference model needed
    cutoff = os.environ.get ("FACTLENS_WIKI_MIN_RELEVANCE") or "off"
    print ("Given-evidence set: " + str (len (CASES)) + " cases | relevance cutoff: " + cutoff)
    if os.path.exists (TRACE_PATH):
        os.remove (TRACE_PATH)
    results = []
    for case in CASES:
        verdict, row, reason = judge (case ["claim"], case ["sentence"], case ["id"])
        level, meaning = grade (case ["expect"], verdict)
        results.append ({**case, "verdict": verdict, "level": level, "meaning": meaning, "reason": reason,
                         "relevance": row ["relevance"] if row else None, "entailment": row ["entailment"] if row else None,
                         "contradiction": row ["contradiction"] if row else None,
                         "grounded_all": row ["grounded_all"] if row else None, "grounded_any": row ["grounded_any"] if row else None})
        print ("  %2d %-6s %-19s rel=%6s | %s" % (case ["id"], level, verdict, results [-1] ["relevance"], case ["claim"] [:60]), flush = True)

    levels = Counter (item ["level"] for item in results)
    by_section = defaultdict (Counter)
    for item in results:
        by_section [item ["section"]] [item ["level"]] += 1
    fails = [item for item in results if item ["level"] == "FAIL"]
    traps = [item for item in results if item ["expect"] in ("NEI", "REFUTED_OK")]
    controls = [item for item in results if item ["expect"] in ("SUPPORTED", "REFUTED") and item ["level"] == "PASS"]

    # what a cutoff would do: a trap that failed is removed when its relevance is below the cutoff; a control that passed is lost
    # when its relevance is below the cutoff
    table = []
    for value in (-8, -6, -4, -2, 0, 2, 4):
        removed = sum (1 for item in fails if item ["relevance"] is not None and item ["relevance"] < value)
        lost = sum (1 for item in controls if item ["relevance"] is not None and item ["relevance"] < value)
        table.append ((value, removed, len (fails), lost, len (controls)))

    lines = ["# Given-evidence results", "", "Run: " + time.strftime ("%Y-%m-%d %H:%M") + " | relevance cutoff: " + cutoff, "",
             "PASS = expected verdict. ACCEPT = Not Enough Evidence where Refuted was also fine. FAIL = a subject-only sentence decided the "
             "verdict (or Supported where the sentence contradicts). MISS = a control sentence was not recognised.", "",
             "| Section | PASS | ACCEPT | FAIL | MISS |", "|---|---|---|---|---|"]
    for section, counter in sorted (by_section.items ()):
        lines.append ("| %s | %d | %d | %d | %d |" % (section, counter ["PASS"], counter ["ACCEPT"], counter ["FAIL"], counter ["MISS"]))
    lines += ["| **total** | **%d** | **%d** | **%d** | **%d** |" % (levels ["PASS"], levels ["ACCEPT"], levels ["FAIL"], levels ["MISS"]), "",
              "## Cutoff table (from this run)", "", "| cutoff | false alarms removed | controls lost |", "|---|---|---|"]
    for value, removed, total_fails, lost, total_controls in table:
        lines.append ("| %s | %d of %d | %d of %d |" % (value, removed, total_fails, lost, total_controls))
    lines += ["", "## FAIL cases", ""]
    for item in fails:
        lines.append ("- #%d **%s** -> %s (%s)\n  - sentence: %s\n  - relevance %s, entailment %s, contradiction %s" % (
            item ["id"], item ["claim"], item ["verdict"], item ["meaning"], item ["sentence"], item ["relevance"], item ["entailment"], item ["contradiction"]))
    if not fails:
        lines.append ("none")
    lines += ["", "## All cases", "", "| # | Section | Claim | Expected | Verdict | Level | Relevance | Entail | Contra |", "|---|---|---|---|---|---|---|---|---|"]
    for item in results:
        lines.append ("| %d | %s | %s | %s | %s | %s | %s | %s | %s |" % (item ["id"], item ["section"], item ["claim"], item ["expect"], item ["verdict"],
                      item ["level"], item ["relevance"], item ["entailment"], item ["contradiction"]))
    with open (os.path.join (HERE, "given_evidence_results.md"), "w", encoding = "utf-8") as file:
        file.write ("\n".join (lines) + "\n")
    with open (os.path.join (HERE, "given_evidence_results.json"), "w", encoding = "utf-8") as file:
        json.dump (results, file, ensure_ascii = False, indent = 1)

    print ("\nPASS %d | ACCEPT %d | FAIL %d | MISS %d" % (levels ["PASS"], levels ["ACCEPT"], levels ["FAIL"], levels ["MISS"]))
    for section, counter in sorted (by_section.items ()):
        print ("  %-24s PASS %d ACCEPT %d FAIL %d MISS %d" % (section, counter ["PASS"], counter ["ACCEPT"], counter ["FAIL"], counter ["MISS"]))
    print ("\ncutoff | false alarms removed | controls lost")
    for value, removed, total_fails, lost, total_controls in table:
        print ("  %5s | %2d of %2d | %2d of %2d" % (value, removed, total_fails, lost, total_controls))
    print ("report: " + os.path.join (HERE, "given_evidence_results.md"))

if __name__ == "__main__":
    main ()

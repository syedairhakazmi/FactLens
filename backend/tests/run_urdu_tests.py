"""
FactLens Urdu test battery runner.

Sends every case in urdu_test_battery.CASES through the real API (/api/analyze), grades each one against its
truth label with the same rules as the English battery, checks that paraphrases agree, and prints a per-category
scorecard. Every miss is printed with the intended English meaning next to the system's own translation, so you
can tell a translation problem from a retrieval/verification problem.

Usage (from backend/):
    python -m tests.run_urdu_tests
    FACTLENS_WIKI_CONTACT=you@example.com python -m tests.run_urdu_tests     (to include the Wikipedia fallback)
    URDU_RESULTS_PATH=out.json python -m tests.run_urdu_tests                (where the raw results are saved)
    URDU_RERUN_FROM=out.json python -m tests.run_urdu_tests                  (rerun only the cases that were FAIL, WARN or CRASH in out.json)
    URDU_SET=heldout python -m tests.run_urdu_tests                          (the held-out set: report scores only, never tune on it)
"""

import json
import os
import sys
import time
import traceback
from collections import defaultdict

if hasattr (sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure (encoding = "utf-8", errors = "replace")
        sys.stderr.reconfigure (encoding = "utf-8", errors = "replace")
    except Exception:
        pass

sys.path.insert (0, os.path.join (os.path.dirname (__file__), ".."))
sys.path.insert (0, os.path.dirname (__file__))

import app  # noqa: F401  (sets USE_TF=0 before transformers is imported)
from fastapi.testclient import TestClient
import app.api.main as api_main
from app.retrieval.wikipedia import is_enabled as wikipedia_enabled
from app.verification import verifier
from urdu_test_battery import CATEGORY_INFO
# URDU_SET=tuning (default) runs urdu_test_battery.py, the set the system may be tuned on;
# URDU_SET=heldout runs urdu_heldout_battery.py, which is only for reporting a score
URDU_SET = os.environ.get ("URDU_SET", "tuning")
if URDU_SET == "heldout":
    from urdu_heldout_battery import CASES
elif URDU_SET == "heldout2":
    from urdu_heldout2_battery import CASES
else:
    from urdu_test_battery import CASES

WARM_UP = ["Paris is the capital of France.", "پیرس فرانس کا دارالحکومت ہے۔", "Beethoven was a composer."]

def grade (case, result):
    # (level, reason): same rules as the English battery
    truth = case ["truth"]
    overall = result ["overall"]
    sub_verdicts = result ["sub_verdicts"]
    all_opinion = result ["all_opinion"]

    if truth == "true":
        if "Refuted" in sub_verdicts:
            return "FAIL", "True claim got Refuted"
        if overall == "Not Enough Evidence":
            return "WARN", "True claim got Not Enough Evidence (coverage gap)"
        if overall == "Not Applicable" and all_opinion:
            return "WARN", "True claim wrongly classified as opinion"
        return "PASS", ""
    if truth == "false":
        if "Supported" in sub_verdicts:
            return "FAIL", "False claim got Supported"
        if overall == "Not Enough Evidence":
            return "WARN", "False claim got Not Enough Evidence (coverage gap)"
        if overall == "Not Applicable" and all_opinion:
            return "WARN", "False claim wrongly classified as opinion"
        return "PASS", ""
    if truth == "mixed":
        if overall == "Supported":
            return "FAIL", "Mixed claim got overall Supported"
        if overall == "Refuted":
            return "WARN", "Mixed claim got overall Refuted (true part not credited)"
        if overall == "Not Enough Evidence":
            return "WARN", "Mixed claim got Not Enough Evidence"
        return "PASS", ""
    if truth in ("opinion", "unverifiable", "non_claim"):
        if overall == "Supported":
            return "FAIL", truth + " got Supported"
        if overall == "Refuted":
            return "FAIL", truth + " got Refuted"
        return "PASS", ""
    return "PASS", ""

def analyze (client, text):
    started = time.time ()
    try:
        response = client.post ("/api/analyze", json = {"text": text})
        elapsed = time.time () - started
        if response.status_code != 200:
            return {"error": "HTTP " + str (response.status_code) + ": " + response.text [:200], "elapsed": elapsed}
        data = response.json ()
        fact_check = data ["fact_check"]
        subs = fact_check ["sub_claims"]
        return {
            "overall": fact_check ["overall_verdict"],
            "all_opinion": fact_check ["all_opinion"],
            "language": data.get ("language"),
            "text_en": data.get ("original_text_en"),
            "sub_verdicts": [s.get ("verdict") or s.get ("status") for s in subs],
            "sub_claims": [{
                "text": s.get ("text"),
                "text_ur": s.get ("text_ur"),
                "status": s.get ("status"),
                "verdict": s.get ("verdict"),
                "source": s.get ("source"),
                "evidence": (s.get ("evidence") or "") [:160],
                "reason": s.get ("reason"),
                "wikipedia_checked": s.get ("wikipedia_checked"),
            } for s in subs],
            "used_wikipedia": fact_check.get ("used_wikipedia_fallback"),
            "elapsed": elapsed,
        }
    except Exception as exc:
        return {"error": type (exc).__name__ + ": " + str (exc) [:200], "traceback": traceback.format_exc () [-400:], "elapsed": time.time () - started}

def selected_cases ():
    # all cases, or only those that were not a PASS in an earlier results file (URDU_RERUN_FROM)
    previous_path = os.environ.get ("URDU_RERUN_FROM")
    if not previous_path:
        return list (CASES)
    with open (previous_path, "r", encoding = "utf-8") as file:
        previous = json.load (file)
    not_passed = {(r ["category"], r ["text"]) for r in previous if r ["level"] != "PASS"}
    return [case for case in CASES if (case ["category"], case ["text"]) in not_passed]

def main ():
    client = TestClient (api_main.app)
    cases = selected_cases ()
    print ("Urdu battery (" + URDU_SET + "): " + str (len (cases)) + " cases" + (" (rerun of earlier non-passes)" if os.environ.get ("URDU_RERUN_FROM") else ""))
    print ("Wikipedia fallback: " + ("ON" if wikipedia_enabled () else "OFF (set FACTLENS_WIKI_CONTACT to turn it on)"))
    print ("NLI model: " + verifier._NLI_MODEL_NAME)
    print ("Translator: " + os.environ.get ("FACTLENS_TRANSLATOR", "nllb (offline)"))
    for sample in WARM_UP:
        client.post ("/api/analyze", json = {"text": sample})
    print ("warmed up, running...\n")

    results = []
    by_category = defaultdict (lambda: defaultdict (int))
    started_all = time.time ()
    for number, case in enumerate (cases, 1):
        result = analyze (client, case ["text"])
        if "error" in result:
            level, reason = "CRASH", result ["error"]
        else:
            level, reason = grade (case, result)
            if result.get ("language") != "ur":
                level, reason = "FAIL", "language not detected as Urdu (" + str (result.get ("language")) + ")"
        by_category [case ["category"]] [level] += 1
        by_category [case ["category"]] ["total"] += 1
        record = dict (case)
        record.update ({"level": level, "reason": reason, "result": result})
        results.append (record)
        print ("[%3d/%d] %-5s | %-12s | %-20s | %5.1fs | %s" % (number, len (cases), level, case ["truth"], result.get ("overall", "-"), result ["elapsed"], case ["text"] [:46]), flush = True)

    # paraphrase groups must agree
    groups = defaultdict (list)
    for record in results:
        if record ["group"]:
            groups [record ["group"]].append (record)
    group_problems = []
    for name, members in groups.items ():
        verdicts = {m ["result"].get ("overall") for m in members}
        if len (verdicts) > 1:
            group_problems.append ((name, [(m ["text"], m ["result"].get ("overall")) for m in members]))

    total = defaultdict (int)
    print ("\n" + "=" * 100)
    print ("  URDU SCORECARD")
    print ("=" * 100)
    print ("  %-18s | Total |  Pass |  Warn |  Fail | Crash" % "Category")
    print ("  " + "-" * 19 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 6)
    for category in CATEGORY_INFO:
        counts = by_category [category]
        if counts ["total"] == 0:
            continue
        print ("  %-18s | %5d | %5d | %5d | %5d | %5d" % (category, counts ["total"], counts ["PASS"], counts ["WARN"], counts ["FAIL"], counts ["CRASH"]))
        for key in ("total", "PASS", "WARN", "FAIL", "CRASH"):
            total [key] += counts [key]
    print ("  " + "-" * 19 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 6)
    print ("  %-18s | %5d | %5d | %5d | %5d | %5d" % ("TOTAL", total ["total"], total ["PASS"], total ["WARN"], total ["FAIL"], total ["CRASH"]))
    elapsed_values = sorted (r ["result"] ["elapsed"] for r in results)
    print ("\n  Paraphrase groups that disagree: %d of %d" % (len (group_problems), len (groups)))
    for name, members in group_problems:
        print ("    " + name + ": " + "; ".join (text [:24] + " -> " + str (verdict) for text, verdict in members))
    print ("  Time per claim: median %.1fs, 90th percentile %.1fs, total %.0fs" % (elapsed_values [len (elapsed_values) // 2], elapsed_values [int (len (elapsed_values) * 0.9)], time.time () - started_all))

    for level_name, heading in (("FAIL", "WRONG VERDICTS (FAIL)"), ("CRASH", "CRASHES"), ("WARN", "NO VERDICT WHERE ONE WAS EXPECTED (WARN)")):
        rows = [r for r in results if r ["level"] == level_name]
        if not rows:
            continue
        print ("\n" + "-" * 100)
        print ("  %d %s" % (len (rows), heading))
        print ("-" * 100)
        for r in rows:
            result = r ["result"]
            print ("  [%s] truth=%s | %s" % (r ["category"], r ["truth"], r ["reason"]))
            print ("     urdu     : " + r ["text"])
            print ("     intended : " + r ["en"])
            if "error" in result:
                print ("     error    : " + result ["error"])
                continue
            print ("     system EN: " + str (result.get ("text_en")))
            for sub in result ["sub_claims"]:
                print ("     sub-claim: %-22s | %s | wiki_checked=%s" % (sub.get ("verdict") or sub.get ("status"), (sub.get ("source") or "")[:34], sub.get ("wikipedia_checked")))
                print ("                " + str (sub.get ("text")) [:100])
                if sub.get ("evidence"):
                    print ("       evidence : " + sub ["evidence"] [:130].replace ("\n", " "))

    output_path = os.environ.get ("URDU_RESULTS_PATH", os.path.join (os.path.dirname (__file__), "urdu_results_" + URDU_SET + ".json"))
    with open (output_path, "w", encoding = "utf-8") as file:
        json.dump (results, file, ensure_ascii = False, indent = 1)
    print ("\nraw results saved to " + output_path)

if __name__ == "__main__":
    main ()

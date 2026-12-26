"""Local read-only walkthrough of the synthetic runs, linked to their native evidence."""
from html import escape
import json


LABELS = {
    "pass": ("Correct behavior", "All four expected tests ran"),
    "leak": ("Still in the default list", "Archive contains A, but the default list still shows A"),
    "fail": ("Record lost", "The archive does not contain A"),
    "skip": ("Skipped assertion", "A prerequisite was unavailable"),
    "zero": ("Empty selection", "The process succeeded without running a test"),
    "totals": ("Contradictory report", "JUnit declares five tests but lists only four"),
}


def render(summary, output):
    rows = []
    for key, result in summary["scenarios"].items():
        title, note = LABELS[key]
        prefix = f"synthetic-project/runs/{key}"
        text = "Accepted" if result["actual_verdict"] == "verified_passed" else "Rejected"
        state = "ok" if text == "Accepted" else "stop"
        if not result["verdict_matches"]:
            note = "Unexpected outcome. Inspect the files before trusting this run."
        rows.append(f'<tr><td>{escape(title)}<small>{escape(note)}</small></td>'
                    f'<td class="number">{result["native_exit_code"]}</td>'
                    f'<td><a href="{prefix}/verification.html"><b class="{state}">{text}</b></a></td>'
                    f'<td><a href="{prefix}/trace.json">Trace</a> · <a href="{prefix}/junit.xml">XML</a>'
                    f' · <a href="{prefix}/native.log">Log</a></td></tr>')

    source = json.loads((output / "synthetic-project/handoff.json").read_text(encoding="utf-8"))
    leak = json.loads((output / summary["scenarios"]["leak"]["trace"]).read_text(encoding="utf-8"))
    sample = next(row for row in leak["cases"] if "CL-ARCHIVE" in row["claims"])
    case = next(row for row in source["cases"] if row["id"] == sample["case_id"])
    test, status = next(iter(sample["native_results"].items()))
    expected = case["steps"][-1]["expected"]
    matched = sum(row["verdict_matches"] for row in summary["scenarios"].values())
    heading = ("A zero exit code can hide a missing test." if summary["demo_verified"]
               else "An unexpected verification result needs review.")
    return """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Case to Automation · Verification report</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f5;color:#132f36;font:16px/1.47 system-ui,sans-serif}
main{width:min(1000px,94vw);margin:32px auto;overflow-wrap:anywhere}
header{border-top:5px solid #086861;padding-top:17px;display:flex;justify-content:space-between;align-items:center;gap:10px}
header span,small,footer{color:#506369}header strong{color:#095f52}
h1{font-size:clamp(27px,3.6vw,43px);line-height:1.11;letter-spacing:-.04em;margin:20px 0 9px}
p{margin:9px 0 20px}section,article{background:white;border:1px solid #d4dedc;border-radius:13px;overflow:hidden}
table{border-collapse:collapse;width:100%;text-align:left;font-size:15px}td,th{padding:11px 18px}
th{background:#173b40;font-size:14px;color:white}td{border-top:1px solid #e6eeec}td:first-child{font-weight:650}
small{display:block;font-size:13px;font-weight:400}.number{font:16px monospace;text-align:center}
.ok,.stop{border-radius:6px;padding:4px 9px;font-size:13px}.ok{background:#dff4e7;color:#0e6142}.stop{background:#ffebe3;color:#913518}
a{color:#086861;text-decoration-thickness:1px;text-underline-offset:3px}article{padding:17px 21px;margin:16px 0}
h2{margin:0 0 5px;font-size:18px}article p{margin:7px 0}code{font-size:14px;color:#085751}
footer{font-size:14px}summary{cursor:pointer;color:#075c51}
@media(max-width:720px){header{display:block}header span{display:block}thead{display:none}tr{display:grid;grid-template-columns:1fr 1fr;gap:9px;padding:15px;border-top:1px solid #d4dedc}
td{border:0;padding:0}td:first-child,td:last-child{grid-column:1/3}.number{text-align:left}.number:before{content:'Exit '}}
</style>""" + f"""<main><header><strong>Case to Automation</strong><span>Synthetic demo · {matched}/{len(rows)} expected verdicts matched</span></header>
<h1>{heading}</h1><p>Four reviewed cases, six independent runs. The last three return exit code 0.
Check the verifier’s decision against the native evidence.</p>
<section><table><thead><tr><th>Scenario</th><th>Exit</th><th>Verdict</th><th>Evidence</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></section>
<article><h2>Follow one failed assertion</h2>
<code>R3 → {escape(sample["case_id"])} → {escape(test)} → {escape(status)}</code>
<p>{escape(expected)}</p>
<details><summary>Inspect the source and review</summary>
<p><a href="synthetic-project/handoff.json">Draft with source excerpts</a> ·
<a href="synthetic-project/review.json">Reviewed mapping</a> ·
<a href="synthetic-project/run_tests.py">Native test code</a></p></details></article>
<footer>Deferred scope · {escape(", ".join(summary["deferred_ids"]))} — external synchronization is unspecified.
<a href="summary.json">Full results</a></footer></main></html>"""

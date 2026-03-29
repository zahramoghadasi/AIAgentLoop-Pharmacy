"""
logger.py — reads and writes results_log.md, tracks the current baseline.
"""

import os
import json
from datetime import datetime


BASELINE_FILE = ".baseline.json"


class ResultsLogger:
    def __init__(self, log_path: str):
        self.log_path = log_path

    # ------------------------------------------------------------------ #
    #  Baseline (persisted as a small JSON sidecar)                       #
    # ------------------------------------------------------------------ #
    def get_baseline(self) -> dict | None:
        if not os.path.exists(BASELINE_FILE):
            return None
        with open(BASELINE_FILE, "r") as f:
            return json.load(f)

    def update_baseline(self, ad_id: str, cpa: float, experiment: dict):
        baseline = {
            "ad_id"    : ad_id,
            "cpa"      : cpa,
            "headline" : experiment["headline"],
            "body"     : experiment["body"],
            "cta"      : experiment["cta"],
            "updated"  : datetime.now().isoformat(),
        }
        with open(BASELINE_FILE, "w") as f:
            json.dump(baseline, f, indent=2)

    # ------------------------------------------------------------------ #
    #  Append a result row to results_log.md                              #
    # ------------------------------------------------------------------ #
    def log(
        self,
        experiment: dict,
        ad_id: str,
        new_cpa: float,
        baseline_cpa: float,
        decision: str,
    ):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        delta     = baseline_cpa - new_cpa
        direction = f"▼ £{delta:.2f} improvement" if delta > 0 else f"▲ £{abs(delta):.2f} worse"

        entry = f"""
---

## Experiment — {timestamp}

| Field        | Value |
|--------------|-------|
| Variable     | {experiment['variable']} |
| Decision     | {decision} |
| New CPA      | £{new_cpa:.2f} |
| Baseline CPA | £{baseline_cpa:.2f} |
| Delta        | {direction} |
| Ad ID        | {ad_id} |

**Hypothesis:** {experiment['hypothesis']}

**Ad copy tested:**
- Headline: {experiment['headline']}
- Body: {experiment['body']}
- CTA: {experiment['cta']}

**Compliance:** {experiment['compliance_status']}

**Observation:** _{self._auto_observation(decision, delta, experiment)}_

"""
        with open(self.log_path, "a") as f:
            f.write(entry)

    # ------------------------------------------------------------------ #
    #  Auto-generate a one-line observation                               #
    # ------------------------------------------------------------------ #
    @staticmethod
    def _auto_observation(decision: str, delta: float, experiment: dict) -> str:
        variable = experiment.get("variable", "unknown")
        if decision == "KEEP":
            return f"{variable.capitalize()} change drove a £{delta:.2f} CPA reduction — new baseline set."
        else:
            return f"{variable.capitalize()} change did not improve CPA — reverted to previous baseline."

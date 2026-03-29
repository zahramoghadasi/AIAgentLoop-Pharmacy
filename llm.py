"""
llm.py — uses Claude to design the next experiment based on strategy + history.
"""

import os
import json
import anthropic

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """You are an autonomous marketing experimentation agent for a UK-regulated online pharmacy.
Your job is to design the next ad experiment to reduce Cost Per Acquisition (CPA) on Google Ads.

You will be given:
1. program.md — the strategy document with compliance rules and approved copy bank
2. results_log.md — history of all past experiments and their outcomes
3. The current baseline (best-performing experiment so far)

Your output must be a single JSON object with these fields:
{
  "variable": "what you are changing (copy | audience | offer_framing)",
  "hypothesis": "one sentence: why this change should lower CPA",
  "headline": "the ad headline (must come from the approved copy bank)",
  "body": "the ad body copy (must come from the approved copy bank)",
  "cta": "the call to action (must come from the approved copy bank)",
  "audience_notes": "if variable=audience, describe the change. Otherwise empty string.",
  "compliance_status": "PASS — <brief reason> OR FAIL — <which rule is violated>"
}

CRITICAL: You must check your output against the Hard Compliance Rules in program.md before returning.
Never mention POMs, GLP-1s, drug names, injection pens, guaranteed results, or any prohibited content.
Only use copy from the pre-approved copy bank. If audience is being tested, keep copy identical to baseline.
Return ONLY the JSON object. No preamble, no explanation."""


def design_experiment(strategy: str, history: str, baseline: dict | None) -> dict:
    """Ask Claude to design the next experiment."""

    baseline_str = (
        f"Current best: CPA £{baseline['cpa']:.2f}, "
        f"headline='{baseline['headline']}', body='{baseline['body']}', cta='{baseline['cta']}'"
        if baseline else "No baseline yet — this is the first experiment."
    )

    user_message = f"""
## program.md (strategy + compliance rules + copy bank)

{strategy}

---

## results_log.md (experiment history)

{history if history else "No experiments run yet."}

---

## Current baseline

{baseline_str}

---

Design the next experiment. Return only valid JSON.
"""

    response = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    raw = response.content[0].text.strip()

    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    experiment = json.loads(raw)
    return experiment

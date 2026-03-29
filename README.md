# pharmacy-ad-agent

An autonomous marketing experimentation agent for a UK-regulated online pharmacy, built on top of the agentic loop pattern described in Andrej Karpathy's [auto-research project](https://github.com/karpathy/auto-research).

The agent iterates on Google Ads experiments overnight — designing each experiment based on the result of the last one, pausing for human approval before deploying, measuring CPA after 24 hours, and keeping or discarding the result. The human's only job is to maintain `program.md`.

---

## How it works

```
program.md (strategy + compliance rules + copy bank)
      ↓
Claude designs the next experiment
      ↓
Human approves / rejects
      ↓
Deploy to Google Ads
      ↓
Wait 24 hours
      ↓
Fetch CPA → keep or discard
      ↓
Append to results_log.md → repeat
```

Each experiment changes **one variable**: ad copy, target audience cohort, or offer framing. The winning variant becomes the new baseline, and the next experiment builds on top of it.

---

## Why this exists

Most marketing teams run ~30 experiments a year, bottlenecked by human bandwidth to design, deploy, and analyse. This agent can run that many in a week. More importantly, because each experiment is designed using the result of the last one (not randomly), the improvement compounds over time.

The pharmacy context adds an important constraint: GLP-1 and weight management ads in the UK are heavily regulated by MHRA, ASA/CAP, and GPhC. The compliance rules are baked into `program.md` and checked by Claude before every deployment — no experiment that violates UK advertising law will reach the approval gate.

---

## Project structure

```
pharmacy-ad-agent/
├── agent.py              # main loop
├── llm.py                # Claude integration — designs experiments
├── google_ads_client.py  # Google Ads API — create, measure, pause ads
├── logger.py             # reads/writes results_log.md and baseline
├── program.md            # strategy doc — the only file you edit
├── results_log.md        # auto-generated experiment history
├── requirements.txt
├── .env.example
└── google-ads.yaml.example
```

---

## Setup

### 1. Clone and install

```bash
git clone https://github.com/your-username/pharmacy-ad-agent
cd pharmacy-ad-agent
pip install -r requirements.txt
```

### 2. Credentials

**Anthropic API key**
Get yours at [console.anthropic.com](https://console.anthropic.com).

**Google Ads API**
Follow the [Google Ads API quickstart](https://developers.google.com/google-ads/api/docs/first-call/overview) to get:
- A developer token
- OAuth2 client ID + secret + refresh token

Copy the examples and fill in your values:
```bash
cp .env.example .env
cp google-ads.yaml.example google-ads.yaml
```

Then edit `.env`:
```
ANTHROPIC_API_KEY=...
GOOGLE_ADS_CUSTOMER_ID=123-456-7890
GOOGLE_ADS_CAMPAIGN_ID=...
GOOGLE_ADS_CREDENTIALS_PATH=google-ads.yaml
```

### 3. Update program.md

Before running, open `program.md` and update:
- The **pre-approved copy bank** with lines that have been cleared by your compliance team
- The **final URL** in `google_ads_client.py` to point to your actual landing page

---

## Running the agent

**Single cycle** (design → approve → deploy → measure → log):
```bash
python agent.py
```

**Continuous loop** (runs indefinitely, one experiment per 24h):
```bash
python agent.py --loop
```

**Dry run** (design + compliance check only, no deploy):
```bash
python agent.py --dry-run
```

---

## Compliance

This agent is built for UK-regulated weight management advertising. The compliance rules embedded in `program.md` reflect:

- **MHRA** regulations on advertising prescription-only medicines (POMs)
- **ASA/CAP** code for non-broadcast advertising
- **GPhC** advertising standards for online pharmacies
- Industry T&Cs benchmarked across Pharmacy2U, MedExpress, QuickMeds, Chemist4U, Oxford Online Pharmacy, and others

The agent will not deploy any experiment where Claude's compliance check returns `FAIL`. If three consecutive designs fail compliance, the run stops and asks you to review `program.md`.

**The copy bank in `program.md` must be reviewed and approved by your own compliance or clinical team before use. The examples provided are illustrative only.**

---

## The pattern (for the GitHub audience)

This is an implementation of what [Craig Huitt called](https://x.com/) "the cleanest example of the agent loop that's about to eat everything":

1. Human writes a strategy doc
2. Agent executes experiments autonomously
3. Clear metric decides what stays and what gets tossed
4. Repeat

The only thing that makes this different from Karpathy's ML research version is the domain: instead of optimising `val_bpb` in a neural network training loop, we're optimising CPA in a paid advertising loop. The architecture is identical.

---

## Contributing

PRs welcome, especially for:
- Meta Ads API support (parallel to `google_ads_client.py`)
- Async measurement (webhook-based instead of sleep + poll)
- A simple web UI for the approval gate

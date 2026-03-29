"""
pharmacy-ad-agent — main loop
-------------------------------
Reads program.md + results_log.md, asks Claude to design the next experiment,
pauses for human approval, deploys to Google Ads, waits 24h, scores, logs, repeats.

Usage:
    python agent.py              # run one experiment cycle
    python agent.py --loop       # run continuously
    python agent.py --dry-run    # design + compliance check only, no deploy
"""

import os
import sys
import time
import argparse
from datetime import datetime
from dotenv import load_dotenv

from llm import design_experiment
from google_ads_client import GoogleAdsClient
from logger import ResultsLogger

load_dotenv()

PROGRAM_MD  = "program.md"
RESULTS_LOG = "results_log.md"
WAIT_HOURS  = 24


def load_file(path: str) -> str:
    if not os.path.exists(path):
        return ""
    with open(path, "r") as f:
        return f.read()


def human_approval(experiment: dict) -> bool:
    """Print the proposed experiment and ask for Y/N."""
    print("\n" + "=" * 60)
    print("  PROPOSED EXPERIMENT — awaiting your approval")
    print("=" * 60)
    print(f"\n  Variable changed : {experiment['variable']}")
    print(f"  Hypothesis       : {experiment['hypothesis']}")
    print(f"\n  Headline : {experiment['headline']}")
    print(f"  Body     : {experiment['body']}")
    print(f"  CTA      : {experiment['cta']}")
    if experiment.get("audience_notes"):
        print(f"\n  Audience : {experiment['audience_notes']}")
    print(f"\n  Compliance check : {experiment['compliance_status']}")
    print("\n" + "-" * 60)

    while True:
        choice = input("  Deploy? [y / n / edit]: ").strip().lower()
        if choice == "y":
            return True
        elif choice == "n":
            print("  Skipped. Running a new design pass...\n")
            return False
        elif choice == "edit":
            print("  Open program.md, update the copy bank or strategy, then re-run.")
            sys.exit(0)
        else:
            print("  Please enter y, n, or edit.")


def run_cycle(ads_client: GoogleAdsClient, logger: ResultsLogger, dry_run: bool):
    print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M')}] Starting experiment cycle...")

    strategy   = load_file(PROGRAM_MD)
    history    = load_file(RESULTS_LOG)
    baseline   = logger.get_baseline()

    print(f"  Current baseline CPA: £{baseline['cpa']:.2f}" if baseline else "  No baseline yet — first experiment.")

    # Ask Claude to design the next experiment (max 3 attempts to get a compliant one)
    for attempt in range(1, 4):
        print(f"\n  Designing experiment (attempt {attempt}/3)...")
        experiment = design_experiment(strategy, history, baseline)

        if experiment["compliance_status"].startswith("PASS"):
            break
        else:
            print(f"  ⚠️  Compliance check failed: {experiment['compliance_status']}")
            if attempt == 3:
                print("  Could not produce a compliant experiment. Review program.md.")
                return
            history += f"\n[SKIPPED — compliance fail]: {experiment['compliance_status']}"

    if dry_run:
        print("\n  DRY RUN — experiment designed but not deployed.")
        print(f"  Headline : {experiment['headline']}")
        print(f"  Body     : {experiment['body']}")
        print(f"  CTA      : {experiment['cta']}")
        print(f"  Variable : {experiment['variable']}")
        print(f"  Compliance: {experiment['compliance_status']}")
        return

    # Human approval gate
    approved = human_approval(experiment)
    if not approved:
        run_cycle(ads_client, logger, dry_run)  # try a new design
        return

    # Deploy
    print("\n  Deploying to Google Ads...")
    ad_id = ads_client.create_ad(experiment)
    print(f"  Deployed. Ad ID: {ad_id}")
    print(f"  Waiting {WAIT_HOURS} hours for conversion data...\n")

    time.sleep(WAIT_HOURS * 3600)

    # Score
    print("  Fetching results...")
    new_cpa = ads_client.get_cpa(ad_id)
    baseline_cpa = baseline["cpa"] if baseline else float("inf")
    improved = new_cpa < baseline_cpa
    decision = "KEEP" if improved else "DISCARD"

    print(f"  Result: CPA £{new_cpa:.2f} vs baseline £{baseline_cpa:.2f} → {decision}")

    logger.log(
        experiment=experiment,
        ad_id=ad_id,
        new_cpa=new_cpa,
        baseline_cpa=baseline_cpa,
        decision=decision,
    )

    if improved:
        logger.update_baseline(ad_id=ad_id, cpa=new_cpa, experiment=experiment)
        print(f"  ✅ New baseline: £{new_cpa:.2f}")
    else:
        ads_client.pause_ad(ad_id)
        print(f"  ❌ Discarded. Previous baseline restored.")


def main():
    parser = argparse.ArgumentParser(description="Pharmacy Ad Experimentation Agent")
    parser.add_argument("--loop",    action="store_true", help="Run continuously")
    parser.add_argument("--dry-run", action="store_true", help="Design only, no deploy")
    args = parser.parse_args()

    ads_client = GoogleAdsClient(
        customer_id=os.getenv("GOOGLE_ADS_CUSTOMER_ID"),
        campaign_id=os.getenv("GOOGLE_ADS_CAMPAIGN_ID"),
        credentials_path=os.getenv("GOOGLE_ADS_CREDENTIALS_PATH", "google-ads.yaml"),
    )
    logger = ResultsLogger(RESULTS_LOG)

    if args.loop:
        print("Running in continuous loop mode. Ctrl+C to stop.\n")
        while True:
            run_cycle(ads_client, logger, dry_run=args.dry_run)
    else:
        run_cycle(ads_client, logger, dry_run=args.dry_run)


if __name__ == "__main__":
    main()

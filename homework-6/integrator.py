"""Integrator — Orchestrator for the AI-Powered Multi-Agent Banking Pipeline.

Lifecycle:
  1. Create (or clear) shared/{input,processing,output,results}/ directories.
  2. Load sample-transactions.json and write each transaction as a message
     envelope into shared/input/.
  3. Run agents in sequence:
       transaction_validator → fraud_detector → compliance_checker
  4. Read all results from shared/results/ and write pipeline_summary.json.
  5. Print a formatted terminal summary.
"""
import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

AGENT_NAME = "integrator"
SHARED_SUBDIRS = ("input", "processing", "output", "results")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def log(msg: str) -> None:
    print(f"[{now_iso()}] [{AGENT_NAME}] {msg}")


def make_envelope(target_agent: str, data: dict) -> dict:
    return {
        "message_id": str(uuid.uuid4()),
        "timestamp": now_iso(),
        "source_agent": AGENT_NAME,
        "target_agent": target_agent,
        "message_type": "transaction",
        "data": data,
    }


# ---------------------------------------------------------------------------
# Directory management
# ---------------------------------------------------------------------------

def setup_shared_dirs(shared_dir: Path) -> None:
    """Create or clear all shared sub-directories."""
    for name in SHARED_SUBDIRS:
        d = shared_dir / name
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
    log(f"shared/ directories ready: {', '.join(SHARED_SUBDIRS)}")


# ---------------------------------------------------------------------------
# Input stage
# ---------------------------------------------------------------------------

def load_transactions(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def write_input_envelopes(transactions: list[dict], shared_dir: Path) -> None:
    """Wrap each raw transaction in a message envelope and drop into shared/input/."""
    input_dir = shared_dir / "input"
    for txn in transactions:
        txn_id = txn.get("transaction_id", "UNKNOWN")
        envelope = make_envelope("transaction_validator", txn)
        (input_dir / f"{txn_id}.json").write_text(json.dumps(envelope, indent=2))
    log(f"{len(transactions)} transaction envelopes written to shared/input/")


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

def build_pipeline_summary(results_dir: Path) -> dict:
    """Read all result files and produce a summary dict."""
    result_files = [
        f for f in sorted(results_dir.glob("*.json"))
        if f.name != "pipeline_summary.json"
    ]

    settled = 0
    manual_review = 0
    rejected = 0
    rejection_reasons: list[str] = []

    for path in result_files:
        envelope = json.loads(path.read_text())
        data = envelope.get("data", {})
        # Compliance-processed transactions carry final_status.
        # Validator-rejected transactions carry status=rejected + final_status=rejected.
        final_status = data.get("final_status") or data.get("status", "unknown")

        if final_status == "settled":
            settled += 1
        elif final_status == "manual_review":
            manual_review += 1
        elif final_status == "rejected":
            rejected += 1
            reason = data.get("rejection_reason", "unknown reason")
            rejection_reasons.append(f"{data.get('transaction_id', '?')}: {reason}")

    return {
        "generated_at": now_iso(),
        "total": len(result_files),
        "settled": settled,
        "manual_review": manual_review,
        "rejected": rejected,
        "rejection_reasons": rejection_reasons,
    }


def write_pipeline_summary(results_dir: Path) -> dict:
    summary = build_pipeline_summary(results_dir)
    out_path = results_dir / "pipeline_summary.json"
    out_path.write_text(json.dumps(summary, indent=2))
    log(f"pipeline_summary.json written to shared/results/")
    return summary


def print_terminal_summary(summary: dict, results_dir: Path) -> None:
    width = 60
    print()
    print("=" * width)
    print("  PIPELINE SUMMARY")
    print("=" * width)
    print(f"  Total processed : {summary['total']}")
    print(f"  Settled         : {summary['settled']}")
    print(f"  Manual review   : {summary['manual_review']}")
    print(f"  Rejected        : {summary['rejected']}")

    if summary["rejection_reasons"]:
        print()
        print("  Rejected transactions:")
        for r in summary["rejection_reasons"]:
            print(f"    ✗  {r}")

    print()
    print("  Results per transaction:")
    print(f"  {'TXN ID':<10}  {'FINAL STATUS':<15}  {'RISK':<8}  NOTES")
    print(f"  {'-'*10}  {'-'*15}  {'-'*8}  {'-'*25}")

    result_files = sorted(
        f for f in results_dir.glob("*.json") if f.name != "pipeline_summary.json"
    )
    for path in result_files:
        envelope = json.loads(path.read_text())
        d = envelope.get("data", {})
        txn_id = d.get("transaction_id", "?")
        final_status = d.get("final_status") or d.get("status", "?")
        risk_level = d.get("risk_level", "—")
        notes_list: list[str] = []
        if d.get("aml_review"):
            notes_list.append("AML")
        if d.get("rejection_reason"):
            notes_list.append(d["rejection_reason"])
        notes = ", ".join(notes_list) or "—"
        print(f"  {txn_id:<10}  {final_status:<15}  {risk_level:<8}  {notes}")

    print("=" * width)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    base = Path(__file__).parent
    shared_dir = base / "shared"
    transactions_path = base / "sample-transactions.json"

    log("Pipeline starting")

    setup_shared_dirs(shared_dir)

    transactions = load_transactions(transactions_path)
    log(f"Loaded {len(transactions)} transactions from {transactions_path.name}")

    write_input_envelopes(transactions, shared_dir)

    # Agent 1: validate
    from agents.transaction_validator import process_all as validate_all
    log("Running transaction_validator …")
    validate_all(shared_dir, dry_run=False)

    # Agent 2: fraud scoring
    from agents.fraud_detector import process_all as detect_all
    log("Running fraud_detector …")
    detect_all(shared_dir)

    # Agent 3: compliance
    from agents.compliance_checker import process_all as comply_all
    log("Running compliance_checker …")
    comply_all(shared_dir)

    summary = write_pipeline_summary(shared_dir / "results")
    print_terminal_summary(summary, shared_dir / "results")
    log("Pipeline complete — results in shared/results/")


if __name__ == "__main__":
    main()

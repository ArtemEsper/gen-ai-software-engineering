"""Pipeline Status MCP Server.

Exposes the banking pipeline's shared/results/ directory as queryable
MCP tools and a resource, so Claude Code can inspect pipeline state
without reading files manually.

Tools:
  get_transaction_status(transaction_id)  — look up one transaction
  list_pipeline_results()                 — summarise all results

Resource:
  pipeline://summary                      — human-readable run summary
"""
import json
from pathlib import Path
from typing import Any

from fastmcp import FastMCP

mcp = FastMCP("pipeline-status")

# Path resolution: mcp/server.py lives one level below the project root.
_RESULTS_DIR = Path(__file__).resolve().parent.parent / "shared" / "results"


# ── Helpers ───────────────────────────────────────────────────────────────────

def _load_result(txn_id: str) -> dict | None:
    """Return the data dict for txn_id, or None if not found."""
    path = _RESULTS_DIR / f"{txn_id}.json"
    if not path.exists():
        return None
    envelope = json.loads(path.read_text())
    return envelope.get("data", {})


def _all_result_data() -> list[dict]:
    """Return data dicts for every transaction result (excludes summary file)."""
    if not _RESULTS_DIR.exists():
        return []
    results = []
    for f in sorted(_RESULTS_DIR.glob("*.json")):
        if f.name == "pipeline_summary.json":
            continue
        envelope = json.loads(f.read_text())
        results.append(envelope.get("data", {}))
    return results


# ── Tools ─────────────────────────────────────────────────────────────────────

@mcp.tool()
def get_transaction_status(transaction_id: str) -> dict[str, Any]:
    """Return the current pipeline status for a single transaction.

    Args:
        transaction_id: The transaction ID to look up, e.g. "TXN001".

    Returns:
        A dict with transaction details and pipeline outcome, or a
        not-found response if the pipeline has not processed that ID.
    """
    data = _load_result(transaction_id)

    if data is None:
        pipeline_ran = _RESULTS_DIR.exists() and any(_RESULTS_DIR.glob("*.json"))
        return {
            "found": False,
            "transaction_id": transaction_id,
            "message": (
                f"Transaction '{transaction_id}' not found in shared/results/. "
                + ("Run python integrator.py to process transactions."
                   if not pipeline_ran else
                   "Check the transaction ID — pipeline has run but this ID was not found.")
            ),
        }

    final_status = data.get("final_status") or data.get("status", "unknown")

    result: dict[str, Any] = {
        "found": True,
        "transaction_id": data.get("transaction_id", transaction_id),
        "final_status": final_status,
        "amount": data.get("amount"),
        "currency": data.get("currency"),
        "transaction_type": data.get("transaction_type"),
        "timestamp": data.get("timestamp"),
    }

    # Fraud fields (only on processed transactions)
    if "risk_score" in data:
        result["risk_score"] = data["risk_score"]
        result["risk_level"] = data["risk_level"]
        result["fraud_review_required"] = data["fraud_review_required"]

    # Compliance fields
    if "aml_review" in data:
        result["aml_review"] = data["aml_review"]
        result["compliance_notes"] = data.get("compliance_notes", [])

    # Rejection details
    if final_status == "rejected":
        result["rejection_reason"] = data.get("rejection_reason", "unknown")

    return result


@mcp.tool()
def list_pipeline_results() -> dict[str, Any]:
    """Return a summary of all processed transactions.

    Returns:
        A dict with aggregate counts (total, settled, manual_review, rejected,
        high_risk, medium_risk, low_risk) and a compact per-transaction list.
    """
    all_data = _all_result_data()

    if not all_data:
        return {
            "pipeline_run": False,
            "message": (
                "No results found in shared/results/. "
                "Run python integrator.py to process transactions."
            ),
        }

    settled = 0
    manual_review = 0
    rejected = 0
    high_risk = 0
    medium_risk = 0
    low_risk = 0
    transactions: list[dict] = []

    for d in all_data:
        final_status = d.get("final_status") or d.get("status", "unknown")
        risk_level = d.get("risk_level")

        if final_status == "settled":
            settled += 1
        elif final_status == "manual_review":
            manual_review += 1
        elif final_status == "rejected":
            rejected += 1

        if risk_level == "high":
            high_risk += 1
        elif risk_level == "medium":
            medium_risk += 1
        elif risk_level == "low":
            low_risk += 1

        row: dict[str, Any] = {
            "transaction_id": d.get("transaction_id", "?"),
            "final_status": final_status,
            "amount": d.get("amount"),
            "currency": d.get("currency"),
        }
        if risk_level:
            row["risk_level"] = risk_level
            row["risk_score"] = d.get("risk_score")
        if final_status == "rejected":
            row["rejection_reason"] = d.get("rejection_reason")
        if d.get("aml_review"):
            row["aml_review"] = True
        transactions.append(row)

    return {
        "pipeline_run": True,
        "total": len(all_data),
        "settled": settled,
        "manual_review": manual_review,
        "rejected": rejected,
        "high_risk": high_risk,
        "medium_risk": medium_risk,
        "low_risk": low_risk,
        "transactions": transactions,
    }


# ── Resource ──────────────────────────────────────────────────────────────────

@mcp.resource("pipeline://summary")
def pipeline_summary() -> str:
    """Return the latest pipeline run summary as human-readable text.

    Reads shared/results/pipeline_summary.json. If no pipeline has been run,
    returns instructions for running one.
    """
    summary_path = _RESULTS_DIR / "pipeline_summary.json"

    if not summary_path.exists():
        return (
            "No pipeline summary found.\n\n"
            "To run the pipeline:\n"
            "  python integrator.py\n\n"
            "This processes all transactions in sample-transactions.json and\n"
            "writes results to shared/results/pipeline_summary.json."
        )

    s = json.loads(summary_path.read_text())

    lines = [
        "AI-Powered Multi-Agent Banking Pipeline — Run Summary",
        "=" * 54,
        f"Generated : {s.get('generated_at', 'unknown')}",
        "",
        f"Total processed : {s.get('total', 0)}",
        f"  Settled        : {s.get('settled', 0)}",
        f"  Manual review  : {s.get('manual_review', 0)}",
        f"  Rejected       : {s.get('rejected', 0)}",
    ]

    reasons = s.get("rejection_reasons", [])
    if reasons:
        lines.append("")
        lines.append("Rejection reasons:")
        for r in reasons:
            lines.append(f"  • {r}")

    return "\n".join(lines)


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    mcp.run()

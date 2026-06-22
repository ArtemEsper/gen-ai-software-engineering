"""Compliance Checker — Stage 3 (final) of the banking pipeline.

Reads scored envelopes from shared/processing/, applies regulatory rules:
  - AML flag for wire_transfer amounts > $10,000
  - Compliance notes for cross-border transactions (country != "US")

Sets final_status:
  manual_review  — risk_level medium/high OR AML flag
  settled        — risk_level low AND no AML flag

Writes one result envelope per transaction to shared/results/.
"""
import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

AGENT_NAME = "compliance_checker"

_AML_THRESHOLD = Decimal("10000")
_AML_TYPE = "wire_transfer"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def make_envelope(target_agent: str, data: dict) -> dict:
    return {
        "message_id": str(uuid.uuid4()),
        "timestamp": now_iso(),
        "source_agent": AGENT_NAME,
        "target_agent": target_agent,
        "message_type": "transaction",
        "data": data,
    }


def check_compliance(data: dict) -> dict:
    """Apply compliance rules and return final transaction dict.

    Accepts a fraud-scored transaction dict; returns a new dict with
    aml_review, compliance_notes, and final_status added.
    Never mutates the input.
    """
    amount = Decimal(str(data["amount"]))
    txn_type = data.get("transaction_type", "")
    metadata = data.get("metadata", {})
    country = metadata.get("country", "US")
    risk_level = data.get("risk_level", "low")

    aml_review = (txn_type == _AML_TYPE) and (amount > _AML_THRESHOLD)
    cross_border = country != "US"

    compliance_notes: list[str] = []
    if aml_review:
        compliance_notes.append(
            f"AML review required: {txn_type} of {amount} exceeds threshold {_AML_THRESHOLD}"
        )
    if cross_border:
        compliance_notes.append(f"cross-border transaction: origin country={country}")

    if aml_review or risk_level in ("medium", "high"):
        final_status = "manual_review"
    else:
        final_status = "settled"

    return {
        **data,
        "aml_review": aml_review,
        "compliance_notes": compliance_notes,
        "final_status": final_status,
    }


def process_all(shared_dir: Path) -> list[dict]:
    """Apply compliance checks to every scored envelope in shared/processing/.

    Returns the list of compliance-checked result dicts.
    """
    input_dir = shared_dir / "processing"
    results_dir = shared_dir / "results"

    results: list[dict] = []

    for msg_file in sorted(input_dir.glob("*.json")):
        envelope = json.loads(msg_file.read_text())
        data = envelope["data"]
        txn_id = data.get("transaction_id", "UNKNOWN")

        complied = check_compliance(data)
        results.append(complied)

        final_status = complied["final_status"]
        log_parts = [f"{txn_id} → {final_status}"]
        if complied["aml_review"]:
            log_parts.append(f"AML {data.get('transaction_type')} >{_AML_THRESHOLD}")
        if complied["compliance_notes"] and not complied["aml_review"]:
            log_parts.append(complied["compliance_notes"][0])

        print(f"[{now_iso()}] [{AGENT_NAME}] {' | '.join(log_parts)}")

        out = make_envelope("results", complied)
        (results_dir / msg_file.name).write_text(json.dumps(out, indent=2))

    return results


if __name__ == "__main__":
    import sys
    shared_dir = (
        Path(sys.argv[1]) if len(sys.argv) > 1
        else Path(__file__).parent.parent / "shared"
    )
    process_all(shared_dir)

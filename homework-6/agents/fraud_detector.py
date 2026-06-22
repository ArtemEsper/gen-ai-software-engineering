"""Fraud Detector — Stage 2 of the banking pipeline.

Reads validated envelopes from shared/output/, computes a deterministic risk
score from four signals, attaches risk_level and fraud_review_required, and
writes scored envelopes to shared/processing/ for the compliance checker.

Risk scoring (additive, 0–100):
  +40  amount > 10,000                (high value)
  +30  9,000 <= amount <= 10,000      (structuring signal)
  +20  transaction hour UTC in 0–5    (off-hours)
  +10  metadata.country != "US"       (cross-border)

Risk levels:
  high   >= 50
  medium >= 20
  low    <  20
"""
import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

AGENT_NAME = "fraud_detector"

_HIGH_VALUE = Decimal("10000")
_STRUCT_LOW = Decimal("9000")
_STRUCT_HIGH = Decimal("10000")
_OFF_HOURS_START = 0   # inclusive
_OFF_HOURS_END = 6     # exclusive  →  hours 0,1,2,3,4,5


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


def score_transaction(data: dict) -> dict:
    """Compute risk_score, risk_level, and fraud_review_required.

    Accepts a validated transaction dict; returns a new dict with the three
    fraud fields added. Never mutates the input.
    """
    amount = Decimal(str(data["amount"]))
    metadata = data.get("metadata", {})
    country = metadata.get("country", "US")

    dt = datetime.fromisoformat(str(data["timestamp"]).replace("Z", "+00:00"))
    hour_utc = dt.hour

    risk_score = 0

    # Signal 1: high value
    if amount > _HIGH_VALUE:
        risk_score += 40
    # Signal 2: structuring (mutually exclusive with high value)
    elif _STRUCT_LOW <= amount <= _STRUCT_HIGH:
        risk_score += 30

    # Signal 3: off-hours (00:00–05:59 UTC)
    if _OFF_HOURS_START <= hour_utc < _OFF_HOURS_END:
        risk_score += 20

    # Signal 4: cross-border
    if country != "US":
        risk_score += 10

    if risk_score >= 50:
        risk_level = "high"
    elif risk_score >= 20:
        risk_level = "medium"
    else:
        risk_level = "low"

    return {
        **data,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "fraud_review_required": risk_level in ("medium", "high"),
    }


def process_all(shared_dir: Path) -> list[dict]:
    """Score every validated envelope in shared/output/.

    Returns the list of scored result dicts.
    """
    input_dir = shared_dir / "output"
    output_dir = shared_dir / "processing"

    results: list[dict] = []

    for msg_file in sorted(input_dir.glob("*.json")):
        envelope = json.loads(msg_file.read_text())
        data = envelope["data"]
        txn_id = data.get("transaction_id", "UNKNOWN")

        # Defensive: skip anything that slipped through as rejected
        if data.get("status") == "rejected":
            continue

        scored = score_transaction(data)
        results.append(scored)

        print(
            f"[{now_iso()}] [{AGENT_NAME}] {txn_id} scored: "
            f"risk_score={scored['risk_score']} risk_level={scored['risk_level']}"
        )

        out = make_envelope("compliance_checker", scored)
        (output_dir / msg_file.name).write_text(json.dumps(out, indent=2))

    return results


if __name__ == "__main__":
    import sys
    shared_dir = (
        Path(sys.argv[1]) if len(sys.argv) > 1
        else Path(__file__).parent.parent / "shared"
    )
    process_all(shared_dir)

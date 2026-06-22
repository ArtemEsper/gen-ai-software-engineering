"""Transaction Validator — Stage 1 of the banking pipeline.

Reads envelopes from shared/input/, validates each transaction, and writes:
  - shared/output/      for valid transactions (forwarded to fraud_detector)
  - shared/results/     for rejected transactions (terminal outcome)

Supports --dry-run: validates without writing any files.
"""
import argparse
import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

AGENT_NAME = "transaction_validator"

ISO_4217_CODES: frozenset[str] = frozenset({
    "USD", "EUR", "GBP", "JPY", "CAD", "AUD", "CHF", "CNY", "SEK", "NOK",
    "DKK", "NZD", "MXN", "SGD", "HKD", "INR", "BRL", "ZAR", "KRW", "TRY",
    "RUB", "PLN", "CZK", "HUF", "THB", "PHP", "IDR", "MYR", "AED", "SAR",
})

REQUIRED_FIELDS: tuple[str, ...] = (
    "transaction_id",
    "timestamp",
    "source_account",
    "destination_account",
    "amount",
    "currency",
    "transaction_type",
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def mask_account(account: str) -> str:
    """Mask PII: 'ACC-1001' -> 'ACC-****'."""
    if "-" in account:
        prefix = account.split("-")[0]
        return f"{prefix}-****"
    return "****"


def make_envelope(target_agent: str, data: dict) -> dict:
    return {
        "message_id": str(uuid.uuid4()),
        "timestamp": now_iso(),
        "source_agent": AGENT_NAME,
        "target_agent": target_agent,
        "message_type": "transaction",
        "data": data,
    }


def validate_transaction(data: dict) -> dict:
    """Validate a raw transaction dict.

    Returns a copy of data with 'status' set to 'validated' or 'rejected'.
    Rejected results also carry 'rejection_reason' and 'final_status'.
    Never mutates the input dict.
    """
    def reject(reason: str) -> dict:
        return {
            **data,
            "status": "rejected",
            "final_status": "rejected",
            "rejection_reason": reason,
        }

    # Required fields
    for field in REQUIRED_FIELDS:
        if field not in data or data[field] is None or str(data[field]).strip() == "":
            return reject(f"missing required field: {field}")

    # Amount: parse as Decimal (never float) and must be > 0.
    # The comparison also raises InvalidOperation for special values like NaN.
    try:
        amount = Decimal(str(data["amount"]))
        if amount <= Decimal("0"):
            return reject("amount must be positive")
    except InvalidOperation:
        return reject("invalid amount format")

    # Currency: ISO 4217 whitelist
    currency = data["currency"]
    if currency not in ISO_4217_CODES:
        return reject(f"invalid ISO 4217 currency: {currency}")

    # Timestamp: must be ISO 8601 parseable
    try:
        datetime.fromisoformat(str(data["timestamp"]).replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return reject("invalid timestamp format")

    return {
        **data,
        "amount": str(amount),   # normalised Decimal string
        "status": "validated",
    }


def process_all(shared_dir: Path, dry_run: bool = False) -> list[dict]:
    """Process every envelope in shared/input/.

    Returns the list of validated/rejected result dicts.
    When dry_run=True no files are written.
    """
    input_dir = shared_dir / "input"
    output_dir = shared_dir / "output"
    results_dir = shared_dir / "results"

    results: list[dict] = []

    for msg_file in sorted(input_dir.glob("*.json")):
        envelope = json.loads(msg_file.read_text())
        raw = envelope["data"]
        txn_id = raw.get("transaction_id", "UNKNOWN")

        result = validate_transaction(raw)
        results.append(result)

        if result["status"] == "rejected":
            reason = result.get("rejection_reason", "unknown")
            masked_src = mask_account(result.get("source_account", ""))
            print(f"[{now_iso()}] [{AGENT_NAME}] {txn_id} rejected: {reason} (src={masked_src})")
            if not dry_run:
                out = make_envelope("results", result)
                (results_dir / msg_file.name).write_text(json.dumps(out, indent=2))
        else:
            currency = result.get("currency", "")
            amount = result.get("amount", "")
            print(f"[{now_iso()}] [{AGENT_NAME}] {txn_id} validated ({currency} {amount})")
            if not dry_run:
                out = make_envelope("fraud_detector", result)
                (output_dir / msg_file.name).write_text(json.dumps(out, indent=2))

    return results


def _print_dry_run_report(results: list[dict]) -> None:
    total = len(results)
    valid_count = sum(1 for r in results if r["status"] == "validated")
    invalid = [r for r in results if r["status"] == "rejected"]

    width = 62
    print()
    print("=" * width)
    print("  DRY-RUN VALIDATION REPORT")
    print("=" * width)
    print(f"  Total   : {total}")
    print(f"  Valid   : {valid_count}")
    print(f"  Invalid : {len(invalid)}")
    print("=" * width)
    print(f"  {'TXN ID':<10}  {'STATUS':<12}  REASON")
    print(f"  {'-'*10}  {'-'*12}  {'-'*32}")
    for r in results:
        txn_id = r.get("transaction_id", "?")
        status = r.get("status", "?")
        reason = r.get("rejection_reason", "") if status == "rejected" else "—"
        print(f"  {txn_id:<10}  {status:<12}  {reason}")
    print("=" * width)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Transaction Validator")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate without writing any files",
    )
    parser.add_argument(
        "--shared-dir",
        type=Path,
        default=Path(__file__).parent.parent / "shared",
        help="Path to shared/ directory (default: ../shared)",
    )
    args = parser.parse_args()

    results = process_all(args.shared_dir, dry_run=args.dry_run)
    if args.dry_run:
        _print_dry_run_report(results)

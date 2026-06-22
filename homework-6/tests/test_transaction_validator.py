"""Tests for agents/transaction_validator.py.

Covers: validate_transaction (all branches), mask_account, make_envelope,
process_all (normal / dry-run), _print_dry_run_report.
"""
import json
from decimal import Decimal
from pathlib import Path

import pytest

from agents.transaction_validator import (
    AGENT_NAME,
    ISO_4217_CODES,
    REQUIRED_FIELDS,
    _print_dry_run_report,
    make_envelope,
    mask_account,
    process_all,
    validate_transaction,
)


# ── Test-data helpers ─────────────────────────────────────────────────────────

def valid_txn(**overrides) -> dict:
    """Return a minimal transaction that passes all validation checks."""
    base = {
        "transaction_id": "TXN-TEST",
        "timestamp": "2026-03-16T09:00:00Z",
        "source_account": "ACC-1001",
        "destination_account": "ACC-2001",
        "amount": "1500.00",
        "currency": "USD",
        "transaction_type": "transfer",
        "description": "Test payment",
        "metadata": {"channel": "online", "country": "US"},
    }
    base.update(overrides)
    return base


def write_input_envelope(directory: Path, txn_id: str, txn_data: dict) -> None:
    envelope = {
        "message_id": "test-uuid",
        "timestamp": txn_data.get("timestamp", "2026-03-16T09:00:00Z"),
        "source_agent": "integrator",
        "target_agent": "transaction_validator",
        "message_type": "transaction",
        "data": txn_data,
    }
    (directory / f"{txn_id}.json").write_text(json.dumps(envelope, indent=2))


@pytest.fixture
def shared(tmp_path):
    for name in ("input", "output", "results", "processing"):
        (tmp_path / name).mkdir()
    return tmp_path


# ── mask_account ──────────────────────────────────────────────────────────────

def test_mask_account_standard_format():
    assert mask_account("ACC-1001") == "ACC-****"


def test_mask_account_no_hyphen():
    assert mask_account("NOHYPHEN") == "****"


def test_mask_account_uses_first_segment_only():
    # Only the first segment before '-' is kept
    assert mask_account("BANK-SUB-1234") == "BANK-****"


# ── validate_transaction — happy path ─────────────────────────────────────────

def test_valid_transaction_returns_validated_status():
    result = validate_transaction(valid_txn())
    assert result["status"] == "validated"
    assert "rejection_reason" not in result


def test_valid_transaction_amount_stored_as_decimal_string():
    result = validate_transaction(valid_txn(amount="1500.00"))
    assert isinstance(result["amount"], str)
    assert Decimal(result["amount"]) == Decimal("1500.00")


def test_valid_transaction_does_not_mutate_input():
    data = valid_txn()
    snapshot = dict(data)
    validate_transaction(data)
    assert data == snapshot


def test_valid_transaction_small_amount():
    result = validate_transaction(valid_txn(amount="0.01"))
    assert result["status"] == "validated"


def test_valid_transaction_integer_amount():
    result = validate_transaction(valid_txn(amount="1000"))
    assert result["status"] == "validated"
    assert Decimal(result["amount"]) == Decimal("1000")


# ── validate_transaction — required field checks ──────────────────────────────

@pytest.mark.parametrize("field", REQUIRED_FIELDS)
def test_missing_required_field_is_rejected(field):
    txn = valid_txn()
    del txn[field]
    result = validate_transaction(txn)
    assert result["status"] == "rejected"
    assert result["final_status"] == "rejected"
    assert f"missing required field: {field}" in result["rejection_reason"]


@pytest.mark.parametrize("field", REQUIRED_FIELDS)
def test_empty_string_required_field_is_rejected(field):
    result = validate_transaction(valid_txn(**{field: ""}))
    assert result["status"] == "rejected"


@pytest.mark.parametrize("field", REQUIRED_FIELDS)
def test_none_required_field_is_rejected(field):
    result = validate_transaction(valid_txn(**{field: None}))
    assert result["status"] == "rejected"


# ── validate_transaction — amount checks ─────────────────────────────────────

def test_negative_amount_rejected():
    result = validate_transaction(valid_txn(amount="-100.00"))
    assert result["status"] == "rejected"
    assert result["rejection_reason"] == "amount must be positive"


def test_zero_amount_rejected():
    result = validate_transaction(valid_txn(amount="0"))
    assert result["status"] == "rejected"
    assert result["rejection_reason"] == "amount must be positive"


def test_zero_decimal_amount_rejected():
    result = validate_transaction(valid_txn(amount="0.0"))
    assert result["status"] == "rejected"


def test_non_numeric_amount_rejected():
    result = validate_transaction(valid_txn(amount="not-a-number"))
    assert result["status"] == "rejected"
    assert "invalid amount format" in result["rejection_reason"]


def test_nan_amount_rejected():
    result = validate_transaction(valid_txn(amount="NaN"))
    assert result["status"] == "rejected"


# ── validate_transaction — currency checks ────────────────────────────────────

def test_invalid_currency_xyz_rejected():
    result = validate_transaction(valid_txn(currency="XYZ"))
    assert result["status"] == "rejected"
    assert "invalid ISO 4217 currency: XYZ" in result["rejection_reason"]


def test_lowercase_currency_rejected():
    result = validate_transaction(valid_txn(currency="usd"))
    assert result["status"] == "rejected"


@pytest.mark.parametrize("currency", ["USD", "EUR", "GBP", "JPY", "CAD", "AUD", "CHF"])
def test_valid_iso_4217_currencies_accepted(currency):
    result = validate_transaction(valid_txn(currency=currency))
    assert result["status"] == "validated"


def test_iso_4217_whitelist_has_expected_currencies():
    for code in ("USD", "EUR", "GBP", "JPY", "CAD"):
        assert code in ISO_4217_CODES


# ── validate_transaction — timestamp checks ───────────────────────────────────

def test_invalid_timestamp_rejected():
    result = validate_transaction(valid_txn(timestamp="not-a-date"))
    assert result["status"] == "rejected"
    assert "invalid timestamp format" in result["rejection_reason"]


def test_valid_zulu_timestamp_accepted():
    result = validate_transaction(valid_txn(timestamp="2026-03-16T09:00:00Z"))
    assert result["status"] == "validated"


def test_valid_offset_timestamp_accepted():
    result = validate_transaction(valid_txn(timestamp="2026-03-16T09:00:00+00:00"))
    assert result["status"] == "validated"


# ── make_envelope ─────────────────────────────────────────────────────────────

def test_make_envelope_required_keys():
    env = make_envelope("fraud_detector", {"transaction_id": "TX1"})
    assert env["source_agent"] == AGENT_NAME
    assert env["target_agent"] == "fraud_detector"
    assert env["message_type"] == "transaction"
    assert "message_id" in env
    assert "timestamp" in env
    assert env["data"] == {"transaction_id": "TX1"}


def test_make_envelope_message_id_is_unique():
    e1 = make_envelope("a", {})
    e2 = make_envelope("a", {})
    assert e1["message_id"] != e2["message_id"]


# ── process_all — normal mode ─────────────────────────────────────────────────

def test_process_all_valid_writes_to_output(shared):
    write_input_envelope(shared / "input", "TVALID", valid_txn(transaction_id="TVALID"))
    results = process_all(shared, dry_run=False)
    assert len(results) == 1
    assert results[0]["status"] == "validated"
    assert (shared / "output" / "TVALID.json").exists()
    assert not (shared / "results" / "TVALID.json").exists()


def test_process_all_invalid_writes_to_results(shared):
    write_input_envelope(shared / "input", "TBAD", valid_txn(transaction_id="TBAD", currency="XYZ"))
    results = process_all(shared, dry_run=False)
    assert results[0]["status"] == "rejected"
    assert (shared / "results" / "TBAD.json").exists()
    assert not (shared / "output" / "TBAD.json").exists()


def test_process_all_output_files_are_valid_envelopes(shared):
    write_input_envelope(shared / "input", "TENV", valid_txn(transaction_id="TENV"))
    process_all(shared, dry_run=False)
    env = json.loads((shared / "output" / "TENV.json").read_text())
    assert env["source_agent"] == AGENT_NAME
    assert env["message_type"] == "transaction"
    assert "data" in env


def test_process_all_mixed_valid_and_invalid(shared):
    write_input_envelope(shared / "input", "TGOOD", valid_txn(transaction_id="TGOOD"))
    write_input_envelope(shared / "input", "TBAD", valid_txn(transaction_id="TBAD", amount="-1"))
    results = process_all(shared, dry_run=False)
    statuses = {r["transaction_id"]: r["status"] for r in results}
    assert statuses["TGOOD"] == "validated"
    assert statuses["TBAD"] == "rejected"


# ── process_all — dry-run mode ────────────────────────────────────────────────

def test_dry_run_writes_no_files(shared):
    write_input_envelope(shared / "input", "TDRY", valid_txn(transaction_id="TDRY"))
    write_input_envelope(shared / "input", "TDRY2", valid_txn(transaction_id="TDRY2", currency="XYZ"))
    process_all(shared, dry_run=True)
    assert not any((shared / "output").glob("*.json"))
    assert not any((shared / "results").glob("*.json"))


def test_dry_run_still_returns_results(shared):
    write_input_envelope(shared / "input", "TDRY", valid_txn(transaction_id="TDRY"))
    results = process_all(shared, dry_run=True)
    assert len(results) == 1
    assert results[0]["status"] == "validated"


def test_dry_run_reports_rejection_reason(shared):
    write_input_envelope(
        shared / "input", "TDRY", valid_txn(transaction_id="TDRY", currency="XYZ")
    )
    results = process_all(shared, dry_run=True)
    assert results[0]["status"] == "rejected"
    assert "XYZ" in results[0]["rejection_reason"]


# ── _print_dry_run_report ─────────────────────────────────────────────────────

def test_print_dry_run_report_shows_totals(capsys):
    results = [
        {**valid_txn(transaction_id="T1"), "status": "validated"},
        {
            **valid_txn(transaction_id="T2", currency="XYZ"),
            "status": "rejected",
            "rejection_reason": "invalid ISO 4217 currency: XYZ",
        },
    ]
    _print_dry_run_report(results)
    out = capsys.readouterr().out
    assert "Total" in out
    assert "Valid" in out
    assert "Invalid" in out


def test_print_dry_run_report_shows_rejection_reason(capsys):
    results = [
        {
            **valid_txn(transaction_id="T1", currency="XYZ"),
            "status": "rejected",
            "rejection_reason": "invalid ISO 4217 currency: XYZ",
        }
    ]
    _print_dry_run_report(results)
    out = capsys.readouterr().out
    assert "XYZ" in out


def test_print_dry_run_report_shows_dash_for_valid(capsys):
    results = [{**valid_txn(transaction_id="T1"), "status": "validated"}]
    _print_dry_run_report(results)
    out = capsys.readouterr().out
    assert "—" in out

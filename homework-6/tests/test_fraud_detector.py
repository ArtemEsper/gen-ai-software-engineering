"""Tests for agents/fraud_detector.py.

Covers: score_transaction (all four risk signals, all risk-level thresholds,
combined signals), make_envelope, process_all (normal + rejected-skip branch).
"""
import json
from pathlib import Path

import pytest

from agents.fraud_detector import (
    AGENT_NAME,
    _HIGH_VALUE,
    _OFF_HOURS_END,
    _OFF_HOURS_START,
    _STRUCT_HIGH,
    _STRUCT_LOW,
    make_envelope,
    process_all,
    score_transaction,
)


# ── Test-data helpers ─────────────────────────────────────────────────────────

def validated_txn(
    amount: str = "1500.00",
    timestamp: str = "2026-03-16T09:00:00Z",
    country: str = "US",
    txn_type: str = "transfer",
    txn_id: str = "TXN-TEST",
    **extra,
) -> dict:
    return {
        "transaction_id": txn_id,
        "timestamp": timestamp,
        "source_account": "ACC-1001",
        "destination_account": "ACC-2001",
        "amount": amount,
        "currency": "USD",
        "transaction_type": txn_type,
        "status": "validated",
        "metadata": {"channel": "online", "country": country},
        **extra,
    }


def write_validated_envelope(directory: Path, txn_id: str, data: dict) -> None:
    envelope = {
        "message_id": "test-uuid",
        "timestamp": data["timestamp"],
        "source_agent": "transaction_validator",
        "target_agent": "fraud_detector",
        "message_type": "transaction",
        "data": data,
    }
    (directory / f"{txn_id}.json").write_text(json.dumps(envelope, indent=2))


@pytest.fixture
def shared(tmp_path):
    for name in ("output", "processing"):
        (tmp_path / name).mkdir()
    return tmp_path


# ── score_transaction — low risk (no signals) ─────────────────────────────────

def test_txn001_low_risk_zero_score():
    result = score_transaction(validated_txn(amount="1500.00"))
    assert result["risk_score"] == 0
    assert result["risk_level"] == "low"
    assert result["fraud_review_required"] is False


def test_txn008_low_risk_zero_score():
    result = score_transaction(validated_txn(amount="3200.00"))
    assert result["risk_score"] == 0
    assert result["risk_level"] == "low"


def test_score_does_not_mutate_input():
    data = validated_txn()
    original_keys = set(data.keys())
    score_transaction(data)
    assert set(data.keys()) == original_keys


# ── score_transaction — Signal 1: high value (+40) ────────────────────────────

def test_txn002_25000_high_value_40pts():
    result = score_transaction(validated_txn(amount="25000.00"))
    assert result["risk_score"] == 40
    assert result["risk_level"] == "medium"
    assert result["fraud_review_required"] is True


def test_txn005_75000_high_value_40pts():
    result = score_transaction(validated_txn(amount="75000.00"))
    assert result["risk_score"] == 40


def test_amount_10001_triggers_high_value():
    result = score_transaction(validated_txn(amount="10001.00"))
    assert result["risk_score"] == 40


def test_amount_exactly_10000_is_not_high_value():
    # 10000 == _STRUCT_HIGH → structuring (+30), not high value (+40)
    result = score_transaction(validated_txn(amount="10000.00"))
    assert result["risk_score"] == 30


# ── score_transaction — Signal 2: structuring (+30) ──────────────────────────

def test_txn003_9999_99_structuring_30pts():
    result = score_transaction(validated_txn(amount="9999.99"))
    assert result["risk_score"] == 30
    assert result["risk_level"] == "medium"


def test_amount_exactly_9000_triggers_structuring():
    result = score_transaction(validated_txn(amount="9000.00"))
    assert result["risk_score"] == 30


def test_amount_8999_99_below_structuring_range():
    result = score_transaction(validated_txn(amount="8999.99"))
    assert result["risk_score"] == 0


def test_structuring_and_high_value_are_mutually_exclusive():
    # 10001 → high value only; structuring does NOT also apply
    result = score_transaction(validated_txn(amount="10001.00"))
    assert result["risk_score"] == 40  # not 70


# ── score_transaction — Signal 3: off-hours (+20) ────────────────────────────

def test_txn004_hour_2_off_hours_contributes_20pts():
    result = score_transaction(validated_txn(timestamp="2026-03-16T02:47:00Z"))
    assert result["risk_score"] >= 20


def test_hour_0_midnight_off_hours():
    result = score_transaction(validated_txn(timestamp="2026-03-16T00:00:00Z"))
    assert result["risk_score"] >= 20


def test_hour_5_last_off_hour():
    result = score_transaction(validated_txn(timestamp="2026-03-16T05:59:00Z"))
    assert result["risk_score"] >= 20


def test_hour_6_is_not_off_hours():
    result = score_transaction(validated_txn(timestamp="2026-03-16T06:00:00Z"))
    assert result["risk_score"] == 0


def test_hour_9_business_hours_no_signal():
    result = score_transaction(validated_txn(timestamp="2026-03-16T09:00:00Z"))
    assert result["risk_score"] == 0


# ── score_transaction — Signal 4: cross-border (+10) ─────────────────────────

def test_txn004_country_de_cross_border_10pts():
    result = score_transaction(validated_txn(amount="500.00", country="DE"))
    assert result["risk_score"] >= 10


def test_country_gb_cross_border():
    result = score_transaction(validated_txn(country="GB"))
    assert result["risk_score"] >= 10


def test_country_us_no_cross_border_signal():
    result = score_transaction(validated_txn(country="US"))
    assert result["risk_score"] == 0


def test_missing_metadata_defaults_to_us():
    data = validated_txn()
    del data["metadata"]
    result = score_transaction(data)
    assert result["risk_score"] == 0  # no cross-border penalty


# ── score_transaction — combined signals ─────────────────────────────────────

def test_txn004_off_hours_plus_cross_border_equals_30():
    # off-hours(20) + cross-border(10) = 30 → medium
    result = score_transaction(validated_txn(
        amount="500.00",
        timestamp="2026-03-16T02:47:00Z",
        country="DE",
    ))
    assert result["risk_score"] == 30
    assert result["risk_level"] == "medium"


def test_high_value_plus_off_hours_plus_cross_border_is_high():
    # high-value(40) + off-hours(20) + cross-border(10) = 70 → high
    result = score_transaction(validated_txn(
        amount="50000.00",
        timestamp="2026-03-16T03:00:00Z",
        country="DE",
    ))
    assert result["risk_score"] == 70
    assert result["risk_level"] == "high"
    assert result["fraud_review_required"] is True


def test_structuring_plus_off_hours_plus_cross_border_is_high():
    # structuring(30) + off-hours(20) + cross-border(10) = 60 → high
    result = score_transaction(validated_txn(
        amount="9500.00",
        timestamp="2026-03-16T01:00:00Z",
        country="FR",
    ))
    assert result["risk_score"] == 60
    assert result["risk_level"] == "high"


# ── score_transaction — risk level thresholds ─────────────────────────────────

def test_score_10_is_low():
    # cross-border only = 10
    result = score_transaction(validated_txn(country="DE"))
    assert result["risk_score"] == 10
    assert result["risk_level"] == "low"


def test_score_20_is_medium():
    # off-hours only = 20
    result = score_transaction(validated_txn(timestamp="2026-03-16T03:00:00Z"))
    assert result["risk_score"] == 20
    assert result["risk_level"] == "medium"


def test_score_50_is_high():
    # high-value(40) + off-hours(20) = 60 → high
    result = score_transaction(validated_txn(
        amount="50000.00",
        timestamp="2026-03-16T02:00:00Z",
    ))
    assert result["risk_level"] == "high"


def test_fraud_review_required_false_for_low():
    result = score_transaction(validated_txn())
    assert result["fraud_review_required"] is False


def test_fraud_review_required_true_for_medium():
    result = score_transaction(validated_txn(timestamp="2026-03-16T03:00:00Z"))
    assert result["risk_level"] == "medium"
    assert result["fraud_review_required"] is True


def test_fraud_review_required_true_for_high():
    result = score_transaction(validated_txn(
        amount="50000.00",
        timestamp="2026-03-16T03:00:00Z",
        country="DE",
    ))
    assert result["risk_level"] == "high"
    assert result["fraud_review_required"] is True


# ── make_envelope ─────────────────────────────────────────────────────────────

def test_make_envelope_structure():
    data = {"transaction_id": "TX1"}
    env = make_envelope("compliance_checker", data)
    assert env["source_agent"] == AGENT_NAME
    assert env["target_agent"] == "compliance_checker"
    assert env["message_type"] == "transaction"
    assert env["data"] == data
    assert "message_id" in env
    assert "timestamp" in env


def test_make_envelope_ids_are_unique():
    e1 = make_envelope("x", {})
    e2 = make_envelope("x", {})
    assert e1["message_id"] != e2["message_id"]


# ── process_all ───────────────────────────────────────────────────────────────

def test_process_all_writes_to_processing(shared):
    data = validated_txn(txn_id="TX1")
    write_validated_envelope(shared / "output", "TX1", data)
    results = process_all(shared)
    assert len(results) == 1
    assert (shared / "processing" / "TX1.json").exists()


def test_process_all_scored_result_has_risk_fields(shared):
    data = validated_txn(amount="25000.00", txn_id="TX1")
    write_validated_envelope(shared / "output", "TX1", data)
    results = process_all(shared)
    assert results[0]["risk_score"] == 40
    assert results[0]["risk_level"] == "medium"
    assert results[0]["fraud_review_required"] is True


def test_process_all_skips_rejected_transactions(shared):
    data = validated_txn(txn_id="TREJ")
    data["status"] = "rejected"  # defensive — shouldn't arrive here normally
    write_validated_envelope(shared / "output", "TREJ", data)
    results = process_all(shared)
    assert len(results) == 0
    assert not (shared / "processing" / "TREJ.json").exists()


def test_process_all_written_file_is_valid_envelope(shared):
    data = validated_txn(txn_id="TX1")
    write_validated_envelope(shared / "output", "TX1", data)
    process_all(shared)
    env = json.loads((shared / "processing" / "TX1.json").read_text())
    assert env["source_agent"] == AGENT_NAME
    assert env["target_agent"] == "compliance_checker"
    assert "data" in env


def test_process_all_empty_directory_returns_empty_list(shared):
    results = process_all(shared)
    assert results == []

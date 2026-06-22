"""Tests for agents/compliance_checker.py.

Covers: check_compliance (AML flagging, cross-border notes, all final_status
branches), make_envelope, process_all (settled / manual_review / AML / notes).
"""
import json
from pathlib import Path

import pytest

from agents.compliance_checker import (
    AGENT_NAME,
    _AML_THRESHOLD,
    _AML_TYPE,
    check_compliance,
    make_envelope,
    process_all,
)


# ── Test-data helpers ─────────────────────────────────────────────────────────

def scored_txn(
    amount: str = "1500.00",
    txn_type: str = "transfer",
    country: str = "US",
    risk_level: str = "low",
    risk_score: int = 0,
    txn_id: str = "TXN-TEST",
    **extra,
) -> dict:
    return {
        "transaction_id": txn_id,
        "timestamp": "2026-03-16T09:00:00Z",
        "source_account": "ACC-1001",
        "destination_account": "ACC-2001",
        "amount": amount,
        "currency": "USD",
        "transaction_type": txn_type,
        "status": "validated",
        "metadata": {"channel": "online", "country": country},
        "risk_score": risk_score,
        "risk_level": risk_level,
        "fraud_review_required": risk_level in ("medium", "high"),
        **extra,
    }


def write_scored_envelope(directory: Path, txn_id: str, data: dict) -> None:
    envelope = {
        "message_id": "test-uuid",
        "timestamp": data["timestamp"],
        "source_agent": "fraud_detector",
        "target_agent": "compliance_checker",
        "message_type": "transaction",
        "data": data,
    }
    (directory / f"{txn_id}.json").write_text(json.dumps(envelope, indent=2))


@pytest.fixture
def shared(tmp_path):
    for name in ("processing", "results"):
        (tmp_path / name).mkdir()
    return tmp_path


# ── check_compliance — AML flagging ──────────────────────────────────────────

def test_txn002_wire_transfer_above_threshold_triggers_aml():
    result = check_compliance(scored_txn(
        amount="25000.00", txn_type="wire_transfer", risk_level="medium",
    ))
    assert result["aml_review"] is True


def test_txn005_wire_transfer_75000_triggers_aml():
    result = check_compliance(scored_txn(
        amount="75000.00", txn_type="wire_transfer", risk_level="medium",
    ))
    assert result["aml_review"] is True


def test_wire_transfer_exactly_at_threshold_no_aml():
    # > threshold, not >=
    result = check_compliance(scored_txn(amount="10000.00", txn_type="wire_transfer"))
    assert result["aml_review"] is False


def test_non_wire_transfer_above_threshold_no_aml():
    result = check_compliance(scored_txn(amount="25000.00", txn_type="transfer"))
    assert result["aml_review"] is False


def test_aml_adds_compliance_note():
    result = check_compliance(scored_txn(amount="25000.00", txn_type="wire_transfer"))
    assert any("AML" in note for note in result["compliance_notes"])


def test_aml_note_mentions_transaction_type():
    result = check_compliance(scored_txn(amount="25000.00", txn_type="wire_transfer"))
    assert any("wire_transfer" in note for note in result["compliance_notes"])


# ── check_compliance — cross-border compliance notes ─────────────────────────

def test_txn004_cross_border_de_adds_compliance_note():
    result = check_compliance(scored_txn(country="DE"))
    assert any("country=DE" in note for note in result["compliance_notes"])


def test_cross_border_gb_adds_compliance_note():
    result = check_compliance(scored_txn(country="GB"))
    assert any("cross-border" in note for note in result["compliance_notes"])


def test_domestic_us_no_cross_border_note():
    result = check_compliance(scored_txn(country="US"))
    assert not any("cross-border" in note for note in result["compliance_notes"])


def test_cross_border_no_aml_only_one_note():
    # cross-border transfer at low amount — only cross-border note, no AML
    result = check_compliance(scored_txn(
        amount="500.00", country="DE", txn_type="transfer",
    ))
    aml_notes = [n for n in result["compliance_notes"] if "AML" in n]
    cb_notes = [n for n in result["compliance_notes"] if "cross-border" in n]
    assert len(aml_notes) == 0
    assert len(cb_notes) == 1


def test_both_aml_and_cross_border_notes_present():
    result = check_compliance(scored_txn(
        amount="25000.00", txn_type="wire_transfer", country="DE",
    ))
    assert any("AML" in note for note in result["compliance_notes"])
    assert any("cross-border" in note for note in result["compliance_notes"])


# ── check_compliance — final_status ──────────────────────────────────────────

def test_txn001_low_risk_domestic_settled():
    result = check_compliance(scored_txn(risk_level="low"))
    assert result["final_status"] == "settled"


def test_txn008_low_risk_domestic_settled():
    result = check_compliance(scored_txn(risk_level="low", amount="3200.00"))
    assert result["final_status"] == "settled"


def test_txn003_medium_risk_structuring_manual_review():
    result = check_compliance(scored_txn(amount="9999.99", risk_level="medium", risk_score=30))
    assert result["final_status"] == "manual_review"


def test_txn004_medium_risk_off_hours_cross_border_manual_review():
    result = check_compliance(scored_txn(
        amount="500.00", country="DE", risk_level="medium", risk_score=30,
    ))
    assert result["final_status"] == "manual_review"


def test_medium_risk_manual_review():
    result = check_compliance(scored_txn(risk_level="medium"))
    assert result["final_status"] == "manual_review"


def test_high_risk_manual_review():
    result = check_compliance(scored_txn(risk_level="high"))
    assert result["final_status"] == "manual_review"


def test_aml_alone_triggers_manual_review_regardless_of_risk():
    # Low risk wire transfer above threshold → AML forces manual_review
    result = check_compliance(scored_txn(
        amount="50000.00", txn_type="wire_transfer", risk_level="low",
    ))
    assert result["aml_review"] is True
    assert result["final_status"] == "manual_review"


def test_output_does_not_mutate_input():
    data = scored_txn()
    original_keys = set(data.keys())
    check_compliance(data)
    assert set(data.keys()) == original_keys


def test_output_contains_all_input_fields():
    data = scored_txn(txn_id="TX1")
    result = check_compliance(data)
    assert result["transaction_id"] == "TX1"
    assert result["amount"] == data["amount"]


# ── make_envelope ─────────────────────────────────────────────────────────────

def test_make_envelope_structure():
    data = {"transaction_id": "TX1"}
    env = make_envelope("results", data)
    assert env["source_agent"] == AGENT_NAME
    assert env["target_agent"] == "results"
    assert env["message_type"] == "transaction"
    assert env["data"] == data
    assert "message_id" in env
    assert "timestamp" in env


def test_make_envelope_unique_ids():
    e1 = make_envelope("x", {})
    e2 = make_envelope("x", {})
    assert e1["message_id"] != e2["message_id"]


# ── process_all ───────────────────────────────────────────────────────────────

def test_process_all_settled_transaction_written(shared):
    data = scored_txn(txn_id="TLOW")
    write_scored_envelope(shared / "processing", "TLOW", data)
    results = process_all(shared)
    assert results[0]["final_status"] == "settled"
    assert (shared / "results" / "TLOW.json").exists()


def test_process_all_aml_transaction_manual_review(shared):
    data = scored_txn(amount="25000.00", txn_type="wire_transfer", risk_level="medium", txn_id="TAML")
    write_scored_envelope(shared / "processing", "TAML", data)
    results = process_all(shared)
    assert results[0]["aml_review"] is True
    assert results[0]["final_status"] == "manual_review"


def test_process_all_cross_border_note_in_result(shared):
    data = scored_txn(country="DE", risk_level="medium", txn_id="TCB")
    write_scored_envelope(shared / "processing", "TCB", data)
    results = process_all(shared)
    assert any("country=DE" in n for n in results[0]["compliance_notes"])


def test_process_all_result_file_is_valid_envelope(shared):
    data = scored_txn(txn_id="TENV")
    write_scored_envelope(shared / "processing", "TENV", data)
    process_all(shared)
    env = json.loads((shared / "results" / "TENV.json").read_text())
    assert env["source_agent"] == AGENT_NAME
    assert env["message_type"] == "transaction"
    assert "data" in env


def test_process_all_aml_and_cross_border_logged(shared, capsys):
    data = scored_txn(
        amount="25000.00", txn_type="wire_transfer", country="DE",
        risk_level="medium", txn_id="TBOTH",
    )
    write_scored_envelope(shared / "processing", "TBOTH", data)
    process_all(shared)
    out = capsys.readouterr().out
    assert "TBOTH" in out
    assert "manual_review" in out


def test_process_all_empty_processing_returns_empty(shared):
    results = process_all(shared)
    assert results == []

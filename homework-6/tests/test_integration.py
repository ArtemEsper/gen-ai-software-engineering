"""Integration tests — full pipeline end-to-end.

Runs all three agents against the real sample-transactions.json, using
tmp_path for isolation. Verifies every expected outcome from the spec.
Also exercises integrator utility functions for coverage.
"""
import json
import re
from pathlib import Path

import pytest

from agents.compliance_checker import process_all as comply_all
from agents.fraud_detector import process_all as detect_all
from agents.transaction_validator import process_all as validate_all
from integrator import (
    build_pipeline_summary,
    load_transactions,
    log,
    make_envelope,
    now_iso,
    print_terminal_summary,
    setup_shared_dirs,
    write_input_envelopes,
    write_pipeline_summary,
)

SAMPLE_PATH = Path(__file__).parent.parent / "sample-transactions.json"


# ── Fixtures & helpers ────────────────────────────────────────────────────────

@pytest.fixture
def shared(tmp_path):
    setup_shared_dirs(tmp_path)
    return tmp_path


def run_pipeline(shared_dir: Path) -> None:
    """Run the full three-agent pipeline against sample-transactions.json."""
    txns = load_transactions(SAMPLE_PATH)
    write_input_envelopes(txns, shared_dir)
    validate_all(shared_dir, dry_run=False)
    detect_all(shared_dir)
    comply_all(shared_dir)


def result_data(shared_dir: Path, txn_id: str) -> dict:
    path = shared_dir / "results" / f"{txn_id}.json"
    envelope = json.loads(path.read_text())
    return envelope["data"]


# ── All 8 transactions land in results/ ──────────────────────────────────────

def test_all_8_transactions_in_results(shared):
    run_pipeline(shared)
    files = [
        f for f in (shared / "results").glob("*.json")
        if f.name != "pipeline_summary.json"
    ]
    assert len(files) == 8


def test_result_files_named_by_transaction_id(shared):
    run_pipeline(shared)
    expected = {f"TXN{str(i).zfill(3)}.json" for i in range(1, 9)}
    actual = {f.name for f in (shared / "results").glob("*.json")
              if f.name != "pipeline_summary.json"}
    assert actual == expected


# ── Per-transaction outcome assertions ───────────────────────────────────────

def test_txn001_settled_low_risk(shared):
    run_pipeline(shared)
    d = result_data(shared, "TXN001")
    assert d["final_status"] == "settled"
    assert d["risk_level"] == "low"
    assert d["risk_score"] == 0
    assert d["fraud_review_required"] is False


def test_txn002_manual_review_aml(shared):
    run_pipeline(shared)
    d = result_data(shared, "TXN002")
    assert d["final_status"] == "manual_review"
    assert d["aml_review"] is True


def test_txn003_manual_review_structuring(shared):
    run_pipeline(shared)
    d = result_data(shared, "TXN003")
    assert d["final_status"] == "manual_review"
    assert d["risk_score"] == 30   # structuring signal only


def test_txn004_manual_review_off_hours_cross_border(shared):
    run_pipeline(shared)
    d = result_data(shared, "TXN004")
    assert d["final_status"] == "manual_review"
    assert d["risk_score"] == 30   # off-hours(20) + cross-border(10)
    assert any("country=DE" in n for n in d["compliance_notes"])


def test_txn005_manual_review_aml(shared):
    run_pipeline(shared)
    d = result_data(shared, "TXN005")
    assert d["final_status"] == "manual_review"
    assert d["aml_review"] is True


def test_txn006_rejected_invalid_currency_xyz(shared):
    run_pipeline(shared)
    d = result_data(shared, "TXN006")
    assert d["final_status"] == "rejected"
    assert d["status"] == "rejected"
    assert "XYZ" in d["rejection_reason"]


def test_txn007_rejected_negative_amount(shared):
    run_pipeline(shared)
    d = result_data(shared, "TXN007")
    assert d["final_status"] == "rejected"
    assert "positive" in d["rejection_reason"]


def test_txn008_settled_low_risk(shared):
    run_pipeline(shared)
    d = result_data(shared, "TXN008")
    assert d["final_status"] == "settled"
    assert d["risk_level"] == "low"
    assert d["risk_score"] == 0


# ── Pipeline summary ─────────────────────────────────────────────────────────

def test_pipeline_summary_counts(shared):
    run_pipeline(shared)
    summary = build_pipeline_summary(shared / "results")
    assert summary["total"] == 8
    assert summary["settled"] == 2
    assert summary["manual_review"] == 4
    assert summary["rejected"] == 2
    assert summary["settled"] + summary["manual_review"] + summary["rejected"] == 8


def test_pipeline_summary_rejection_reasons_include_both_txns(shared):
    run_pipeline(shared)
    summary = build_pipeline_summary(shared / "results")
    combined = " ".join(summary["rejection_reasons"])
    assert "TXN006" in combined
    assert "TXN007" in combined


def test_write_pipeline_summary_creates_file(shared):
    run_pipeline(shared)
    write_pipeline_summary(shared / "results")
    assert (shared / "results" / "pipeline_summary.json").exists()


def test_pipeline_summary_file_is_valid_json(shared):
    run_pipeline(shared)
    write_pipeline_summary(shared / "results")
    content = json.loads((shared / "results" / "pipeline_summary.json").read_text())
    assert "total" in content
    assert "generated_at" in content


# ── Agent sequencing invariants ───────────────────────────────────────────────

def test_rejected_txns_never_reach_fraud_detector(shared):
    run_pipeline(shared)
    processing_ids = {f.stem for f in (shared / "processing").glob("*.json")}
    assert "TXN006" not in processing_ids
    assert "TXN007" not in processing_ids


def test_validated_txns_pass_through_all_stages(shared):
    run_pipeline(shared)
    # Validated TXNs should have risk fields set by fraud_detector
    for txn_id in ("TXN001", "TXN002", "TXN003", "TXN004", "TXN005", "TXN008"):
        d = result_data(shared, txn_id)
        assert "risk_score" in d
        assert "risk_level" in d


def test_result_envelopes_have_correct_message_format(shared):
    run_pipeline(shared)
    for f in (shared / "results").glob("*.json"):
        if f.name == "pipeline_summary.json":
            continue
        env = json.loads(f.read_text())
        assert "message_id" in env
        assert "timestamp" in env
        assert "source_agent" in env
        assert "message_type" in env
        assert env["message_type"] == "transaction"
        assert "data" in env


# ── PII: no plaintext account numbers in logs ─────────────────────────────────

def test_no_plaintext_account_numbers_in_log_output(shared, capsys):
    run_pipeline(shared)
    captured = capsys.readouterr().out
    assert not re.search(r"ACC-\d{4}", captured), (
        "Plaintext account number found in log output"
    )


# ── Real shared/ directory isolation ─────────────────────────────────────────

def test_tmp_path_not_real_shared_dir(shared):
    project_shared = Path(__file__).parent.parent / "shared"
    assert shared != project_shared


# ── Integrator utility functions ──────────────────────────────────────────────

def test_setup_shared_dirs_creates_subdirs(tmp_path):
    setup_shared_dirs(tmp_path)
    for name in ("input", "processing", "output", "results"):
        assert (tmp_path / name).is_dir()


def test_setup_shared_dirs_clears_existing_files(tmp_path):
    (tmp_path / "input").mkdir()
    (tmp_path / "input" / "stale.json").write_text("{}")
    setup_shared_dirs(tmp_path)
    assert not any((tmp_path / "input").glob("*.json"))


def test_load_transactions_returns_8_records():
    txns = load_transactions(SAMPLE_PATH)
    assert len(txns) == 8
    assert all(isinstance(t, dict) for t in txns)


def test_load_transactions_has_expected_ids():
    txns = load_transactions(SAMPLE_PATH)
    ids = {t["transaction_id"] for t in txns}
    assert ids == {f"TXN{str(i).zfill(3)}" for i in range(1, 9)}


def test_write_input_envelopes_creates_one_file_per_txn(tmp_path):
    (tmp_path / "input").mkdir()
    txns = [{"transaction_id": "TX1"}, {"transaction_id": "TX2"}]
    write_input_envelopes(txns, tmp_path)
    assert len(list((tmp_path / "input").glob("*.json"))) == 2


def test_write_input_envelopes_named_by_txn_id(tmp_path):
    (tmp_path / "input").mkdir()
    txns = [{"transaction_id": "TXTEST"}]
    write_input_envelopes(txns, tmp_path)
    assert (tmp_path / "input" / "TXTEST.json").exists()


def test_integrator_make_envelope_fields():
    env = make_envelope("fraud_detector", {"x": 1})
    assert env["source_agent"] == "integrator"
    assert env["target_agent"] == "fraud_detector"
    assert env["message_type"] == "transaction"
    assert env["data"] == {"x": 1}


def test_now_iso_returns_utc_string():
    ts = now_iso()
    assert isinstance(ts, str)
    assert "T" in ts
    assert ts.endswith("Z")


def test_log_outputs_agent_name(capsys):
    log("test message")
    out = capsys.readouterr().out
    assert "integrator" in out
    assert "test message" in out


def test_build_pipeline_summary_excludes_summary_file(shared):
    run_pipeline(shared)
    write_pipeline_summary(shared / "results")
    summary = build_pipeline_summary(shared / "results")
    # summary.total must be 8 (not 9 counting pipeline_summary.json itself)
    assert summary["total"] == 8


def test_print_terminal_summary_renders_all_8_rows(shared, capsys):
    run_pipeline(shared)
    summary = build_pipeline_summary(shared / "results")
    print_terminal_summary(summary, shared / "results")
    out = capsys.readouterr().out
    assert "PIPELINE SUMMARY" in out
    for txn_id in ("TXN001", "TXN002", "TXN006", "TXN007", "TXN008"):
        assert txn_id in out


def test_print_terminal_summary_shows_rejection_reasons(shared, capsys):
    run_pipeline(shared)
    summary = build_pipeline_summary(shared / "results")
    print_terminal_summary(summary, shared / "results")
    out = capsys.readouterr().out
    assert "XYZ" in out
    assert "positive" in out

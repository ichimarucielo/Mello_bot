from core.quality_service import build_quality_report


def test_quality_report_uses_explicit_weighted_checks_and_excludes_unassessed():
    report = build_quality_report(
        validation_results=[{"valid": True}],
        profiles={
            "empty.csv": {
                "filename": "empty.csv",
                "profile": {
                    "rows": 0,
                    "columns": 2,
                    "null_cells": 0,
                    "null_percent": 0.0,
                    "duplicate_rows": 0,
                    "duplicate_percent": 0.0,
                    "column_profiles": [],
                },
                "error": None,
            },
            "unsupported.bin": {
                "filename": "unsupported.bin",
                "profile": None,
                "error": "Unsupported",
            },
        },
        output_result={"valid": True, "missing": []},
    )

    checks = {check["id"]: check for check in report["checks"]}
    assert checks["schema"]["status"] == "passed"
    assert checks["non_empty_inputs"]["status"] == "failed"
    assert checks["outputs"]["status"] == "passed"
    assert checks["evidence_integrity"]["status"] == "not_assessed"
    assert report["score"] == 78


def test_quality_report_does_not_penalize_nulls_or_duplicates_without_rules():
    report = build_quality_report(
        validation_results=[{"valid": True}],
        profiles={
            "input": {
                "filename": "input.csv",
                "profile": {
                    "rows": 100,
                    "columns": 2,
                    "null_cells": 4,
                    "null_percent": 2.0,
                    "duplicate_rows": 3,
                    "duplicate_percent": 3.0,
                    "column_profiles": [],
                },
                "error": None,
            }
        },
        output_result={"valid": True, "missing": []},
        evidence_integrity=True,
    )

    assert report["score"] == 100
    assert report["profiles"][0]["null_percent"] == 2.0
    assert report["profiles"][0]["duplicate_rows"] == 3

import pandas as pd

from app.summary_outputs import (
    build_analyst_summary,
    build_executive_summary,
    summarize_conflicts,
    summarize_list_counts,
    summarize_source_counts,
)


def test_summarize_list_counts_explodes_indications():
    df = pd.DataFrame(
        {
            "indications": [
                ["Oncology", "Lung Cancer"],
                ["Oncology"],
                [],
                None,
            ]
        }
    )

    result = summarize_list_counts(df, "indications", "indication")

    assert {"indication": "Oncology", "count": 2} in result
    assert {"indication": "Lung Cancer", "count": 1} in result


def test_summarize_source_counts_buckets_sources():
    df = pd.DataFrame(
        {
            "source_datasets": [
                ["Adis"],
                ["GlobalData"],
                ["Adis", "GlobalData"],
                [],
            ]
        }
    )

    result = summarize_source_counts(df)

    assert {"source": "Adis", "count": 1} in result
    assert {"source": "GlobalData", "count": 1} in result
    assert {"source": "Adis+GlobalData", "count": 1} in result
    assert {"source": "Unknown", "count": 1} in result


def test_summarize_conflicts_groups_by_field_and_type():
    conflicts = [
        {
            "merged_record_id": "c1",
            "field_name": "developer",
            "conflict_type": "value_mismatch",
            "severity": "medium",
        },
        {
            "merged_record_id": "c1",
            "field_name": "highest_phase",
            "conflict_type": "value_mismatch",
            "severity": "medium",
        },
        {
            "merged_record_id": "c2",
            "field_name": "developer",
            "conflict_type": "null_vs_populated",
            "severity": "low",
        },
    ]

    result = summarize_conflicts(conflicts)

    assert result["total_conflicts"] == 3
    assert result["records_with_conflicts"] == 2
    assert {"field_name": "developer", "count": 2} in result["by_field"]
    assert {"conflict_type": "value_mismatch", "count": 2} in result["by_type"]


def test_build_executive_summary_returns_expected_keys():
    merged_df = pd.DataFrame(
        {
            "highest_phase": ["Phase I", "Phase II", "Phase II"],
            "indications": [["Oncology"], ["Cardiology"], ["Oncology"]],
            "developer": ["A", "B", "A"],
            "source_datasets": [["Adis"], ["GlobalData"], ["Adis", "GlobalData"]],
        }
    )

    conflicts = [
        {
            "merged_record_id": "row-1",
            "field_name": "developer",
            "conflict_type": "value_mismatch",
            "severity": "medium",
        }
    ]

    result = build_executive_summary(
        merged_df=merged_df,
        conflicts=conflicts,
        import_batch_id="batch-123",
        source_record_counts={"adisinsight": 2, "globaldata": 2},
    )

    assert result["import_batch_id"] == "batch-123"
    assert result["merged_record_count"] == 3
    assert result["conflict_count"] == 1
    assert "top_stages" in result
    assert "top_indications" in result
    assert "top_companies" in result
    assert "source_mix" in result


def test_build_analyst_summary_returns_batch_summary():
    merged_df = pd.DataFrame(
        {
            "highest_phase": ["Phase I"],
            "indications": [["Oncology"]],
            "developer": ["A"],
            "source_datasets": [["Adis", "GlobalData"]],
        }
    )

    merge_report_payload = {
        "source_record_counts": {"adisinsight": 1, "globaldata": 1},
        "input_record_count": 2,
        "merged_record_count": 1,
        "records_collapsed_during_merge": 1,
    }

    result = build_analyst_summary(
        merged_df=merged_df,
        conflicts=[],
        import_batch_id="batch-123",
        merge_report_payload=merge_report_payload,
    )

    assert result["import_batch_id"] == "batch-123"
    assert result["batch_summary"]["input_record_count"] == 2
    assert result["batch_summary"]["merged_record_count"] == 1
    assert result["batch_summary"]["records_collapsed_during_merge"] == 1
    assert "by_stage" in result["counts"]
    assert "by_indication" in result["counts"]
    assert "by_company" in result["counts"]
    assert "by_source" in result["counts"]
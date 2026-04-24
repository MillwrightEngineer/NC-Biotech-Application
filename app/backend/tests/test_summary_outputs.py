import pandas as pd

from app.summary_outputs import (
    build_analyst_summary,
    build_executive_summary,
    build_visualization_summary,
    parse_list_like_value,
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


def test_parse_list_like_value_handles_stringified_lists_and_semicolons():
    assert parse_list_like_value("['Oral', 'IV']") == ["Oral", "IV"]
    assert parse_list_like_value("Oncology; Rare disease") == [
        "Oncology",
        "Rare disease",
    ]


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


def test_build_visualization_summary_returns_chart_ready_counts():
    merged_df = pd.DataFrame(
        {
            "drug_name": ["Drug A", "Drug B", "Drug A"],
            "highest_phase": ["Phase I", "Phase II", ""],
            "indication_phases": [
                "['Oncology - Phase I', 'Immunology - Phase II']",
                "Cardiology - Phase II; Rare disease - Preclinical",
                None,
            ],
            "mechanisms_of_action": [
                "['Inhibitor']",
                "Agonist; Inhibitor",
                "",
            ],
            "route_of_admin": [
                "['Oral']",
                "IV; Oral",
                None,
            ],
        }
    )

    result = build_visualization_summary(
        merged_df=merged_df,
        merged_filename="unified_dataset.csv",
    )

    assert result["metrics"]["total_merged_records"] == 3
    assert result["metrics"]["unique_drugs"] == 2
    assert result["metrics"]["unique_highest_phases"] == 2
    assert result["metrics"]["records_with_missing_key_visualization_fields"] == 1
    assert any(
        row["highest_phase"] == "Phase I" and row["count"] == 1
        for row in result["charts"]["highest_phase"]
    )
    assert any(
        row["indication_phase"] == "Oncology - Phase I" and row["count"] == 1
        for row in result["charts"]["indication_phases"]
    )
    assert any(
        row["mechanism_of_action"] == "Inhibitor" and row["count"] == 2
        for row in result["charts"]["mechanisms_of_action"]
    )
    assert any(
        row["route_of_admin"] == "Oral" and row["count"] == 2
        for row in result["charts"]["route_of_admin"]
    )

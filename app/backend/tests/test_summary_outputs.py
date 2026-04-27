import pandas as pd

from app.summary_outputs import (
    build_analyst_summary,
    build_executive_summary,
    build_visualization_summary,
    parse_list_like_value,
    summarize_conflicts,
    summarize_list_counts,
    summarize_source_counts,
    format_executive_summary_txt,
    format_analyst_summary_txt,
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
    assert result["field_stats"]["highest_phase"] == {
        "rows_present": 2,
        "rows_missing": 1,
        "value_count": 2,
    }
    assert result["field_stats"]["indication_phases"] == {
        "rows_present": 2,
        "rows_missing": 1,
        "value_count": 4,
    }
    assert any(
        row["highest_phase"] == "Phase I" and row["count"] == 1
        for row in result["charts"]["highest_phase"]
    )
    assert any(
        row["indication_phase"] == "Oncology - Phase I" and row["count"] == 1
        for row in result["charts"]["indication_phases"]
    )
    assert any(
        row["indication_phase"] == "Immunology - Phase II" and row["count"] == 1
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


def test_format_executive_summary_txt_includes_key_metrics():
    summary = {
        "generated_at": "2026-04-22T12:00:00Z",
        "import_batch_id": "batch-123",
        "merged_record_count": 10,
        "conflict_count": 2,
        "records_with_conflicts": 1,
        "source_record_counts": {"adisinsight": 5, "globaldata": 5},
        "source_mix": [{"source": "Adis+GlobalData", "count": 4}],
        "top_stages": [{"highest_phase": "Phase I", "count": 3}],
        "top_indications": [{"indication": "Oncology", "count": 6}],
        "top_companies": [{"developer": "Org Alpha", "count": 2}],
    }

    text = format_executive_summary_txt(summary)

    assert "EXECUTIVE SUMMARY" in text
    assert "Import Batch ID: batch-123" in text
    assert "Merged Record Count: 10" in text
    assert "Phase I: 3" in text
    assert "Oncology: 6" in text
    assert "Org Alpha: 2" in text


def test_format_analyst_summary_txt_includes_conflicts():
    summary = {
        "generated_at": "2026-04-22T12:00:00Z",
        "import_batch_id": "batch-123",
        "batch_summary": {
            "input_record_count": 20,
            "merged_record_count": 10,
            "records_collapsed_during_merge": 10,
            "source_record_counts": {"adisinsight": 10, "globaldata": 10},
        },
        "counts": {
            "by_stage": [{"highest_phase": "Phase II", "count": 4}],
            "by_indication": [{"indication": "Cardiology", "count": 2}],
            "by_company": [{"developer": "Org Beta", "count": 1}],
            "by_source": [{"source": "Adis", "count": 5}],
        },
        "conflicts": {
            "total_conflicts": 3,
            "records_with_conflicts": 2,
            "by_field": [{"field_name": "developer", "count": 2}],
            "by_type": [{"conflict_type": "value_mismatch", "count": 3}],
            "by_severity": [{"severity": "medium", "count": 3}],
        },
    }

    text = format_analyst_summary_txt(summary)

    assert "ANALYST SUMMARY" in text
    assert "Total Conflicts: 3" in text
    assert "developer: 2" in text
    assert "value_mismatch: 3" in text
    assert "medium: 3" in text

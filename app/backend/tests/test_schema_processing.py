import pandas as pd
import pytest

from app.schema_mapping import (
    build_standardized_dataframe,
    enforce_required_canonical_fields,
    load_schema,
    merge_standardized_dataframes,
    validate_required_canonical_fields,
    RequiredFieldValidationError,
    UnsupportedSourceError,
)


def test_adisinsight_normalization_rules():
    schema = load_schema()
    adis_df = pd.DataFrame(
        {
            "Drug ID": [" A-101 "],
            "Drug Name": ["  Test   Drug  "],
            "Highest Development Phase": [" phase ii "],
            "Indication": ["Cancer ; Solid Tumor ; cancer"],
            "Mechanism Of Action": [" Inhibitor | inhibitor "],
            "Organisation": [" Hitachi "],
            "Route Of Administration": [" Oral ; oral "],
            "Therapeutic Class (WHO)": [" Oncology "],
            "Synonyms/Brand Names": [" Sample Alias "],
            "Last Significant Update Date": ["03/14/2024"],
            "Targets": [" EGFR | VEGF "],
            "Extra Column": ["ignore me"],
        }
    )

    standardized, unmapped = build_standardized_dataframe(adis_df, "adisinsight", schema)

    assert standardized.loc[0, "adisinsight_drug_id"] == "A-101"
    assert standardized.loc[0, "drug_name"] == "Test Drug"
    assert standardized.loc[0, "common_drug_name"] == "Test Drug"
    assert standardized.loc[0, "highest_phase"] == "Phase II"
    assert standardized.loc[0, "indications"] == ["Cancer", "Solid Tumor"]
    assert standardized.loc[0, "mechanisms_of_action"] == ["Inhibitor"]
    assert standardized.loc[0, "developer"] == "Hitachi"
    assert standardized.loc[0, "route_of_admin"] == ["Oral"]
    assert standardized.loc[0, "therapeutic_activity"] == ["Oncology"]
    assert standardized.loc[0, "target_names"] == ["EGFR", "VEGF"]
    assert standardized.loc[0, "update_date"] == "2024/03/14"
    assert unmapped == ["Extra Column"]


def test_missing_value_handling_reports_empty_required_fields():
    schema = load_schema()
    adis_df = pd.DataFrame(
        {
            "Drug ID": ["A-101"],
            "Drug Name": ["   "],
            "Highest Development Phase": ["Phase II"],
        }
    )

    standardized, _ = build_standardized_dataframe(adis_df, "adisinsight", schema)

    assert validate_required_canonical_fields(standardized, schema) == ["drug_name"]

    with pytest.raises(RequiredFieldValidationError) as exc_info:
        enforce_required_canonical_fields(standardized, schema)

    assert "drug_name" in str(exc_info.value)


def test_missing_value_handling_rejects_all_empty_required_fields():
    schema = load_schema()
    empty_df = pd.DataFrame({"Unknown Col": ["x"]})

    standardized, _ = build_standardized_dataframe(empty_df, "adisinsight", schema)

    assert validate_required_canonical_fields(standardized, schema) == ["drug_name"]


def test_matching_logic_uses_normalized_drug_name():
    schema = load_schema()

    adis_df = pd.DataFrame(
        {
            "Drug ID": ["A-101"],
            "Drug Name": ["Shared Drug"],
            "Highest Development Phase": ["Phase II"],
            "Indication": ["Cancer"],
        }
    )
    globaldata_df = pd.DataFrame(
        {
            "Drug Id": ["G-500"],
            "Sub Drug Id": ["SG-1"],
            "Drug Name": ["  shared   drug  "],
            "Generic Name": ["Shared Generic"],
            "Highest Development Stage": ["Phase III"],
            "Indication": ["Cardiology"],
        }
    )

    adis_standardized, _ = build_standardized_dataframe(adis_df, "adisinsight", schema)
    global_standardized, _ = build_standardized_dataframe(globaldata_df, "globaldata", schema)

    adis_standardized["source_datasets"] = [["Adis"]]
    adis_standardized["import_batch_id"] = "batch-123"
    global_standardized["source_datasets"] = [["GlobalData"]]
    global_standardized["import_batch_id"] = "batch-123"

    merged = merge_standardized_dataframes(
        {
            "adisinsight": adis_standardized,
            "globaldata": global_standardized,
        },
        schema,
    )

    assert len(merged) == 1
    assert merged.loc[0, "drug_name"] == "Shared Drug"
    assert merged.loc[0, "globaldata_drug_id"] == "G-500"
    assert merged.loc[0, "globaldata_sub_drug_id"] == "SG-1"
    assert merged.loc[0, "source_datasets"] == ["Adis", "GlobalData"]
    assert merged.loc[0, "import_batch_id"] == "batch-123"


def test_globaldata_indication_phases_only_include_development_stage():
    schema = load_schema()
    globaldata_df = pd.DataFrame(
        {
            "Drug Id": ["G-500"],
            "Drug Name": ["Shared Drug"],
            "Indication": ["Type 2 Diabetes; Obesity"],
            "Development Stage": ["Preclinical"],
            "Highest Development Stage": ["Preclinical"],
        }
    )

    standardized, _ = build_standardized_dataframe(globaldata_df, "globaldata", schema)

    assert standardized.loc[0, "indications"] == ["Type 2 Diabetes", "Obesity"]
    assert standardized.loc[0, "indication_phases"] == ["Preclinical"]


def test_merge_process_respects_precedence_and_combines_lists():
    schema = load_schema()

    adis_df = pd.DataFrame(
        {
            "Drug ID": ["A-101"],
            "Drug Name": ["Shared Drug"],
            "Highest Development Phase": ["Phase II"],
            "Indication": ["Cancer"],
            "Organisation": ["Adis Org"],
            "Targets": ["EGFR"],
        }
    )
    globaldata_df = pd.DataFrame(
        {
            "Drug Id": ["G-500"],
            "Sub Drug Id": ["SG-1"],
            "Drug Name": ["Shared Drug"],
            "Generic Name": ["Shared Generic"],
            "Highest Development Stage": ["Phase III"],
            "Indication": ["Cancer"],
            "Target": ["VEGF"],
            "Mechanism of Action": ["Inhibitor"],
        }
    )

    adis_standardized, _ = build_standardized_dataframe(adis_df, "adisinsight", schema)
    global_standardized, _ = build_standardized_dataframe(globaldata_df, "globaldata", schema)

    adis_standardized["source_datasets"] = [["Adis"]]
    adis_standardized["import_batch_id"] = "batch-123"
    global_standardized["source_datasets"] = [["GlobalData"]]
    global_standardized["import_batch_id"] = "batch-123"

    merged = merge_standardized_dataframes(
        {
            "adisinsight": adis_standardized,
            "globaldata": global_standardized,
        },
        schema,
    )

    assert len(merged) == 1
    assert merged.loc[0, "canonical_record_id"] == "canonical-1"
    assert merged.loc[0, "drug_name"] == "Shared Drug"
    assert merged.loc[0, "highest_phase"] == "Phase II"
    assert merged.loc[0, "common_drug_name"] == "Shared Generic"
    assert merged.loc[0, "indications"] == ["Cancer"]
    assert merged.loc[0, "target_names"] == ["EGFR", "VEGF"]
    assert merged.loc[0, "mechanisms_of_action"] == ["Inhibitor"]
    assert merged.loc[0, "adisinsight_drug_id"] == "A-101"
    assert merged.loc[0, "globaldata_drug_id"] == "G-500"
    assert merged.loc[0, "globaldata_sub_drug_id"] == "SG-1"
    assert merged.loc[0, "source_datasets"] == ["Adis", "GlobalData"]
    assert merged.loc[0, "import_batch_id"] == "batch-123"


def test_merge_process_keeps_unmatched_rows_separate():
    schema = load_schema()

    adis_df = pd.DataFrame(
        {
            "Drug ID": ["A-101"],
            "Drug Name": ["Adis Only Drug"],
        }
    )
    globaldata_df = pd.DataFrame(
        {
            "Drug Id": ["G-500"],
            "Drug Name": ["Global Only Drug"],
        }
    )

    adis_standardized, _ = build_standardized_dataframe(adis_df, "adisinsight", schema)
    global_standardized, _ = build_standardized_dataframe(globaldata_df, "globaldata", schema)

    adis_standardized["source_datasets"] = [["Adis"]]
    adis_standardized["import_batch_id"] = "batch-123"
    global_standardized["source_datasets"] = [["GlobalData"]]
    global_standardized["import_batch_id"] = "batch-123"

    merged = merge_standardized_dataframes(
        {
            "adisinsight": adis_standardized,
            "globaldata": global_standardized,
        },
        schema,
    )

    assert len(merged) == 2
    assert sorted(merged["drug_name"].tolist()) == ["Adis Only Drug", "Global Only Drug"]

    adis_row = merged.loc[merged["drug_name"] == "Adis Only Drug"].iloc[0]
    global_row = merged.loc[merged["drug_name"] == "Global Only Drug"].iloc[0]

    assert adis_row["source_datasets"] == ["Adis"]
    assert global_row["source_datasets"] == ["GlobalData"]
    assert adis_row["import_batch_id"] == "batch-123"
    assert global_row["import_batch_id"] == "batch-123"


def test_merge_process_rejects_unknown_source():
    schema = load_schema()

    with pytest.raises(UnsupportedSourceError) as exc_info:
        build_standardized_dataframe(
            pd.DataFrame({"Some Column": ["value"]}),
            "not_a_real_source",
            schema,
        )

    assert "Unsupported source" in str(exc_info.value)

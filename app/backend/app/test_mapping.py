import pandas as pd
import pytest

from app.schema_mapping import (
    build_standardized_dataframe,
    enforce_required_canonical_fields,
    get_canonical_columns,
    load_schema,
    merge_standardized_dataframes,
    validate_required_canonical_fields,
    RequiredFieldValidationError,
    UnsupportedSourceError
)


def test_adisinsight_mapping():
    schema = load_schema()

    adis_df = pd.DataFrame(
        {
            "Drug ID": ["A-101"],
            "Drug Name": ["Test Drug"],
            "Highest Development Phase": ["Phase II"],
            "Indication": ["Cancer"],
            "Organisation": ["Hitachi"],
            "Extra Column": ["ignore me"],
        }
    )

    standardized, unmapped = build_standardized_dataframe(
        adis_df,
        "adisinsight",
        schema,
    )

    assert standardized.columns.tolist() == get_canonical_columns(schema)

    assert standardized.loc[0, "adisinsight_drug_id"] == "A-101"
    assert standardized.loc[0, "drug_name"] == "Test Drug"
    assert standardized.loc[0, "common_drug_name"] == "Test Drug"
    assert standardized.loc[0, "highest_phase"] == "Phase II"
    assert standardized.loc[0, "indications"] == ["Cancer"]
    assert standardized.loc[0, "developer"] == "Hitachi"

    assert unmapped == ["Extra Column"]
    assert validate_required_canonical_fields(standardized, schema) == []

    enforce_required_canonical_fields(standardized, schema)

def test_adisinsight_missing_required_drug_name_raises_error():
    schema = load_schema()

    adis_df = pd.DataFrame(
        {
            "Drug ID": ["A-101"],
            # intentionally omit "Drug Name"
            "Highest Development Phase": ["Phase II"],
            "Indication": ["Cancer"],
        }
    )

    standardized, unmapped = build_standardized_dataframe(
        adis_df,
        "adisinsight",
        schema,
    )

    assert pd.isna(standardized.loc[0, "drug_name"])

    with pytest.raises(RequiredFieldValidationError) as exc_info:
        enforce_required_canonical_fields(standardized, schema)

    assert "drug_name" in str(exc_info.value)
    
def test_unsupported_source_raises_error():
    schema = load_schema()

    df = pd.DataFrame({"Some Column": ["value"]})

    with pytest.raises(UnsupportedSourceError) as exc_info:
        build_standardized_dataframe(df, "not_a_real_source", schema)

    assert "Unsupported source" in str(exc_info.value)
    
def test_unmapped_columns_reported_and_required_validation_fails():
    schema = load_schema()

    df = pd.DataFrame(
        {
            "Unknown Col 1": ["x"],
            "Unknown Col 2": ["y"],
        }
    )

    standardized, unmapped = build_standardized_dataframe(
        df,
        "adisinsight",
        schema,
    )

    assert unmapped == ["Unknown Col 1", "Unknown Col 2"]

    with pytest.raises(RequiredFieldValidationError) as exc_info:
        enforce_required_canonical_fields(standardized, schema)

    assert "drug_name" in str(exc_info.value)


def test_merge_standardized_dataframes_respects_precedence_and_preserves_ids():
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
            "Indication": ["Cardiology"],
            "Target": ["VEGF"],
        }
    )

    adis_standardized, _ = build_standardized_dataframe(adis_df, "adisinsight", schema)
    global_standardized, _ = build_standardized_dataframe(globaldata_df, "globaldata", schema)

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
    assert merged.loc[0, "adisinsight_drug_id"] == "A-101"
    assert merged.loc[0, "globaldata_drug_id"] == "G-500"
    assert merged.loc[0, "globaldata_sub_drug_id"] == "SG-1"
    assert merged.loc[0, "indications"] == ["Cancer", "Cardiology"]
    assert merged.loc[0, "target_names"] == ["EGFR", "VEGF"]


def test_merge_standardized_dataframes_keeps_unmatched_records_separate():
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

    merged = merge_standardized_dataframes(
        {
            "adisinsight": adis_standardized,
            "globaldata": global_standardized,
        },
        schema,
    )

    assert len(merged) == 2
    assert sorted(merged["drug_name"].tolist()) == ["Adis Only Drug", "Global Only Drug"]

import pandas as pd
import pytest

from app.backend.app.schema_mapping import (
    build_standardized_dataframe,
    enforce_required_canonical_fields,
    get_canonical_columns,
    load_schema,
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
    assert standardized.loc[0, "indications"] == "Cancer"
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
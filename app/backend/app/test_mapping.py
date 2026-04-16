import pandas as pd
import pytest

from app.schema_mapping import (
    build_normalized_source_dataframe,
    enforce_required_source_fields,
    get_required_source_fields,
    load_schema,
    UnsupportedSourceError
)

def test_unsupported_source_raises_error():
    schema = load_schema()

    df = pd.DataFrame({"Some Column": ["value"]})

    with pytest.raises(UnsupportedSourceError) as exc_info:
        build_normalized_source_dataframe(df, "not_a_real_source", schema)

    assert "Unsupported source" in str(exc_info.value)


def test_adisinsight_source_normalization_keeps_source_schema_shape():
    schema = load_schema()
    adis_df = pd.DataFrame(
        {
            "Drug ID": [" A-101 "],
            "Drug Name": ["  Test   Drug "],
            "Highest Development Phase": [" phase ii "],
            "Indication": ["Cancer ; Solid Tumor ; cancer"],
            "Last Significant Update Date": ["03/14/2024"],
            "Extra Column": ["ignore me"],
        }
    )

    normalized, unmapped = build_normalized_source_dataframe(
        adis_df,
        "adisinsight",
        schema,
    )

    assert normalized.columns.tolist() == list(
        schema["sources"]["adisinsight"]["source_schema"].keys()
    )
    assert normalized.loc[0, "Drug ID"] == "A-101"
    assert normalized.loc[0, "Drug Name"] == "Test Drug"
    assert normalized.loc[0, "Highest Development Phase"] == "Phase II"
    assert normalized.loc[0, "Indication"] == ["Cancer", "Solid Tumor"]
    assert normalized.loc[0, "Last Significant Update Date"] == "2024/03/14"
    assert unmapped == ["Extra Column"]
    assert get_required_source_fields("adisinsight", schema) == ["Drug ID", "Drug Name"]
    enforce_required_source_fields(normalized, "adisinsight", schema)

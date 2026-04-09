import pandas as pd

from app.schema_mapping import (
    build_normalized_source_dataframe,
    enforce_required_source_fields,
    load_schema,
)


def test_globaldata_multirow_source_normalization_keeps_source_schema_shape():
    schema = load_schema()
    globaldata_multirow_df = pd.DataFrame(
        {
            "Drug Id": [" G-500 "],
            "Sub Drug Id": [" SG-1 "],
            "Drug Name": ["  WindMed "],
            "Indication": [" Hypertension , Cardiology "],
            "Generic Name": [" Wind Generic ; Wind Generic "],
            "Alias Name": [" Breeze Name "],
            "Route of Administration": [" Oral ; oral "],
            "Target": [" EGFR | VEGF "],
            "Mechanism of Action": [" Inhibitor | inhibitor "],
            "Highest Development Stage": [" Marketed "],
            "Drug Description": [" Sample   description "],
            "Extra Field": ["keep out"],
        }
    )

    normalized, unmapped = build_normalized_source_dataframe(
        globaldata_multirow_df,
        "globaldata_multirow",
        schema,
    )

    assert normalized.columns.tolist() == list(
        schema["sources"]["globaldata_multirow"]["source_schema"].keys()
    )
    assert normalized.loc[0, "Drug Id"] == "G-500"
    assert normalized.loc[0, "Sub Drug Id"] == "SG-1"
    assert normalized.loc[0, "Drug Name"] == "WindMed"
    assert normalized.loc[0, "Indication"] == ["Hypertension", "Cardiology"]
    assert normalized.loc[0, "Generic Name"] == ["Wind Generic"]
    assert normalized.loc[0, "Alias Name"] == ["Breeze Name"]
    assert normalized.loc[0, "Route of Administration"] == ["Oral"]
    assert normalized.loc[0, "Target"] == ["EGFR", "VEGF"]
    assert normalized.loc[0, "Mechanism of Action"] == ["Inhibitor"]
    assert normalized.loc[0, "Highest Development Stage"] == "Marketed"
    assert normalized.loc[0, "Drug Description"] == "Sample description"
    assert unmapped == ["Extra Field"]
    enforce_required_source_fields(normalized, "globaldata_multirow", schema)

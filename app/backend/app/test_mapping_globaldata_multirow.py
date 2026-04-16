import pandas as pd

from app.schema_mapping import (
    build_globaldata_multirow_dataframe,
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


def test_build_globaldata_multirow_dataframe_merges_description_and_targets():
    basic_df = pd.DataFrame(
        {
            "Drug Id": ["G-500", "G-500", "G-600"],
            "Sub Drug Id": ["SG-1", "SG-2", "SG-3"],
            "Drug Name": ["WindMed", "WindMed Variant", "RainMed"],
            "Target": ["Old Target", "Old Target", "Other Old Target"],
        }
    )

    description_df = pd.DataFrame(
        {
            "Drug Id": ["G-500", "G-500", "G-600"],
            "Drug Description": [
                "Description row 1",
                "Description row 2",
                "Description row 3",
            ],
        }
    )

    targets_df = pd.DataFrame(
        {
            "Drug Id": ["G-500", "G-500", "G-600"],
            "Official Target Name": ["EGFR", "VEGF", "PDGFR"],
        }
    )

    merged = build_globaldata_multirow_dataframe(
        basic_df,
        description_df,
        targets_df,
    )

    assert merged.loc[0, "Sub Drug Id"] == "SG-1"
    assert merged.loc[1, "Sub Drug Id"] == "SG-2"
    assert merged.loc[0, "Drug Description"] == "Description row 1"
    assert merged.loc[1, "Drug Description"] == "Description row 2"
    assert merged.loc[2, "Drug Description"] == "Description row 3"

    assert merged.loc[0, "Target"] == ["EGFR", "VEGF"]
    assert merged.loc[1, "Target"] == ["EGFR", "VEGF"]
    assert merged.loc[2, "Target"] == ["PDGFR"]

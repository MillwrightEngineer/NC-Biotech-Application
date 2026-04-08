import pandas as pd

from app.backend.app.schema_mapping import (
    build_standardized_dataframe,
    enforce_required_canonical_fields,
    get_canonical_columns,
    load_schema,
    validate_required_canonical_fields,
)


def test_globaldata_multirow_mapping():
    schema = load_schema()

    globaldata_multirow_df = pd.DataFrame(
        {
            "Drug Id": ["G-500"],
            "Sub Drug Id": ["SG-1"],
            "Drug Name": ["WindMed"],
            "Generic Name": ["Wind Generic"],
            "Highest Development Stage": ["Phase III"],
            "Indication": ["Hypertension"],
            "Mechanism of Action": ["Inhibitor"],
            "Drug Description": ["Sample description"],
            "Extra Field": ["keep out of output"],
        }
    )

    standardized, unmapped = build_standardized_dataframe(
        globaldata_multirow_df,
        "globaldata_multirow",
        schema,
    )

    assert standardized.columns.tolist() == get_canonical_columns(schema)

    assert standardized.loc[0, "globaldata_drug_id"] == "G-500"
    assert standardized.loc[0, "globaldata_sub_drug_id"] == "SG-1"
    assert standardized.loc[0, "drug_name"] == "WindMed"
    assert standardized.loc[0, "common_drug_name"] == "Wind Generic"
    assert standardized.loc[0, "highest_phase"] == "Phase III"
    assert standardized.loc[0, "indications"] == "Hypertension"
    assert standardized.loc[0, "mechanisms_of_action"] == "Inhibitor"
    assert standardized.loc[0, "product_description"] == "Sample description"

    assert unmapped == ["Extra Field"]
    assert validate_required_canonical_fields(standardized, schema) == []

    enforce_required_canonical_fields(standardized, schema)
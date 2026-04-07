import pandas as pd

from app.backend.app.schema_mapping import (
    build_standardized_dataframe,
    enforce_required_canonical_fields,
    load_schema,
    validate_required_canonical_fields,
)

schema = load_schema()

globaldata_df = pd.DataFrame(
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

standardized, unmapped = build_standardized_dataframe(globaldata_df, "globaldata", schema)

print("Canonical columns:")
print(standardized.columns.tolist())

print("\nMapped sample:")
print(
    standardized[
        [
            "globaldata_drug_id",
            "globaldata_sub_drug_id",
            "drug_name",
            "common_drug_name",
            "highest_phase",
            "indications",
            "mechanisms_of_action",
            "product_description",
        ]
    ]
)

print("\nUnmapped columns:")
print(unmapped)

print("\nMissing required fields:")
print(validate_required_canonical_fields(standardized, schema))

enforce_required_canonical_fields(standardized, schema)
print("\nRequired field validation passed.")
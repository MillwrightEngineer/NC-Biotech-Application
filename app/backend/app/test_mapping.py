import pandas as pd

from app.backend.app.schema_mapping import (
    build_standardized_dataframe,
    enforce_required_canonical_fields,
    load_schema,
    validate_required_canonical_fields,
)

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

standardized, unmapped = build_standardized_dataframe(adis_df, "adisinsight", schema)

print("Canonical columns:")
print(standardized.columns.tolist())

print("\nMapped sample:")
print(
    standardized[
        [
            "adisinsight_drug_id",
            "drug_name",
            "common_drug_name",
            "highest_phase",
            "indications",
            "developer",
        ]
    ]
)

print("\nUnmapped columns:")
print(unmapped)

print("\nMissing required fields:")
print(validate_required_canonical_fields(standardized, schema))

enforce_required_canonical_fields(standardized, schema)
print("\nRequired field validation passed.")
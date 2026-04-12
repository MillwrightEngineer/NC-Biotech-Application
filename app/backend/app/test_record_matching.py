import pandas as pd

from app.backend.app.record_matching import resolve_matches
from app.backend.app.schema_mapping import load_schema


def test_exact_drug_name_match():
    schema = load_schema()

    adis_df = pd.DataFrame(
        [
            {
                "drug_name": "WindMed",
                "common_drug_name": "Wind Generic",
                "highest_phase": "Phase III",
            }
        ]
    )

    global_df = pd.DataFrame(
        [
            {
                "globaldata_drug_id": "G-500",
                "drug_name": "WindMed",
                "common_drug_name": "Wind Generic",
                "highest_phase": "Phase III",
            }
        ]
    )

    matches = resolve_matches(adis_df, global_df, schema)

    assert len(matches) == 1
    assert matches[0]["adis_index"] == 0
    assert matches[0]["global_index"] == 0
    assert matches[0]["rule_name"] == "drug_name_plus_common_name_match"


def test_no_match_when_drug_name_differs():
    schema = load_schema()

    adis_df = pd.DataFrame([{"drug_name": "WindMed"}])
    global_df = pd.DataFrame([{"globaldata_drug_id": "G-500", "drug_name": "OtherDrug"}])

    matches = resolve_matches(adis_df, global_df, schema)

    assert matches == []


def test_duplicate_candidates_resolve_deterministically():
    schema = load_schema()

    adis_df = pd.DataFrame(
        [
            {
                "drug_name": "WindMed",
                "common_drug_name": "Wind Generic",
            }
        ]
    )

    global_df = pd.DataFrame(
        [
            {
                "globaldata_drug_id": "G-100",
                "drug_name": "WindMed",
                "common_drug_name": "Wind Generic",
            },
            {
                "globaldata_drug_id": "G-200",
                "drug_name": "WindMed",
                "common_drug_name": "Wind Generic",
            },
        ]
    )

    matches = resolve_matches(adis_df, global_df, schema)

    assert len(matches) == 1
    assert matches[0]["global_index"] == 0
    
def test_cross_source_id_lookup_primary_match():
    schema = load_schema()

    schema["cross_source_id_lookup"] = {
        "A-101": ["G-500"]
    }

    adis_df = pd.DataFrame(
        [
            {
                "adisinsight_drug_id": "A-101",
                "drug_name": "Adis Name",
            }
        ]
    )

    global_df = pd.DataFrame(
        [
            {
                "globaldata_drug_id": "G-500",
                "drug_name": "Different Name",
            }
        ]
    )

    matches = resolve_matches(adis_df, global_df, schema)

    assert len(matches) == 1
    assert matches[0]["adis_index"] == 0
    assert matches[0]["global_index"] == 0
    assert matches[0]["rule_name"] == "exact_source_id_match"
    assert matches[0]["confidence"] == 1.0
    
def test_many_to_one_not_allowed():
    schema = load_schema()

    adis_df = pd.DataFrame(
        [
            {"drug_name": "WindMed"},
            {"drug_name": "WindMed"},
        ]
    )

    global_df = pd.DataFrame(
        [
            {"globaldata_drug_id": "G-500", "drug_name": "WindMed"},
        ]
    )

    matches = resolve_matches(adis_df, global_df, schema)

    assert len(matches) == 1
    assert matches[0]["global_index"] == 0
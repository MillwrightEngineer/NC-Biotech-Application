from __future__ import annotations
import numpy as np
import pandas as pd

def inspect_summary(df: pd.DataFrame) -> dict:
    return {
        'rows': int(df.shape[0]),
        'cols': int(df.shape[1]),
        'duplicate_rows': int(df.duplicated().sum()),
        'missing_pct_top10': (df.isna().mean().mul(100).sort_values(ascending=False).head(10)).round(2).to_dict(),
        'dtypes': df.dtypes.astype(str).value_counts().to_dict(),
    }

def data_dictionary(df: pd.DataFrame, dataset_name: str) -> pd.DataFrame:
    dd = pd.DataFrame({
        'dataset': dataset_name,
        'column': df.columns,
        'dtype': df.dtypes.astype(str).values,
        'non_null_count': df.notna().sum().values,
        'missing_count': df.isna().sum().values,
        'missing_pct': (df.isna().mean()*100).round(2).values,
        'unique_count': df.nunique(dropna=True).values,
        'example_values': [df[c].dropna().astype(str).head(3).tolist() for c in df.columns],
    })
    return dd.sort_values(['missing_pct', 'unique_count'], ascending=[False, True])

def add_engineered_features(df: pd.DataFrame, max_object_cols: int = 30) -> pd.DataFrame:
    out = df.copy()
    obj_cols = [c for c in out.columns if out[c].dtype == 'object'][:max_object_cols]
    for c in obj_cols:
        s = out[c].astype(str)
        out[f'{c}__strlen'] = s.str.len()
        out[f'{c}__nlines'] = s.str.count(r'\n') + 1
    return out

def correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
    num = df.select_dtypes(include=[np.number]).copy()
    if num.shape[1] < 2:
        return pd.DataFrame()
    return num.corr(numeric_only=True)

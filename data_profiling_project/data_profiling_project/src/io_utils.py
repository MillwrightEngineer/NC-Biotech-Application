import pandas as pd

def _clean_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = df.columns.astype(str).str.strip()
    df = df.loc[:, ~df.columns.str.contains(r'^Unnamed', case=False, regex=True)]
    return df

def load_bizint(path, sheet_name='BizInt Export') -> pd.DataFrame:
    # title row present -> real header is second row
    df = pd.read_excel(path, sheet_name=sheet_name, header=1)
    return _clean_columns(df)

def load_global_multi(path) -> dict[str, pd.DataFrame]:
    # preamble present -> real header is around row 20
    sheets = {
        'basic': ('Basic Drug Information', 19),
        'desc': ('Detailed Drug Description', 19),
        'targets': ('Drug Target Details', 19),
    }
    out = {}
    for key, (sheet, header) in sheets.items():
        df = pd.read_excel(path, sheet_name=sheet, header=header)
        out[key] = _clean_columns(df)
    return out

def load_global_single(path, sheet_name='Drug Information') -> pd.DataFrame:
    # preamble present -> real header is around row 22
    df = pd.read_excel(path, sheet_name=sheet_name, header=21)
    return _clean_columns(df)

def load_adis(path, sheet_name='Sheet0') -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name=sheet_name)
    return _clean_columns(df)

import matplotlib.pyplot as plt
import pandas as pd

def plot_missingness(df: pd.DataFrame, title: str, top_n: int = 20, outfile: str | None = None):
    miss = (df.isna().mean()*100).sort_values(ascending=False).head(top_n)
    plt.figure(figsize=(10,5))
    plt.bar(miss.index.astype(str), miss.values)
    plt.xticks(rotation=75, ha='right')
    plt.ylabel('Missing (%)')
    plt.title(f'Top {top_n} Missing Columns - {title}')
    plt.tight_layout()
    if outfile:
        plt.savefig(outfile, dpi=150)
    plt.show()
    plt.close()

def plot_top_categories(df: pd.DataFrame, col: str, title: str, top_n: int = 15, outfile: str | None = None):
    counts = df[col].astype(str).value_counts().head(top_n)
    plt.figure(figsize=(10,5))
    plt.bar(counts.index.astype(str), counts.values)
    plt.xticks(rotation=75, ha='right')
    plt.ylabel('Count')
    plt.title(f'{title}: Top {top_n} values of {col}')
    plt.tight_layout()
    if outfile:
        plt.savefig(outfile, dpi=150)
    plt.show()
    plt.close()

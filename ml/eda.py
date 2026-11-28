from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "student-por.csv"
OUT = ROOT / "docs" / "visualizations"

def main():
    df = pd.read_csv(DATA, sep=";")
    OUT.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    plots = {
        "g3_distribution": (sns.histplot, {"x": "G3", "bins": 21, "kde": True}),
        "studytime_vs_g3": (sns.boxplot, {"x": "studytime", "y": "G3"}),
        "failures_vs_g3": (sns.boxplot, {"x": "failures", "y": "G3"}),
        "g1_vs_g3": (sns.scatterplot, {"x": "G1", "y": "G3", "alpha": 0.7}),
        "g2_vs_g3": (sns.scatterplot, {"x": "G2", "y": "G3", "alpha": 0.7}),
    }
    for name, (plot, kwargs) in plots.items():
        fig, ax = plt.subplots(figsize=(8, 5))
        plot(data=df, ax=ax, **kwargs)
        ax.set_title(name.replace("_", " ").title())
        fig.tight_layout()
        fig.savefig(OUT / f"{name}.png", dpi=150)
        plt.close(fig)

    print(f"EDA visualizations saved to {OUT}")

if __name__ == "__main__":
    main()

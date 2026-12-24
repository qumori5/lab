"""Summarize and plot the Japan Tourism Agency budget (unit: 100 million JPY)."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib import font_manager

HERE = Path(__file__).parent
# Japanese font fallbacks for Mac / iOS / Linux
installed = {f.name for f in font_manager.fontManager.ttflist}
japanese = [n for n in ("Hiragino Sans", "Noto Sans CJK JP") if n in installed]
plt.rcParams["font.family"] = japanese + ["sans-serif"]

df = pd.read_csv(HERE / "budget.csv")
df["initial"] = df["general"] + df["tax"]
df["total"] = df["initial"] + df["supplementary"]

# Catch transcription errors against the published totals
mismatch = df[(df["total"] - df["total_published"]).abs() > 1]
assert mismatch.empty, f"Total mismatch:\n{mismatch}"

enacted = df[df["stage"] == "enacted"].copy()
enacted["period"] = pd.cut(
    enacted["fiscal_year"],
    bins=[2007, 2015, 2018, 2022, 2026],
    labels=["2008-15", "2016-18", "2019-22", "2023-26"],
)
summary = enacted.groupby("period", observed=True)[
    ["initial", "supplementary", "total"]
].mean()
summary["supplementary_share"] = (
    enacted.groupby("period", observed=True)["supplementary"].sum()
    / enacted.groupby("period", observed=True)["total"].sum()
)
print(summary.round(2))

fig, ax = plt.subplots(figsize=(12, 6.5), dpi=150)
bottom = pd.Series(0.0, index=df.index)
for column, label, color in [
    ("general", "当初予算（一般財源）", "#257de0"),
    ("tax", "当初予算（国際観光旅客税）", "#f47230"),
    ("supplementary", "補正予算等", "#00b894"),
]:
    bars = ax.bar(df["era"], df[column], bottom=bottom, color=color,
                  label=label, width=0.65, edgecolor="white", linewidth=1)
    # Fade the budget request so it does not read as an enacted budget
    bars[-1].set_alpha(0.4)
    bottom += df[column]

for i, total in enumerate(df["total"]):
    ax.text(i, total + 20, f"{total:,.0f}", ha="center", fontsize=9)

ax.set_xticks(range(len(df)))
ax.set_xticklabels([f"{e}\n{y}" for e, y in zip(df["era"], df["fiscal_year"])],
                   fontsize=9)
ax.set_title("観光庁予算の推移（億円、R9は概算要求）", loc="left")
ax.spines[["top", "right", "left"]].set_visible(False)
ax.yaxis.grid(True, color="#e5e5e5")
ax.set_axisbelow(True)
ax.legend(frameon=False, loc="upper left")
fig.tight_layout()
fig.savefig(HERE / "budget_trend.png")

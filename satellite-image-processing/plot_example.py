"""Generate a compact portfolio figure from the fictional offline outputs."""
from pathlib import Path
import csv
import math

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
COLORS = ["#276D94", "#CD8245", "#ABB5BE"]
BACKGROUND = "#F6F8FA"


def rows(name):
    with (ROOT / "outputs" / (name + ".csv")).open(newline="") as handle:
        return list(csv.DictReader(handle))


def draw(ax, title, units, data):
    ax.set_title(title, loc="left", fontsize=13, fontweight="semibold", pad=13)
    ax.set_ylabel(units, color="#4B5B66", fontsize=9)
    for i, value in enumerate(data):
        if value is None or not math.isfinite(value):
            ax.text(i, .065, "Missing", transform=ax.get_xaxis_transform(),
                    ha="center", fontsize=8, color="#6D7983")
        else:
            ax.bar(i, value, color=COLORS[i], width=.62)
            if value == 0:
                ax.text(i, .065, "0", transform=ax.get_xaxis_transform(),
                        ha="center", fontsize=8, color=COLORS[i])
    ax.set_xticks(range(3), ["A", "B", "C"])
    ax.grid(axis="y", color="#DFE5EA", linewidth=.7)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#C9D2D9")
    ax.tick_params(axis="both", labelsize=9, length=0)


def column(name, field):
    return [float(row[field]) if row[field] else None for row in rows(name)]


def main():
    fig, axes = plt.subplots(2, 4, figsize=(14, 7.7), facecolor=BACKGROUND)
    for ax in axes.flat:
        ax.set_facecolor(BACKGROUND)
    draw(axes[0, 0], "Nighttime lights", "Calibrated sum", column("nighttime-lights", "calibrated_total"))
    draw(axes[0, 1], "Landsat", "Composite NDVI", column("landsat", "NDVI"))
    draw(axes[0, 2], "MODIS vegetation", "Mean NDVI", column("ndvi", "mean_ndvi"))
    aod = rows("atmospheric-data")
    draw(axes[0, 3], "Atmospheric data", "AOD · month 1",
         [float(r["AOD"]) if r["AOD"] else None for r in aod if r["month"] == "1"])
    draw(axes[1, 0], "Cropland", "Fraction", column("cropland", "fraction_cropland"))
    draw(axes[1, 1], "Elevation", "Meters", column("elevation", "mean_elevation_m"))
    draw(axes[1, 2], "Temperature", "Kelvin", column("temperature", "mean_temp_k"))
    axes[1, 3].set_axis_off()
    axes[1, 3].text(0, .72, "Fictional regions", fontsize=14, fontweight="semibold", va="top")
    axes[1, 3].text(0, .52, "A and B contain valid observations.\nC is fully masked. Zero is a valid\nresult when observations exist.",
                    color="#4B5B66", fontsize=10, linespacing=1.6, va="top")
    fig.text(.06, .94, "Satellite image processing", fontsize=27, fontweight="bold", color="#172B3A")
    fig.text(.06, .895, "Offline example · invented pixel values", fontsize=12, color="#4B5B66")
    fig.subplots_adjust(left=.085, right=.96, top=.80, bottom=.10, wspace=.47, hspace=.64)
    fig.savefig(ROOT / "example" / "workflow_preview.png", dpi=150, facecolor=BACKGROUND)


if __name__ == "__main__":
    main()

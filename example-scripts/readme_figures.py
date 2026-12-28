# -*- coding: utf-8 -*-
"""
Make the figures of README.md, in a light and a dark version, in
misc/assets. Rerun it when the interpolation or the database changes.

Usage: python example-scripts/readme_figures.py
"""

import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Matplotlib needs NumPy arrays; set before AstroPlasma is imported
os.environ["RUN_ON_GPU"] = "0"

from astro_plasma import EmissionSpectrum, Ionization

SCRIPT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = SCRIPT_DIR.parent / "misc" / "assets"

STYLE = {
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.top": True,
    "ytick.right": True,
    "axes.grid": True,
    "axes.axisbelow": True,
    "lines.dash_capstyle": "round",
    "lines.solid_capstyle": "round",
    "figure.dpi": 200,
    "savefig.transparent": True,
}


def page_style(page):
    front = "white" if page == "dark" else "black"
    names = ("text.color", "axes.labelcolor", "axes.edgecolor", "xtick.color", "ytick.color")
    return {**STYLE, **{name: front for name in names}, "grid.color": "#606060" if page == "dark" else "#b0b0b0"}


def oxygen_fractions():
    """Oxygen in CIE: the table printed by Cloudy against AstroPlasma."""
    table = np.genfromtxt(SCRIPT_DIR / "ion-frac-Oxygen.txt", skip_header=1, missing_values="--", filling_values=np.nan)
    temperature = np.logspace(4.2, 7.2, 500)
    kwargs = dict(metallicity=0.99, redshift=0.001, element=8, mode="CIE")
    fraction = Ionization.interpolate_ion_frac(temperature=temperature, **kwargs)

    # Agreement at the temperatures of the Cloudy table
    inside = (table[:, 0] >= 4.2) & (table[:, 0] <= 7.2)
    difference = Ionization.interpolate_ion_frac(temperature=10 ** table[inside, 0], **kwargs) - table[inside, 1:]
    for limit in (-2, -4):
        selected = np.abs(difference[table[inside, 1:] > limit])
        print(f"O ions with fraction > 1e{limit}: median difference {np.median(selected):.3f} dex, largest {selected.max():.3f} dex")

    def draw(ax, page):
        for ion, name in ((5, "V"), (6, "VI"), (7, "VII"), (8, "VIII")):
            (line,) = ax.loglog(temperature, 10 ** fraction[:, ion - 1], lw=4, alpha=0.6, label=rf"$f_{{\rm O{name}}}$")
            ax.loglog(10 ** table[:, 0], 10 ** table[:, ion], "--", lw=1.5, color=line.get_color())
        ax.set(xlim=(4e4, 10**7.2), ylim=(1e-10, 1.5), xlabel="Temperature (K)", ylabel="Ionization fraction")
        ax.set_title("Dashed: Cloudy, solid: AstroPlasma")
        ax.legend(loc="upper left", framealpha=0.0)

    return draw


def example_spectrum():
    """The spectrum of the user guide."""
    spectrum = EmissionSpectrum.interpolate_spectrum(nH=1.2e-04, temperature=4.2e05, metallicity=0.99, redshift=0.001, mode="CIE")

    def draw(ax, page):
        ax.loglog(spectrum[:, 0], spectrum[:, 1], lw=1.0, color="tab:cyan" if page == "dark" else "tab:blue")
        ax.set(xlim=(1.0e-10, 3.2), ylim=(1e-45, 1e-27), xlabel="Energy (keV)")
        ax.set_ylabel(r"Emissivity $4 \pi \nu j_{\nu}$ ($\rm erg\ cm^{-3}\ s^{-1}$)")

    return draw


if __name__ == "__main__":
    OUTPUT_DIR.mkdir(exist_ok=True)
    for name, draw in (("oxygen_fractions", oxygen_fractions()), ("example_spectrum", example_spectrum())):
        for page in ("light", "dark"):
            with matplotlib.rc_context(page_style(page)):
                fig, ax = plt.subplots(figsize=(6.4, 4.8), layout="constrained")
                draw(ax, page)
                fig.savefig(OUTPUT_DIR / f"{name}_{page}.png")
                plt.close(fig)

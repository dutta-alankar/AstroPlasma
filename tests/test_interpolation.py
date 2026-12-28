# -*- coding: utf-8 -*-
"""
Compare the interpolation with an independent one (SciPy) of the raw table, and
check the number densities for consistency.
"""

import warnings

import h5py
import numpy as np
import pytest
from scipy.interpolate import RegularGridInterpolator

from astro_plasma import EmissionSpectrum, Ionization
from astro_plasma.core.constants import Xp, X_solar
from astro_plasma.core.utils import should_check_or_download_data

OVI, HI = (8 - 1) * (8 + 2) // 2 + 5, 0  # columns of the ionization table


def to_numpy(x):
    return np.asarray(x.get() if hasattr(x, "get") else x)


def scipy_reference(table, dataset, column, nH, temperature, metallicity, density_power=0):
    """
    Multilinear in log10 nH, T and Z at redshift 0, of values / nH**density_power.

    Reads only the part of the table around the points, as every data file is
    ~130 MB and has to be downloaded on a fresh installation.
    """
    axes = (table.Z_data, table.T_data, table.nH_data)
    points = [np.atleast_1d(np.asarray(p, dtype=float)) for p in (metallicity, temperature, nH)]
    index = [
        np.arange(max(np.searchsorted(axis, p.min(), side="right") - 1, 0), min(np.searchsorted(axis, p.max()), axis.size - 1) + 1)
        for axis, p in zip(axes, points)
    ]
    k, j, i = np.meshgrid(*index, indexing="ij")
    rows = (k * table.T_data.size + j) * table.nH_data.size + i

    batches = {int(batch) for batch in np.unique(rows // table.batch_size)}
    if should_check_or_download_data():
        table._check_and_download(specific_file_ids=batches)
    values = np.empty(rows.shape)
    for batch in batches:
        with h5py.File(table._get_file_path(batch), "r") as data:
            here = rows // table.batch_size == batch
            values[here] = data[dataset][:, column][rows[here] % table.batch_size]

    grid = [axis[n] for axis, n in zip(axes, index)]
    interpolator = RegularGridInterpolator([np.log10(g) for g in grid], values / grid[2] ** density_power)
    return points[2] ** density_power * interpolator(np.log10(np.column_stack(np.broadcast_arrays(*points))))


@pytest.fixture
def gas():
    rng = np.random.default_rng(1)
    return 10 ** rng.uniform(-5.5, -0.1, 200), 10 ** rng.uniform(3.9, 7.4, 200), rng.uniform(0.99, 1.4, 200)


@pytest.mark.parametrize("mode", ["PIE", "CIE"])
@pytest.mark.parametrize("element, column", [("OVI", OVI), ("HI", HI)])
def test_ion_fraction_against_scipy(gas, mode, element, column):
    nH, temperature, metallicity = gas
    expected = scipy_reference(Ionization, f"output/fracIon/{mode}", column, nH, temperature, metallicity)
    found = Ionization.interpolate_ion_frac(nH=nH, temperature=temperature, metallicity=metallicity, redshift=np.zeros(nH.size), element=element, mode=mode)
    assert np.allclose(to_numpy(found), expected, rtol=1e-10)


def test_table_points_are_returned_exactly():
    i, j, k = 80, 12, 13
    row = (k * Ionization.T_data.size + j) * Ionization.nH_data.size + i
    found = Ionization.interpolate_ion_frac(
        nH=Ionization.nH_data[i], temperature=Ionization.T_data[j], metallicity=Ionization.Z_data[k], redshift=0.0, mode="PIE", all_ions=True
    )
    # The call above has downloaded the file if it was missing
    with h5py.File(Ionization._get_file_path(row // Ionization.batch_size), "r") as data:
        expected = data["output/fracIon/PIE"][row % Ionization.batch_size]
    assert np.allclose(to_numpy(found), expected, rtol=1e-6)


def test_redshift_between_entries_is_linear():
    low, high = Ionization.red_data[:2]
    kwargs = dict(nH=3e-3, temperature=1.5e4, metallicity=0.4, element="OVI", mode="PIE")
    at = [float(Ionization.interpolate_ion_frac(redshift=z, **kwargs)) for z in (low, low + 0.25 * (high - low), high)]
    assert np.isclose(at[1], 0.75 * at[0] + 0.25 * at[2])


def test_outside_table_takes_edge_value():
    kwargs = dict(nH=1e-3, redshift=0.0, element="OVI", mode="PIE")
    edge = Ionization.interpolate_ion_frac(temperature=Ionization.T_data[0], metallicity=Ionization.Z_data[0], **kwargs)
    with pytest.warns(RuntimeWarning, match="temperature between") as caught:
        outside = Ionization.interpolate_ion_frac(temperature=1e3, metallicity=0.0, **kwargs)
    assert any("metallicity between" in str(w.message) for w in caught)
    assert np.isclose(float(edge), float(outside))


def test_spectrum_against_scipy():
    nH, temperature, metallicity = 1.2e-5, 1e7, 0.2
    spectrum = to_numpy(EmissionSpectrum.interpolate_spectrum(nH=nH, temperature=temperature, metallicity=metallicity, redshift=0.0, mode="PIE"))
    for column in np.argsort(spectrum[:, 1])[-3:]:
        expected = scipy_reference(EmissionSpectrum, "output/emission/PIE/total", column, nH, temperature, metallicity, density_power=2)
        assert np.isclose(spectrum[column, 1], expected[0], rtol=1e-6, atol=0.0)


@pytest.mark.parametrize("metallicity", [0.4, 1.0])
def test_number_densities_are_consistent(metallicity):
    kwargs = dict(nH=1e-3, temperature=2e4, metallicity=metallicity, redshift=0.0, mode="PIE")
    n = {part: float(Ionization.interpolate_num_dens(part_type=part, **kwargs)) for part in ("all", "electron", "ion", "neutral")}
    assert np.isclose(n["all"], n["electron"] + n["ion"] + n["neutral"], atol=0.0)
    # Hydrogen does not scale with metallicity
    hydrogen = sum(float(Ionization.interpolate_num_dens(element=element, **kwargs)) for element in ("HI", "HII"))
    assert np.isclose(hydrogen, 1e-3 * Xp(metallicity) / X_solar, rtol=2e-2, atol=0.0)


def test_no_warning_inside_table():
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        for edge in (0, -1):
            Ionization.interpolate_ion_frac(
                nH=Ionization.nH_data[edge],
                temperature=Ionization.T_data[edge],
                metallicity=Ionization.Z_data[edge],
                redshift=Ionization.red_data[edge],
                element="OVI",
                mode="PIE",
            )


@pytest.mark.parametrize("mode", ["PIE", "CIE"])
def test_emission_at_lowest_densities(mode):
    """Issue 39: below nH = 1.8e-6 the spectrum was ~12 orders of magnitude too bright."""
    kwargs = dict(temperature=1e7, metallicity=0.2, redshift=0, mode=mode)
    low, high = (to_numpy(EmissionSpectrum.interpolate_spectrum(nH=nH, **kwargs))[:, 1].sum() for nH in (1.1e-6, 2e-6))
    assert np.isclose(low / high, (1.1 / 2) ** 2, rtol=0.05)


def test_emission_scales_with_density_squared():
    # Two-body emission of collisional gas. Above nH = 1e-4 the tabulated lines near
    # 1 keV depart from it by a few per cent. The table densities are 0.25 dex apart,
    # so all but the first and last of these lie between them.
    kwargs = dict(temperature=1e7, metallicity=0.2, redshift=0, mode="CIE")
    nH = np.logspace(-5, -4, 8)
    scaled = [to_numpy(EmissionSpectrum.interpolate_spectrum(nH=n, **kwargs))[:, 1].sum() / n**2 for n in nH]
    assert np.allclose(scaled, scaled[0], rtol=0.01, atol=0.0)

# -*- coding: utf-8 -*-
"""
A redshift within REDSHIFT_MATCH_TOL of a tabulated one must use that table
entry alone; any other redshift is interpolated between its two neighbours.
"""

import numpy as np
import pytest

from astro_plasma import Ionization
from astro_plasma.core.datasift import REDSHIFT_MATCH_TOL

nH = np.array([1.2e-4, 3.0e-3, 0.11])
temperature = np.array([4.2e5, 1.5e4, 2.3e4])
metallicity = 0.4


def frac(redshift, nH=nH, temperature=temperature):
    # OVI in PIE depends strongly on the UV background, hence on redshift
    result = Ionization.interpolate_ion_frac(nH=nH, temperature=temperature, metallicity=metallicity, redshift=redshift, element="OVI", mode="PIE")
    return np.asarray(result.get() if hasattr(result, "get") else result)


def test_only_the_matched_redshift_is_read():
    per_redshift = Ionization.total_size // Ionization.red_data.size
    for m, tabulated in enumerate(Ionization.red_data):
        batches = Ionization._find_all_batches_single(nH[0], temperature[0], metallicity, tabulated + 0.5 * REDSHIFT_MATCH_TOL)
        assert min(batches) >= m * per_redshift // Ionization.batch_size
        assert max(batches) <= ((m + 1) * per_redshift - 1) // Ionization.batch_size


def test_only_the_matched_redshift_is_read_for_arrays():
    Ionization._interpolate_ion_frac_all(nH, temperature, metallicity, 0.0, "PIE")
    batches = Ionization._interp_table_cache[0][1]
    assert max(batches) < Ionization.total_size // Ionization.red_data.size // Ionization.batch_size


def test_redshift_within_tolerance_equals_tabulated():
    tabulated = Ionization.red_data
    for entry in (0, 1, tabulated.size - 1):
        exact = frac(tabulated[entry])
        for offset in (-0.9, 0.5, 0.9):
            assert np.array_equal(frac(tabulated[entry] + offset * REDSHIFT_MATCH_TOL), exact)


def test_redshift_outside_tolerance_is_interpolated():
    low, high = Ionization.red_data[:2]
    at_low, at_high = frac(low), frac(high)
    between = frac(low + 1.5 * REDSHIFT_MATCH_TOL)
    assert not np.allclose(at_low, at_high)
    assert np.all(between > np.minimum(at_low, at_high)) and np.all(between < np.maximum(at_low, at_high))


@pytest.mark.parametrize("mixed", [[0.0, 0.05, 1.2], [0.001, 0.1714, 0.0]])
def test_per_cell_redshifts_match_single_calls(mixed):
    together = Ionization.interpolate_ion_frac(
        nH=nH,
        temperature=temperature,
        metallicity=np.full(nH.size, metallicity),
        redshift=np.array(mixed),
        element="OVI",
        mode="PIE",
    )
    together = np.asarray(together.get() if hasattr(together, "get") else together)
    single = [frac(z, nH=n, temperature=t) for z, n, t in zip(mixed, nH, temperature)]
    assert np.allclose(together, np.array(single), rtol=1e-12)

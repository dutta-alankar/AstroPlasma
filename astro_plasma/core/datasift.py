# -*- coding: utf-8 -*-
"""
Created on Tue Apr  4 21:30:23 2023

@author: alankar
"""

from abc import ABC, abstractmethod
from itertools import product
import math
import warnings
from pathlib import Path
from typing import Protocol, Callable, Optional, Union, Tuple, List, Set
import h5py
import numpy as _numpy  # always CPU numpy — used for small lookup tables in __init__
from .compat import np
from .utils import should_check_or_download_data

_warn = False

# A requested redshift this close to a tabulated one uses that table entry
# directly; only redshifts further from every entry are interpolated.
REDSHIFT_MATCH_TOL = 1.0e-2


def _spans_a_decade(grid: "_numpy.ndarray") -> bool:
    """True if a table grid is positive and covers more than 1 dex."""
    return bool(grid[0] > 0 and grid[-1] > 10.0 * grid[0])


class inherited_from_DataSift(Protocol):
    # This must be compulsorily implemented by any class inheriting from DataSift
    _check_and_download: Callable


class DataSift(ABC):
    def __init__(
        self: "DataSift",
        child_obj: "inherited_from_DataSift",
        data: h5py.File,
    ) -> None:
        """
        Prepares the location to read data for interpolation.

        Returns
        -------
        None.

        """
        # Use plain NumPy for these small parameter lookup arrays.  They are
        # loaded once at __init__ time (before any MPI rank sets its CuPy device)
        # and are only used for scalar index searches — not GPU vectorisation.
        # Storing them as CuPy arrays would pin them to GPU 0 and trigger
        # cross-device peer-access warnings on every other rank.
        self.nH_data = _numpy.asarray(data["params/nH"][()])
        self.T_data = _numpy.asarray(data["params/temperature"][()])
        self.Z_data = _numpy.asarray(data["params/metallicity"][()])
        self.red_data = _numpy.asarray(data["params/redshift"][()])

        self.batch_size = int(_numpy.prod(_numpy.asarray(data["header/batch_dim"][()])))
        self.total_size = int(_numpy.prod(_numpy.asarray(data["header/total_size"][()])))
        self._check_and_download = child_obj._check_and_download

    def _identify_batch(self: "DataSift", i: int, j: int, k: int, m: int) -> int:
        batch_id = self._get_counter(i, j, k, m) // self.batch_size
        return batch_id

    def _get_counter(self: "DataSift", i: int, j: int, k: int, m: int) -> int:
        counter = (
            (m) * self.Z_data.shape[0] * self.T_data.shape[0] * self.nH_data.shape[0]
            + (k) * self.T_data.shape[0] * self.nH_data.shape[0]
            + (j) * self.nH_data.shape[0]
            + (i)
        )
        return counter

    def _determine_multiple_input(
        self: "DataSift",
        nH: Union[int, float, List, np.ndarray],
        temperature: Union[int, float, List, np.ndarray],
        metallicity: Union[int, float, List, np.ndarray],
        redshift: Union[int, float, List, np.ndarray],
    ) -> bool:
        """
        Determine if multiple datapoints are requested.

        Parameters
        ----------
        nH : float
            Hydrogen number density (all hydrogen both neutral and ionized.
        temperature : float, array, list
            Plasma temperature.
        metallicity : float, array, list
            Plasma metallicity with respect to solar.
        redshift : float, array, list
            Cosmological redshift of the universe.

        Returns
        -------
        condition : bool
            True if multiple data is requested

        """
        condition = isinstance(nH, list) or isinstance(nH, np.ndarray)
        condition = condition and (isinstance(temperature, list) or isinstance(temperature, np.ndarray))
        condition = condition and (isinstance(metallicity, list) or isinstance(metallicity, np.ndarray))
        condition = condition and (isinstance(redshift, list) or isinstance(redshift, np.ndarray))

        return condition

    def _process_arguments_flags(
        self: "DataSift",
        nH: Union[int, float, List, np.ndarray],
        temperature: Union[int, float, List, np.ndarray],
        metallicity: Union[int, float, List, np.ndarray],
        redshift: Union[int, float, List, np.ndarray],
    ) -> Tuple[List[bool], List[bool]]:
        """
        Determine if multiple datapoints are requested. Flags if
        some of the arguments are arrays. Also flags if any array
        is of size 1 which is a dummy array.

        Parameters
        ----------
        nH : float
            Hydrogen number density (all hydrogen both neutral and ionized.
        temperature : float, array, list
            Plasma temperature.
        metallicity : float, array, list
            Plasma metallicity with respect to solar.
        redshift : float, array, list
            Cosmological redshift of the universe.

        Returns
        -------
        flags tuple : tuple
            flags.

        """
        # _argument_type = ["nH", "temperature", "metallicity", "redshift"]
        _array_argument = [True, True, True, True]  # array to flag which arguments are arrays
        _array_argument[0] = isinstance(nH, list) or (isinstance(nH, np.ndarray) and np.array(nH).ndim > 0)
        _array_argument[1] = isinstance(temperature, list) or (isinstance(temperature, np.ndarray) and np.array(temperature).ndim > 0)
        _array_argument[2] = isinstance(metallicity, list) or (isinstance(metallicity, np.ndarray) and np.array(metallicity).ndim > 0)
        _array_argument[3] = isinstance(redshift, list) or (isinstance(redshift, np.ndarray) and np.array(redshift).ndim > 0)

        _dummy_array = [False, False, False, False]  # array to flag which arguments are length 1 array
        if _array_argument[0]:
            _dummy_array[0] = np.array(nH).shape[0] == 1
        if _array_argument[1]:
            _dummy_array[1] = np.array(temperature).shape[0] == 1
        if _array_argument[2]:
            _dummy_array[2] = np.array(metallicity).shape[0] == 1
        if _array_argument[3]:
            _dummy_array[3] = np.array(redshift).shape[0] == 1

        return (_array_argument, _dummy_array)

    def _prepare_arguments(
        self: "DataSift",
        nH: Union[int, float, List, np.ndarray],
        temperature: Union[int, float, List, np.ndarray],
        metallicity: Union[int, float, List, np.ndarray],
        redshift: Union[int, float, List, np.ndarray],
        _array_argument: List[bool],
        _dummy_array: List[bool],
    ) -> Tuple[Optional[Tuple[int]], List[np.ndarray]]:
        """
        Determine if multiple datapoints are requested.

        Parameters
        ----------
        nH : float
            Hydrogen number density (all hydrogen both neutral and ionized.
        temperature : float, array, list
            Plasma temperature.
        metallicity : float, array, list
            Plasma metallicity with respect to solar.
        redshift : float, array, list
            Cosmological redshift of the universe.

        Returns
        -------
        input data tuple : tuple
            prepared input data.

        """
        _input_shape: Optional[Tuple[int]] = None
        argument_collection = [np.array(nH), np.array(temperature), np.array(metallicity), np.array(redshift)]
        for indx, _if_this_is_arr in enumerate(_array_argument):
            if not (_if_this_is_arr):
                argument_collection[indx] = np.array(
                    [
                        argument_collection[indx],
                    ]
                )
            else:
                if _input_shape is None:
                    _input_shape = argument_collection[indx].shape
                else:
                    if _input_shape != argument_collection[indx].shape:
                        print("Error: ", argument_collection[indx].shape, _input_shape)
                        print("Argument: ", argument_collection[indx])
                        raise ValueError("Check needed from user: Invalid input arguments which are not in compliance with each other! Code Aborted!")
            argument_collection[indx] = argument_collection[indx].flatten()
        if sum(_dummy_array) == 4 or sum(_array_argument) == 0:
            _input_shape = (1,)  # default only one datapoint is requested
        if _input_shape is None:
            raise ValueError("Check needed from user: Invalid input arguments which are not in compliance with each other! Code Aborted!")
        return (_input_shape, argument_collection)

    def _find_all_batches(
        self: "DataSift",
        nH: Union[int, float, List, np.ndarray],
        temperature: Union[int, float, List, np.ndarray],
        metallicity: Union[int, float, List, np.ndarray],
        redshift: Union[int, float, List, np.ndarray],
    ) -> Set[int]:
        """
        Determine if multiple datapoints are requested.

        Parameters
        ----------
        nH : float
            Hydrogen number density (all hydrogen both neutral and ionized.
        temperature : float, array, list
            Plasma temperature.
        metallicity : float, array, list
            Plasma metallicity with respect to solar.
        redshift : float, array, list
            Cosmological redshift of the universe.

        Returns
        -------
        batch_ids : set
            Set of all the unique batch ids from the entire requested data.

        """

        _array_argument, _dummy_array = self._array_argument, self._dummy_array
        argument_collection = self.argument_collection
        # Convert to plain NumPy once.  When RUN_ON_GPU=1, argument_collection
        # contains CuPy arrays; indexing them element-by-element would cause one
        # device→host sync per cell.  A single _numpy.asarray bulk-copies each
        # vector to the host so the index search below stays on CPU.
        argument_collection_cpu = [a.get() if hasattr(a, "get") else _numpy.asarray(a) for a in argument_collection]

        if sum(_dummy_array) == 4 or sum(_array_argument) == 0:
            _argument = [argument[0] for argument in argument_collection_cpu]
            return self._find_all_batches_single(*_argument)

        # Vectorised replacement for the former per-cell Python loop.  That loop
        # ran _find_all_batches_single once per cell (~12 NumPy reductions each)
        # and dominated the wall-time on grids of 10^7+ cells.  Here the
        # candidate grid indices are collected per dimension over all cells at
        # once, and the batch ids are those covering the Cartesian product of
        # the per-dimension candidate sets.  That product is a superset of the
        # union of the per-cell products the old loop accumulated, so no needed
        # batch is ever missed.
        candidate_indices = []
        for arg_pos, grid in enumerate((self.nH_data, self.T_data, self.Z_data, self.red_data)):
            vals = _numpy.asarray(argument_collection_cpu[arg_pos], dtype=float).ravel()
            if _dummy_array[arg_pos] or not _array_argument[arg_pos]:
                vals = vals[:1]
            candidate_indices.append(self._candidate_indices(vals, _numpy.asarray(grid, dtype=float)))

            if arg_pos == 3:
                # A matched redshift only ever reads its own table entry
                nearest, matched = self._match_redshift(vals)
                candidate_indices[3] = _numpy.unique(
                    _numpy.concatenate((nearest[matched], self._candidate_indices(vals[~matched], _numpy.asarray(grid, dtype=float))))
                ).astype(_numpy.int64)

        i_cand, j_cand, k_cand, m_cand = candidate_indices
        n_nH, n_T, n_Z = self.nH_data.shape[0], self.T_data.shape[0], self.Z_data.shape[0]
        counters = (
            m_cand[:, None, None, None] * n_Z * n_T * n_nH
            + k_cand[None, :, None, None] * n_T * n_nH
            + j_cand[None, None, :, None] * n_nH
            + i_cand[None, None, None, :]
        )
        _all_batches_all_data: Set[int] = {int(b) for b in _numpy.unique(counters // self.batch_size)}
        if _all_batches_all_data == set():
            raise ValueError("Problem identifying batches! Code Aborted!")
        return _all_batches_all_data

    @staticmethod
    def _candidate_indices(vals: "_numpy.ndarray", grid: "_numpy.ndarray") -> "_numpy.ndarray":
        """
        Grid indices along one dimension that any of ``vals`` can reference.

        Mirrors _identify_pos_in_each_dim followed by _transform_edges (which
        picks [s-1, s], or [eq-1, eq, eq+1] on an exact grid hit, then folds the
        -1 and N overflows back in) and additionally includes the floor/ceil
        pair that _interpolate's own searchsorted corner arithmetic gathers, so
        the batch set always covers every table row the interpolation reads.

        Parameters
        ----------
        vals : np.ndarray
            Query values along this dimension (plain NumPy, any length).
        grid : np.ndarray
            Ascending table grid for this dimension.

        Returns
        -------
        np.ndarray
            Sorted unique int64 indices into ``grid``.

        """
        n = grid.shape[0]
        lo = _numpy.searchsorted(grid, vals, side="left")  # == count(grid < v)
        hi = _numpy.searchsorted(grid, vals, side="right")  # == count(grid <= v)
        exact = hi > lo

        # Corners picked by _interpolate: clip(searchsorted(right) - 1, 0, n - 2), and +1
        floor = _numpy.clip(hi - 1, 0, max(n - 2, 0))
        candidates = _numpy.concatenate(
            (
                lo - 1,
                lo,
                _numpy.where(exact, lo + 1, lo),
                floor,
                floor + 1,
            )
        )
        return _numpy.unique(_numpy.clip(candidates, 0, n - 1)).astype(_numpy.int64)

    def _match_redshift(self: "DataSift", redshift: "_numpy.ndarray") -> Tuple["_numpy.ndarray", "_numpy.ndarray"]:
        """
        Match requested redshifts to the tabulated ones.

        Parameters
        ----------
        redshift : np.ndarray
            Requested redshifts (plain NumPy, 1D).

        Returns
        -------
        (nearest, matched) : (np.ndarray, np.ndarray)
            Index of the closest tabulated redshift, and whether it lies within
            REDSHIFT_MATCH_TOL so that no redshift interpolation is needed.

        """
        grid = _numpy.asarray(self.red_data, dtype=float)
        upper = _numpy.clip(_numpy.searchsorted(grid, redshift), 0, grid.shape[0] - 1)
        lower = _numpy.maximum(upper - 1, 0)
        nearest = _numpy.where(redshift - grid[lower] <= grid[upper] - redshift, lower, upper)
        return nearest, _numpy.abs(grid[nearest] - redshift) <= REDSHIFT_MATCH_TOL

    def _warn_outside_table(self: "DataSift", argument_collection: List[np.ndarray]) -> None:
        """
        Warn about requests outside the tabulated range, which get the value at its edge.

        Parameters
        ----------
        argument_collection : list
            Requested density, temperature, metallicity and redshift (1D arrays).

        """
        names = ("nH", "temperature", "metallicity", "redshift")
        for name, grid, values in zip(names, (self.nH_data, self.T_data, self.Z_data, self.red_data), argument_collection):
            low, high = float(grid[0]), float(grid[-1])
            slack = REDSHIFT_MATCH_TOL if name == "redshift" else 1.0e-6 * low  # rounding is not worth a warning
            smallest, largest = float(values.min()), float(values.max())
            if smallest < low - slack or largest > high + (slack if name == "redshift" else 1.0e-6 * high):
                warnings.warn(
                    f"{name} between {smallest:.4g} and {largest:.4g} requested, but the Cloudy table only covers "
                    f"{low:.4g} to {high:.4g}. The value at the edge of the table is used outside this range.",
                    RuntimeWarning,
                    stacklevel=4,
                )

    def _transform_edges(self: "DataSift", i: int, j: int, k: int, m: int) -> Tuple[int, int, int, int]:
        # Detect the edge cases
        if i == self.nH_data.shape[0]:
            if _warn:
                print("Problem: nH")
            i = i - 1
        if i == -1:
            if _warn:
                print("Problem: nH")
            i = i + 1
        if j == self.T_data.shape[0]:
            if _warn:
                print("Problem: T")
            j = j - 1
        if j == -1:
            if _warn:
                print("Problem: T")
            j = j + 1
        if k == self.Z_data.shape[0]:
            if _warn:
                print("Problem: met")
            k = k - 1
        if k == -1:
            if _warn:
                print("Problem: met")
            k = k + 1
        if m == self.red_data.shape[0]:
            if _warn:
                print("Problem: red")
            m = m - 1
        if m == -1:
            if _warn:
                print("Problem: red")
            m = m + 1
        return (i, j, k, m)

    def _identify_pos_in_each_dim(
        self: "DataSift",
        nH: Union[int, float],
        temperature: Union[int, float],
        metallicity: Union[int, float],
        redshift: Union[int, float],
    ) -> Tuple[List[int], List[int], List[int], List[int]]:
        # This function receives scalar values extracted element-by-element from
        # the argument arrays.  When RUN_ON_GPU=1 those scalars are CuPy 0-d
        # arrays and self.*_data are plain NumPy arrays (by design in __init__).
        # CuPy refuses mixed-type comparisons (cupy_0d == numpy_array), so we
        # force everything to plain Python floats before the comparisons.
        nH = float(nH)
        temperature = float(temperature)
        metallicity = float(metallicity)
        redshift = float(redshift)
        # positions in each data just around the requested value for any variable
        # NOTE: self.*_data are plain NumPy arrays and the scalars are Python
        # floats, so all comparisons/reductions here must use _numpy (plain
        # NumPy) rather than np (which equals CuPy when RUN_ON_GPU=1).
        # CuPy's where/sum routines explicitly reject non-CuPy array inputs.
        i_vals, j_vals, k_vals, m_vals = None, None, None, None
        if int(_numpy.sum(nH == self.nH_data)) == 1:
            eq = int(_numpy.where(nH == self.nH_data)[0][0])
            i_vals = [eq - 1, eq, eq + 1]
        else:
            _s = int(_numpy.sum(nH > self.nH_data))
            i_vals = [_s - 1, _s]

        if int(_numpy.sum(temperature == self.T_data)) == 1:
            eq = int(_numpy.where(temperature == self.T_data)[0][0])
            j_vals = [eq - 1, eq, eq + 1]
        else:
            _s = int(_numpy.sum(temperature > self.T_data))
            j_vals = [_s - 1, _s]

        if int(_numpy.sum(metallicity == self.Z_data)) == 1:
            eq = int(_numpy.where(metallicity == self.Z_data)[0][0])
            k_vals = [eq - 1, eq, eq + 1]
        else:
            _s = int(_numpy.sum(metallicity > self.Z_data))
            k_vals = [_s - 1, _s]

        nearest, matched = self._match_redshift(_numpy.array([redshift]))
        if matched[0]:
            m_vals = [int(nearest[0])]
        else:
            _s = int(_numpy.sum(redshift > self.red_data))
            m_vals = [_s - 1, _s]

        return (i_vals, j_vals, k_vals, m_vals)

    def _find_all_batches_single(
        self: "DataSift",
        nH: Union[int, float],
        temperature: Union[int, float],
        metallicity: Union[int, float],
        redshift: Union[int, float],
    ) -> Set[int]:
        """
        Find the batches needed from the data files.

        Parameters
        ----------
        nH : float
            Hydrogen number density (all hydrogen both neutral and ionized.
        temperature : float
            Plasma temperature.
        metallicity : float
            Plasma metallicity with respect to solar.
        redshift : float
            Cosmological redshift of the universe.

        Returns
        -------
        batch_ids : set
            Set of all the unique batch ids.

        """
        i_vals, j_vals, k_vals, m_vals = self._identify_pos_in_each_dim(nH, temperature, metallicity, redshift)

        batch_ids = set()
        # identify unique batches
        for i, j, k, m in product(i_vals, j_vals, k_vals, m_vals):
            i, j, k, m = self._transform_edges(i, j, k, m)
            batch_id = self._identify_batch(i, j, k, m)
            batch_ids.add(batch_id)

        # print("Batches involved: ", batch_ids)

        # self._fetch_data(batch_ids)

        return batch_ids

    """
    @abstractmethod
    def _fetch_data(self: "DataSift", batch_ids: Set[int]) -> None:
        pass
    """

    @abstractmethod
    def _get_file_path(self: "DataSift", batch_id: int) -> Path:
        pass

    def _interpolate(
        self: "DataSift",
        nH: Union[int, float, list, np.ndarray],
        temperature: Union[int, float, list, np.ndarray],
        metallicity: Union[int, float, list, np.ndarray],
        redshift: Union[int, float, list, np.ndarray],
        mode: str,
        interp_data: str,
        interp_value_shape: Union[Tuple[int], List[int]],
        scaling_func: Optional[Callable] = None,
        cut: Tuple[Optional[Union[float, int]], Optional[Union[float, int]]] = (
            None,
            None,
        ),
        columns: Optional[Union[slice, List[int], np.ndarray]] = None,
        density_power: int = 0,
    ) -> Tuple[np.ndarray, bool]:
        """
        Interpolate from pre-computed Cloudy table.

        The table values are interpolated linearly along each of density,
        temperature, metallicity and redshift (multilinear interpolation).  The
        coordinate is log10 for quantities whose tabulated range exceeds 1 dex.
        A redshift within REDSHIFT_MATCH_TOL of a tabulated one is not
        interpolated: only the entries at that redshift are used.  Requests
        outside the table take the value at its edge, with a warning.

        Parameters
        ----------
        nH : float, optional
            Hydrogen number density
            (all hydrogen both neutral and ionized.
            The default is 1.2e-4.
        temperature : float, optional
            Plasma temperature.
            The default is 2.7e6.
        metallicity : float, optional
            Plasma metallicity with respect to solar.
            The default is 0.5.
        redshift : float, optional
            Cosmological redshift of the universe.
            The default is 0.2.
        mode : str, optional
            ionization condition
            either CIE (collisional) or PIE (photo).
            The default is 'PIE'.
        interp_data : str
            data location within HDF5 file
        scaling_func : callable function, optional
            coordinate in which density, temperature and
            metallicity are interpolated.
            The default (None) is log10 where the table
            spans more than 1 dex, and linear otherwise.
            Redshift is always linear, as it starts at 0.
        cut : upper and lower bound on  data
            The default is (None, None)
        columns : slice, list, np.ndarray, optional
            Subset of the table's value columns (e.g. the ions of a single
            element) to interpolate.  ``None`` (the default) interpolates every
            column.  Restricting the columns cuts both the peak memory and the
            gather cost of the 16-corner interpolation proportionally, which
            matters a great deal for the ionization table's 495 species.
        density_power : int, optional
            Interpolate the table values divided by nH**density_power, and
            multiply the result by the requested nH**density_power.  Use it for
            values that vary steeply with density, e.g. 2 for emissivities.
            The default is 0.

        Returns
        -------
        (interp_value, if_multiple_output) : (np.ndarray, bool)
            The interpolated result.  Its trailing axis spans the selected
            columns only when ``columns`` is given.
        """

        self._array_argument, self._dummy_array = self._process_arguments_flags(nH, temperature, metallicity, redshift)
        self._input_shape, self.argument_collection = self._prepare_arguments(nH, temperature, metallicity, redshift, self._array_argument, self._dummy_array)

        _array_argument = self._array_argument
        _dummy_array = self._dummy_array
        _input_shape = self._input_shape
        argument_collection = self.argument_collection

        if not (mode == "PIE" or mode == "CIE"):
            raise ValueError("Problem! Invalid mode: %s." % mode)

        batch_ids = self._find_all_batches(nH, temperature, metallicity, redshift)
        # Download files on demand if absent locally
        if should_check_or_download_data():
            self._check_and_download(specific_file_ids=batch_ids)

        # ── Grid dimensions (plain CPU numpy) ────────────────────────────────
        N_nH = self.nH_data.shape[0]
        N_T = self.T_data.shape[0]
        N_Z = self.Z_data.shape[0]
        N_red = self.red_data.shape[0]

        # ── Determine N_ions from a sample batch file ─────────────────────────
        _sample_id = next(iter(sorted(batch_ids)))
        with h5py.File(self._get_file_path(_sample_id), "r") as _h:
            N_ions_all = _h[interp_data].shape[1]

        if columns is None:
            col_index = None
            N_ions = N_ions_all
        else:
            col_index = _numpy.arange(N_ions_all)[columns] if isinstance(columns, slice) else _numpy.asarray(columns, dtype=_numpy.int64).ravel()
            if col_index.size == 0:
                raise ValueError("Problem! Empty column selection requested.")
            if col_index.min() < 0 or col_index.max() >= N_ions_all:
                raise ValueError(f"Problem! Column selection out of range for a table with {N_ions_all} columns.")
            N_ions = int(col_index.size)

        # ── Load only the needed HDF5 batches into a compact CPU array ────────
        #
        # self.total_size = N_nH * N_T * N_Z * N_red can be ~1M rows × 465 ions
        # = 3.9 GB — far too large to allocate in full.  We only ever need the
        # few batches that cover the corners of the requested cells.
        #
        # Strategy:
        #   1. Build a compact table_cpu containing only rows from batch_ids.
        #   2. Build a remap_cpu[global_counter] → compact_row index array
        #      (size = total_size; for ionization: 1M × int64 = 8 MB — fine).
        #   3. Use remap[flat_idx] to index into the compact table on GPU.
        #
        # Row r of batch b holds the grid point with counter b * batch_size + r.
        #
        total_grid = N_nH * N_T * N_Z * N_red  # == self.total_size

        # The batch set is fixed by the *table grid* the query lands in, not by
        # the individual cells, so a domain swept in chunks (or several ions of
        # the same snapshot) asks for exactly the same compact table over and
        # over.  Rebuilding it meant re-reading the HDF5 batches and re-staging
        # them onto the GPU on every call; cache the most recent build instead.
        cache_key = (
            interp_data,
            tuple(sorted(batch_ids)),
            cut,
            None if col_index is None else col_index.tobytes(),
        )
        cached = getattr(self, "_interp_table_cache", None)
        if cached is not None and cached[0] == cache_key:
            remap, table = cached[1], cached[2]
        else:
            # Drop the previous table before building the next one so the two
            # never occupy GPU memory simultaneously.
            self._interp_table_cache = None

            remap_cpu = _numpy.full(total_grid, -1, dtype=_numpy.int64)
            compact_rows = 0
            for batch_id in sorted(batch_ids):
                start = batch_id * self.batch_size
                bs = min(self.batch_size, total_grid - start)
                if bs <= 0:
                    continue
                remap_cpu[start : start + bs] = _numpy.arange(compact_rows, compact_rows + bs, dtype=_numpy.int64)
                compact_rows += bs

            table_cpu = _numpy.zeros((compact_rows, N_ions), dtype=_numpy.float64)
            for batch_id in sorted(batch_ids):
                start = batch_id * self.batch_size
                bs = min(self.batch_size, total_grid - start)
                if bs <= 0:
                    continue
                compact_start = int(remap_cpu[start])
                with h5py.File(self._get_file_path(batch_id), "r") as hdf:
                    raw = _numpy.asarray(hdf[interp_data][:bs], dtype=_numpy.float64)
                if col_index is not None:
                    raw = raw[:, col_index]
                table_cpu[compact_start : compact_start + bs] = raw

            # Apply value bounds on CPU before GPU transfer
            if cut[0] is not None:
                _numpy.clip(table_cpu, a_min=cut[0], a_max=None, out=table_cpu)
            if cut[1] is not None:
                _numpy.clip(table_cpu, a_min=None, a_max=cut[1], out=table_cpu)

            # ── Transfer compact table + remap to GPU (no-op when RUN_ON_GPU=0) ──
            remap = np.asarray(remap_cpu)  # (total_grid,) int64 index map
            table = np.asarray(table_cpu)  # (compact_rows, N_ions)
            self._interp_table_cache = (cache_key, remap, table)

        # ── Build flat (N_cells,) input vectors on GPU ────────────────────────
        N_cells = math.prod(_input_shape)

        def _expand(coll, is_arr, is_dummy):
            # argument_collection entries are already flattened (N_cells,) arrays
            # when is_arr=True and is_dummy=False; otherwise length-1.
            if is_arr and not is_dummy:
                return coll
            return np.full((N_cells,), float(coll[0]))

        nH_v = _expand(argument_collection[0], _array_argument[0], _dummy_array[0])
        T_v = _expand(argument_collection[1], _array_argument[1], _dummy_array[1])
        Z_v = _expand(argument_collection[2], _array_argument[2], _dummy_array[2])
        red_v = _expand(argument_collection[3], _array_argument[3], _dummy_array[3])

        self._warn_outside_table(argument_collection)

        # ── Position of every cell between its two neighbouring grid values ────
        def _locate(grid_cpu, values, scale):
            # The two neighbouring grid indices and the fractional distance from
            # the lower one. Clipping gives requests outside the table the value
            # at its edge.
            if len(grid_cpu) == 1:
                # Nothing to interpolate: both neighbours are the only entry
                only = np.zeros(values.shape, dtype=np.int64)
                return (only, only), np.zeros(values.shape)
            grid_cpu = _numpy.asarray(grid_cpu, dtype=_numpy.float64)
            grid = np.asarray(grid_cpu)
            values = np.clip(values, float(grid_cpu[0]), float(grid_cpu[-1]))
            lower = np.clip(np.searchsorted(grid, values, side="right") - 1, 0, grid_cpu.shape[0] - 2).astype(np.int64)
            if scale is not None:
                grid, values = scale(grid), scale(values)
            return (lower, lower + 1), (values - grid[lower]) / (grid[lower + 1] - grid[lower])

        def _scale(grid_cpu):
            if scaling_func is not None:
                return scaling_func
            return np.log10 if _spans_a_decade(grid_cpu) else None

        i_f, x_nH = _locate(self.nH_data, nH_v, _scale(self.nH_data))
        j_f, x_T = _locate(self.T_data, T_v, _scale(self.T_data))
        k_f, x_Z = _locate(self.Z_data, Z_v, _scale(self.Z_data))
        m_f, x_red = _locate(self.red_data, red_v, None)

        # ── Cells whose redshift is tabulated read only that table entry ───────
        _red_cpu = argument_collection[3].get() if hasattr(argument_collection[3], "get") else _numpy.asarray(argument_collection[3])
        _nearest, _matched = self._match_redshift(_numpy.asarray(_red_cpu, dtype=float))
        # Length N_cells for per-cell redshifts, else 1 and broadcast
        m_nearest, m_matched = np.asarray(_nearest), np.asarray(_matched)
        x_red = np.where(m_matched, 0.0, x_red)

        # ── Multilinear sum over the corners, all N_cells simultaneously ───────
        stride_T = N_nH
        stride_Z = N_nH * N_T
        stride_red = N_nH * N_T * N_Z

        nH_grid = np.asarray(self.nH_data, dtype=np.float64)
        nH_inside = np.clip(nH_v, float(self.nH_data[0]), float(self.nH_data[-1]))

        result = np.zeros((N_cells, N_ions), dtype=np.float64)
        # Without any redshift to interpolate the 8 corners at that redshift suffice
        for di, dj, dk, dm in product(range(2), range(2), range(2), range(1 if bool(_matched.all()) else 2)):
            # For a matched cell both redshift corners are the matched entry
            mc = np.where(m_matched, m_nearest, m_f[dm])
            # Flat table index for each cell's corner → remap to compact table
            flat_idx = mc * stride_red + k_f[dk] * stride_Z + j_f[dj] * stride_T + i_f[di]  # (N_cells,)
            weight = (x_nH if di else 1.0 - x_nH) * (x_T if dj else 1.0 - x_T) * (x_Z if dk else 1.0 - x_Z) * (x_red if dm else 1.0 - x_red)
            if density_power != 0:
                weight = weight * (nH_inside / nH_grid[i_f[di]]) ** density_power
            result += weight[:, None] * table[remap[flat_idx]]  # GPU gather → (N_cells, N_ions)

        # ── Return ────────────────────────────────────────────────────────────
        if sum(_dummy_array) == 4 or sum(_array_argument) == 0:
            return (result[0], False)
        else:
            _tmp = result.reshape((*_input_shape, N_ions))
            return (_tmp, True)

    def _determine_multiple(
        self: "DataSift",
        nH: Union[int, float, list, np.ndarray],
        temperature: Union[int, float, list, np.ndarray],
        metallicity: Union[int, float, list, np.ndarray],
        redshift: Union[int, float, list, np.ndarray],
        mode: str,
    ) -> bool:
        """
        Interpolate from pre-computed Cloudy table.

        Parameters
        ----------
        nH : float, optional
            Hydrogen number density
            (all hydrogen both neutral and ionized.
            The default is 1.2e-4.
        temperature : float, optional
            Plasma temperature.
            The default is 2.7e6.
        metallicity : float, optional
            Plasma metallicity with respect to solar.
            The default is 0.5.
        redshift : float, optional
            Cosmological redshift of the universe.
            The default is 0.2.
        mode : str, optional
            ionization condition
            either CIE (collisional) or PIE (photo).
            The default is 'PIE'.
        interp_data : str
            data location within HDF5 file
        scaling_func : callable function, optional
            function space in which intrepolation is
            carried out.
            The default is linear. log10 is another popular choice.
        cut : upper and lower bound on  data
            The default is (None, None)

        Returns
        -------
        _multiple_output) : bool
            If multiple input is passed.
        """
        _is_multiple = (isinstance(nH, list) or isinstance(nH, np.ndarray)) and np.array(nH).flatten().shape[0] > 1
        _is_multiple = _is_multiple or (isinstance(temperature, list) or isinstance(temperature, np.ndarray)) and np.array(temperature).flatten().shape[0] > 1
        _is_multiple = _is_multiple or (isinstance(metallicity, list) or isinstance(metallicity, np.ndarray)) and np.array(metallicity).flatten().shape[0] > 1
        _is_multiple = _is_multiple or (isinstance(redshift, list) or isinstance(redshift, np.ndarray)) and np.array(redshift).flatten().shape[0] > 1

        return _is_multiple

"""Created on Wed Nov 30 12:06:18 2022.

@author: alankar
"""

# Built-in imports
from pathlib import Path
from typing import Optional, Union
import os

# Third party imports
import h5py
from .compat import np

# Local package imports
from .constants import mH, mp, X_solar, Y_solar, Z_solar, Xp, Yp, Zp
from .datasift import DataSift
from .utils import LOCAL_DATA_PATH, AtmElement, parse_atomic_ion_no, should_check_or_download_data
from .data_dir import set_base_dir
from .download_database import download_ionization_data

DEFAULT_BASE_DIR = LOCAL_DATA_PATH / "ionization"
FILE_NAME_TEMPLATE = "ionization.b_{:06d}.h5"
DOWNLOAD_IN_INIT = (Path(os.path.basename(FILE_NAME_TEMPLATE.format(0))), 0)


class Ionization(DataSift):
    def __init__(
        self: "Ionization",
        base_dir: Optional[Path] = DEFAULT_BASE_DIR,
    ):
        """
        Prepares the location to read data for generating ionization calculations.

        Returns
        -------
        None.

        """
        self._check_and_download = download_ionization_data
        self.file_name_template = FILE_NAME_TEMPLATE
        self.base_dir = base_dir

    @property
    def base_dir(self):
        return self._base_dir

    @base_dir.setter
    def base_dir(
        self,
        base_dir: Optional[Path] = None,
    ):
        self._base_dir = set_base_dir(DEFAULT_BASE_DIR, base_dir)

        if should_check_or_download_data():
            self._check_and_download(initialize=True)
        with h5py.File(self._base_dir / DOWNLOAD_IN_INIT[0], "r") as data:
            super().__init__(self, data)

    def _get_file_path(self: "Ionization", batch_id: int) -> Path:
        return self.base_dir / self.file_name_template.format(batch_id)

    def _interpolate_ion_frac_all(
        self: "Ionization",
        nH: Union[int, float] = 1.2e-4,
        temperature: Union[int, float] = 2.7e6,
        metallicity: Union[int, float] = 0.5,
        redshift: Union[int, float] = 0.2,
        mode: str = "PIE",
        columns: Optional[Union[slice, list, np.ndarray]] = None,
    ) -> np.ndarray:
        """
        Interpolates the ionization fraction of the plasma
        from pre-computed Cloudy models of ion networks.
        This fraction is with respect to the total number density
        of element to which the ion belongs to in the plasma.
        To get number fraction of the species, one must need to
        multiply with the abundance fraction of the element.
        Solar values are provided in a table in this repo.
        Other metallicities with respect to Solar can be simply scaled.
        This function calculates the ionization fraction of all species.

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
        columns : slice, list, np.ndarray, optional
            Subset of the 495 species columns to interpolate, in table order.
            ``None`` (the default) interpolates them all.  Callers that only
            need one element's ions should pass its column range: the
            interpolation cost and its peak memory both scale with the number
            of columns.

        Returns
        -------
        float
            ionization fraction
            of the requested ion species
            of the requested element.
            The value is in log10.

        """
        ion_count = 0
        for i in range(30):  # Till Zn
            for j in range(i + 2):
                ion_count += 1

        # element = 1: H, 2: He, 3: Li, ... 30: Zn
        # ion = 1 : neutral, 2: +, 3: ++ .... (element+1): (++++... element times)

        fracIon, self._is_multiple = super()._interpolate(
            nH,
            temperature,
            metallicity,
            redshift,
            mode,
            f"output/fracIon/{mode}",
            (ion_count,),
            None,
            (None, None),
            columns,
        )
        return fracIon

    def interpolate_ion_frac(
        self: "Ionization",
        nH: Union[int, float] = 1.2e-4,
        temperature: Union[int, float] = 2.7e6,
        metallicity: Union[int, float] = 0.5,
        redshift: Union[int, float] = 0.2,
        element: Union[int, AtmElement, str] = AtmElement.Helium,
        ion: Optional[int] = None,
        mode: str = "PIE",
        all_ions: bool = False,
    ) -> np.ndarray:
        """
        Interpolates the ionization fraction of the plasma
        from pre-computed Cloudy models of ion networks.
        This fraction is with respect to the total number density
        of element to which the ion belongs to in the plasma.
        To get number fraction of the species, one must need to
        multiply with the abundance fraction of the element.
        Solar values are provided in a table in this repo.
        Other metallicities with respect to Solar can be simply scaled.

        Parameters
        ----------
        nH : float, list, np.ndarray, optional
            Hydrogen number density
            (all hydrogen both neutral and ionized.
            The default is 1.2e-4.
        temperature : float, list, np.ndarray, optional
            Plasma temperature.
            The default is 2.7e6.
        metallicity : float, list, np.ndarray, optional
            Plasma metallicity with respect to solar.
            The default is 0.5.
        redshift : float, list, np.ndarray, optional
            Cosmological redshift of the universe.
            The default is 0.2.
        element : int, optional
            Atomic number of the element. The default is 2.
        ion : int, optional
            Ionization species of the element.
            Must between 1 and element+1.
            The default is None.
            1:neutral, 2:+, 3:++, ...
        mode : str, optional
            ionization condition
            either CIE (collisional) or PIE (photo).
            The default is 'PIE'.
        all_ions: bool, optional
            Output the ionization state of all ions
            The default is False

        Returns
        -------
        float
            ionization fraction
            of the requested ion species
            of the requested element.
            The value is in log10.

        """

        # Coerce array inputs to the correct backend type (CuPy when RUN_ON_GPU=1);
        # plain NumPy arrays would otherwise be mistaken for scalars.
        nH, temperature, metallicity, redshift = (
            np.asarray(value) if hasattr(value, "__len__") or hasattr(value, "shape") else value for value in (nH, temperature, metallicity, redshift)
        )

        _is_multiple = self._determine_multiple(nH, temperature, metallicity, redshift, mode)

        if all_ions:
            fracIon = self._interpolate_ion_frac_all(nH, temperature, metallicity, redshift, mode)
            if _is_multiple:
                return fracIon.flatten().reshape((*self._input_shape, fracIon.shape[-1]))
            else:
                return fracIon.flatten()

        _element, _ion = parse_atomic_ion_no(element, ion)

        # _element = 1: H, 2: He, 3: Li, ... 30: Zn
        # _ion = 1 : neutral, 2: +, 3: ++ .... (_element+1): (++++... _element times)
        if _ion is not None:
            if _ion < 0 or _ion > _element + 1:
                raise ValueError(f"Problem! Invalid ion {_ion} for element {_element}.")
        if _element < 0 or _element > 30:
            raise ValueError(f"Problem! Invalid element {_element}.")

        # Select only the ions for the requested _element
        slice_start = int((_element - 1) * (_element + 2) / 2)
        slice_stop = int(_element * (_element + 3) / 2)

        # Interpolate only this element's columns instead of all 495 species and
        # discarding the rest afterwards.  For a single element that is a 16x to
        # 250x reduction in both the interpolation work and the peak (GPU)
        # memory of the 16-corner gather, which is what made whole-box ion maps
        # run out of memory.
        element_columns = slice(slice_start, slice_stop)

        if _is_multiple:
            fracIon = self._interpolate_ion_frac_all(nH, temperature, metallicity, redshift, mode, columns=element_columns)
            if _ion is not None:
                slices = [slice(None)] * (fracIon.ndim - 1)
                # Array starts from 0 but ion from 1
                slices.append(slice(_ion - 1, _ion))  # slice to select a particular ion
                return fracIon[tuple(slices)].flatten().reshape(self._input_shape)  # This is in log10
            else:
                return fracIon.flatten().reshape((*self._input_shape, _element + 1))
        else:
            fracIon = self._interpolate_ion_frac_all(nH, temperature, metallicity, redshift, mode, columns=element_columns).flatten()
            # Array starts from 0 but _ion from 1
            return fracIon[_ion - 1] if _ion is not None else fracIon  # This is in log10

    def interpolate_num_dens(
        self: "Ionization",
        nH: Union[int, float] = 1.2e-4,
        temperature: Union[int, float] = 2.7e6,
        metallicity: Union[int, float] = 0.5,
        redshift: Union[int, float] = 0.2,
        mode: str = "PIE",
        part_type: Optional[str] = None,
        element: Optional[Union[int, AtmElement, str]] = None,
        ion: Optional[int] = None,
    ) -> float:
        """
        Interpolates the number density of different species
        or the total number density of the plasma
        from pre-computed Cloudy models of ion networks.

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
        part_type : str, optional
            The type of the particle requested.
            Currently available options: all, electron, ion, neutral
            The default is 'electron'.
        element : int, optional
            Atomic number of the element. The default is 2.
        ion : int, optional
            Ionization species of the element.
            Must between 1 and element+1.
            The default is 1.
            1:neutral, 2:+, 3:++, ...

        Returns
        -------
        float
            number density of the requested species.

        """
        abn_file = LOCAL_DATA_PATH / "solar_GASS10.abn"
        with abn_file.open() as file:
            abn = np.array([float(element.split()[-1]) for element in file.readlines()[2:32]])  # Till Zinc
        # element = 1: H, 2: He, 3: Li, ... 30: Zn
        # ion = 1 : neutral, 2: +, 3: ++ .... (element+1): (++++... element times)

        # Coerce array inputs to the correct backend type (CuPy when RUN_ON_GPU=1).
        # Plain NumPy arrays can arrive from MPI broadcast on non-root ranks; without
        # this conversion isinstance(x, cp.ndarray) returns False (breaking the
        # scalar-vs-array detection logic) and downstream ufuncs/interpolation can fail
        # because CuPy cannot operate on mixed cupy/numpy inputs.
        if hasattr(nH, "__len__") or hasattr(nH, "shape"):
            nH = np.asarray(nH)
        if hasattr(temperature, "__len__") or hasattr(temperature, "shape"):
            temperature = np.asarray(temperature)
        if hasattr(metallicity, "__len__") or hasattr(metallicity, "shape"):
            metallicity = np.asarray(metallicity)
        if hasattr(redshift, "__len__") or hasattr(redshift, "shape"):
            redshift = np.asarray(redshift)

        _is_multiple = self._determine_multiple(nH, temperature, metallicity, redshift, mode)

        # Only the aggregate part_type queries below sum over every species, so
        # only they need the full 495-column table.  A request for a specific
        # element/ion is served by interpolate_ion_frac at the bottom of this
        # method, which now interpolates just that element's columns.  Building
        # the full table here as well doubled the runtime of every single-ion
        # call and was the allocation that ran the GPU out of memory.
        if element is None and part_type in ("all", "electron", "neutral", "ion"):
            fracIon = np.power(10.0, self._interpolate_ion_frac_all(nH, temperature, metallicity, redshift, mode))
            slices = [slice(None)] * (fracIon.ndim - 1)

        if part_type == "all" and element is None:
            ndens = 0
            ion_count = 0
            for element in range(30):
                for ion in range(element + 2):
                    slices.append(slice(ion_count, ion_count + 1))
                    _ion_fraction = fracIon[tuple(slices)].flatten().reshape(self._input_shape) if _is_multiple else fracIon.flatten()[ion_count]
                    slices = slices[:-1]
                    if element + 1 == 1:  # H
                        ndens += (ion + 1) * (Xp(metallicity) / X_solar) * abn[element] * _ion_fraction * nH
                    elif element + 1 == 2:  # He
                        ndens += (ion + 1) * (Yp(metallicity) / Y_solar) * abn[element] * _ion_fraction * nH
                    else:
                        ndens += (ion + 1) * (Zp(metallicity) / Z_solar) * abn[element] * _ion_fraction * nH
                    ion_count += 1
            return ndens

        elif part_type == "electron" and element is None:
            ne = 0
            ion_count = 0
            for element in range(30):
                for ion in range(element + 2):
                    slices.append(slice(ion_count, ion_count + 1))
                    _ion_fraction = fracIon[tuple(slices)].flatten().reshape(self._input_shape) if _is_multiple else fracIon.flatten()[ion_count]
                    slices = slices[:-1]
                    if element + 1 == 1:  # H
                        ne += ion * (Xp(metallicity) / X_solar) * nH * abn[element] * _ion_fraction
                    elif element + 1 == 2:  # He
                        ne += ion * (Yp(metallicity) / Y_solar) * nH * abn[element] * _ion_fraction
                    else:
                        ne += ion * (Zp(metallicity) / Z_solar) * nH * abn[element] * _ion_fraction
                    ion_count += 1
            return ne

        elif part_type == "neutral" and element is None:
            n_neutral = 0
            ion_count = 0
            for element in range(30):
                for ion in range(element + 2):
                    slices.append(slice(ion_count, ion_count + 1))
                    _ion_fraction = fracIon[tuple(slices)].flatten().reshape(self._input_shape) if _is_multiple else fracIon.flatten()[ion_count]
                    slices = slices[:-1]
                    if ion == 0:
                        if element + 1 == 1:  # H
                            n_neutral += (Xp(metallicity) / X_solar) * nH * abn[element] * _ion_fraction
                        elif element + 1 == 2:  # He
                            n_neutral += (Yp(metallicity) / Y_solar) * nH * abn[element] * _ion_fraction
                        else:
                            n_neutral += (Zp(metallicity) / Z_solar) * nH * abn[element] * _ion_fraction
                    ion_count += 1
            return n_neutral

        elif part_type == "ion" and element is None:
            nion = 0
            ion_count = 0
            for element in range(30):
                ion_count += 1  # neglects the neutral species
                for ion in range(1, element + 2):
                    slices.append(slice(ion_count, ion_count + 1))
                    _ion_fraction = fracIon[tuple(slices)].flatten().reshape(self._input_shape) if _is_multiple else fracIon.flatten()[ion_count]
                    slices = slices[:-1]
                    if element + 1 == 1:  # H
                        nion += (Xp(metallicity) / X_solar) * nH * abn[element] * _ion_fraction
                    elif element + 1 == 2:  # He
                        nion += (Yp(metallicity) / Y_solar) * nH * abn[element] * _ion_fraction
                    else:
                        nion += (Zp(metallicity) / Z_solar) * nH * abn[element] * _ion_fraction
                    ion_count += 1
            return nion

        elif element is None and part_type is None:
            raise ValueError(f"Invalid part_type: {part_type} and invalid element: {element}.")
        elif element is not None and part_type is not None:
            raise ValueError(f"Both part_type: {part_type} and element: {element} cannot be specified simultaneously.")
        else:
            _element, _ion = parse_atomic_ion_no(element, ion)
            fIon = np.power(10.0, self.interpolate_ion_frac(nH, temperature, metallicity, redshift, _element, _ion, mode))
            abundance = abn[_element - 1]
            # Only metals scale with metallicity; H and He as in the sums above
            if _element == 1:
                scaling = Xp(metallicity) / X_solar
            elif _element == 2:
                scaling = Yp(metallicity) / Y_solar
            else:
                scaling = Zp(metallicity) / Z_solar
            nIon = abundance * scaling * fIon * nH
            return nIon

    def interpolate_mu(
        self: "Ionization",
        nH: Union[int, float] = 1.2e-4,
        temperature: Union[int, float] = 2.7e6,
        metallicity: Union[int, float] = 0.5,
        redshift: Union[int, float] = 0.2,
        mode: str = "PIE",
        part_type: str = "all",
    ) -> float:
        """
        Interpolates the mean particle mass of the plasma
        from pre-computed Cloudy models of ion networks.
        This mean particle mass changes as the ionization
        of the palsma changes the number of free electrons
        in the plasma.
        Greater the ionization, hence the number of free electrons,
        lower the mean particle mass.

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
        part_type : str, optional
            The type of the particle requested.
            Currently available options: all, electron, ion, neutral
            The default is 'all'.

        Returns
        -------
        float
            mean particle mass of the plasma.

        """
        ndens = self.interpolate_num_dens(nH, temperature, metallicity, redshift, mode, part_type)
        return (nH / ndens) * (mH / mp) / float(Xp(metallicity))

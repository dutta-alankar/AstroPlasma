# -*- coding: utf-8 -*-
"""
Created on Sat Dec  9 19:50:11 2023

@author: alankar
"""


def test_ion_frac():
    # Import AstroPlasma Ionization module
    from astro_plasma import Ionization
    from astro_plasma.core.utils import AtmElement  # for element naming using symbols (optional)
    import numpy as np

    fIon = Ionization.interpolate_ion_frac

    nH = 1.2e-04  # Hydrogen number density in cm^-3
    temperature = 4.2e05  # Temperature of the plasma in kelvin
    metallicity = 0.99  # Metallicity of plasma with respect to solar
    redshift = 0.001  # Cosmological redshift
    mode = "CIE"

    # Lets get the ionization of OVI
    element = AtmElement.Oxygen
    ion = 6
    fOVI = fIon(
        nH=nH,
        temperature=temperature,
        metallicity=metallicity,
        redshift=redshift,
        element=element,
        ion=ion,
        mode=mode,
    )  # This value is in log10
    fOVI = np.power(10.0, fOVI)
    fOVI_expected = 0.08880269642054947
    assert np.isclose(fOVI, fOVI_expected)


def test_num_dens():
    # Import AstroPlasma Ionization module
    from astro_plasma import Ionization
    import numpy as np

    num_dens = Ionization.interpolate_num_dens

    nH = 1.2e-04  # Hydrogen number density in cm^-3
    temperature = 4.2e05  # Temperature of the plasma in kelvin
    metallicity = 0.99  # Metallicity of plasma with respect to solar
    redshift = 0.001  # Cosmological redshift
    mode = "CIE"

    ne = num_dens(
        nH=nH,
        temperature=[temperature],
        metallicity=metallicity,
        redshift=redshift,
        mode=mode,
        part_type="electron",
    )
    assert np.array(ne).ndim == 0
    ne_expected = 0.00014109273635504364
    assert np.isclose(ne, ne_expected, atol=0.0)

    n = num_dens(
        nH=nH,
        temperature=temperature,
        metallicity=metallicity,
        redshift=redshift,
        mode=mode,
        part_type="all",
    )
    n_expected = 0.0002714494724008499
    assert np.isclose(n, n_expected, atol=0.0)

    ni = num_dens(
        nH=nH,
        temperature=temperature,
        metallicity=metallicity,
        redshift=redshift,
        mode=mode,
        part_type="ion",
    )
    ni_expected = 0.0001303566275059837
    assert np.isclose(ni, ni_expected, atol=0.0)

    nn = num_dens(
        nH=nH,
        temperature=temperature,
        metallicity=metallicity,
        redshift=redshift,
        mode=mode,
        part_type="neutral",
    )
    nn_expected = 1.0853982266079241e-10
    assert np.isclose(nn, nn_expected, atol=0.0)

    nHI = num_dens(
        nH=nH,
        temperature=temperature,
        metallicity=metallicity,
        redshift=redshift,
        mode=mode,
        element="HI",
    )
    nHI_expected = 1.0834098868286872e-10
    assert np.isclose(nHI, nHI_expected, atol=0.0)


def test_mu():
    # Import AstroPlasma Ionization module
    from astro_plasma import Ionization
    import numpy as np

    mean_mass = Ionization.interpolate_mu

    nH = 1.2e-04  # Hydrogen number density in cm^-3
    temperature = 4.2e05  # Temperature of the plasma in kelvin
    metallicity = 0.99  # Metallicity of plasma with respect to solar
    redshift = 0.001  # Cosmological redshift
    mode = "CIE"

    mu = mean_mass(
        nH=nH,
        temperature=temperature,
        metallicity=metallicity,
        redshift=redshift,
        mode=mode,
        part_type="all",
    )
    mu_expected = 0.6181704480889985
    assert np.isclose(mu, mu_expected)

    mu_e = mean_mass(
        nH=nH,
        temperature=temperature,
        metallicity=metallicity,
        redshift=redshift,
        mode=mode,
        part_type="electron",
    )
    mu_e_expected = 1.189303193931267
    assert np.isclose(mu_e, mu_e_expected)

    mu_i = mean_mass(
        nH=nH,
        temperature=temperature,
        metallicity=metallicity,
        redshift=redshift,
        mode=mode,
        part_type="ion",
    )
    mu_i_expected = 1.2872536302755537
    assert np.isclose(mu_i, mu_i_expected)


def test_spectrum():
    # Import AstroPlasma EmissionSpectrum module
    from astro_plasma import EmissionSpectrum
    import numpy as np

    gen_spectrum = EmissionSpectrum.interpolate_spectrum

    nH = 1.2e-04  # Hydrogen number density in cm^-3
    temperature = 4.2e05  # Temperature of the plasma in kelvin
    metallicity = 0.99  # Metallicity of plasma with respect to solar
    redshift = 0.001  # Cosmological redshift
    mode = "CIE"

    # Generate spectrum
    spectrum = gen_spectrum(nH=nH, temperature=temperature, metallicity=metallicity, redshift=redshift, mode=mode)

    spectrum_expected = np.loadtxt("tests/sample_spectrum.txt")
    assert np.allclose(spectrum, spectrum_expected, rtol=1.0e-06, atol=0.0)

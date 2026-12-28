![image](https://raw.githubusercontent.com/dutta-alankar/AstroPlasma/main/misc/assets/logo.png)

<img src="https://raw.githubusercontent.com/dutta-alankar/AstroPlasma/main/misc/assets/animation.gif"  width="25%" height="20%">

> A *Cloudy* database with functions to quickly interpolate the physical state of astrophysical plasma without detailed plasma modeling

Running Cloudy models on the fly, especially when there are a lot of models to run with different parameters, can become extremely expensive. `AstroPlasma` aims to provide a workaround using a library of pre-computed cloudy models to generate most of the common plasma properties for a large range of parameter space by interpolation. Owing to a simple and easy-to-use interface, `AstroPlasma` also provides an abstraction layer enabling the user to get the plasma properties without worrying much about the details of plasma modeling. We find this extremely useful while building models and predicting observables like column densities in different kinds of astrophysical systems.

[![GitHub](https://img.shields.io/badge/github-%23121011.svg?style=for-the-badge&logo=github&logoColor=white)](https://github.com/dutta-alankar/AstroPlasma)

[![PyPI](https://img.shields.io/badge/requires-Python%20≥%203.11-blue?logo=python&logoColor=white)](https://www.python.org/downloads/release/python-311/)

![](https://github.com/dutta-alankar/AstroPlasma/actions/workflows/AstroPlasma.yml/badge.svg?branch=main)

![GitHub repo size](https://img.shields.io/github/repo-size/dutta-alankar/AstroPlasma) |
![GitHub repo file count](https://img.shields.io/github/directory-file-count/dutta-alankar/AstroPlasma) |
![Lines of code](https://raw.githubusercontent.com/dutta-alankar/AstroPlasma/badges/lines_of_code.svg)

![GitHub last commit (branch)](https://img.shields.io/github/last-commit/dutta-alankar/AstroPlasma/main) |
![GitHub commit activity](https://img.shields.io/github/commit-activity/m/dutta-alankar/AstroPlasma)

<!--- Tests and style --->
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black) |
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/charliermarsh/ruff/main/assets/badge/v1.json)](https://github.com/charliermarsh/ruff) |

[![pre-commit.ci status](https://results.pre-commit.ci/badge/github/dutta-alankar/AstroPlasma/main.svg)](https://results.pre-commit.ci/latest/github/dutta-alankar/AstroPlasma/main)

[![Project Status: Active – The project has reached a stable, usable state and is being actively developed.](https://www.repostatus.org/badges/latest/active.svg)](https://www.repostatus.org/#active)

![GitHub](https://img.shields.io/github/license/dutta-alankar/AstroPlasma)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/dutta-alankar/AstroPlasma/main/misc/assets/oxygen_fractions_dark.png">
  <img alt="Ionization fractions of OV to OVIII against temperature, from Cloudy and AstroPlasma" src="https://raw.githubusercontent.com/dutta-alankar/AstroPlasma/main/misc/assets/oxygen_fractions_light.png">
</picture>

Oxygen ionization fractions in collisional equilibrium. `AstroPlasma` agrees with the table printed by `Cloudy` within 0.04 dex for all ions with a fraction above 1%.

## Install
This is just a one-time process. `AstroPlasma` has been tested with `Python 3.11`

### Install from PyPI
For simply using `AstroPlasma`, install the published package:
```bash
pip install astro-plasma
```
Or, with `uv`:
```bash
uv pip install astro-plasma
```
To additionally pull in the optional GPU support (`CuPy`, see the `RUN_ON_GPU` section below):
```bash
pip install "astro-plasma[gpu]"
```
> **Note**: The package ships only the code and two small lookup tables. The `Cloudy` database itself is **not** bundled — it is several GB and is downloaded on demand the first time it is needed, or up front with `download_all()` as described in [Download the database](#download-the-database).

Install from source instead if you intend to modify `AstroPlasma` or run the `Cloudy` scripts.

### Get the AstroPlasma code:
```
git clone https://github.com/dutta-alankar/AstroPlasma.git
```

### Setting up dependencies
Change to the code directory
```
cd AstroPlasma
```

#### Install `uv`
`AstroPlasma` uses [`uv`](https://docs.astral.sh/uv/) for environment and package management. Install it with:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```
Or via pip:
```bash
pip install uv
```

#### Prepare Python virtual environment
Create a virtual environment (named `.venv`) and install AstroPlasma in editable mode:
```bash
uv venv .venv
source .venv/bin/activate
```
Now install AstroPlasma using
```bash
uv pip install --editable .
```
If you want to enable the optional gpu support use
```bash
uv pip install --editable .[gpu]
```

#### Install the dependencies:
For user,
```bash
uv pip install -r requirements/requirements.txt
```
For user with GPU,
```bash
uv pip install -r requirements/requirements-gpu.txt
```
For developer,
```bash
uv pip install -r requirements/requirements-dev.txt
```
For running `Cloudy` scripts,
```bash
uv pip install -r requirements/requirements-all.txt
```
> **Note**:  `Python.h` from the `python3.11-dev` package must be available for installing `mpi4py` dependency required by the `Cloudy` scripts.

At any point later, in order to use AstroPlasma, just activate this virtual environment:
```bash
source .venv/bin/activate
```

### Download the database
Once `AstroPlasma` and its dependencies are set up, the simplest way to get the entire database locally is to run the following script in Python with the virtual environment activated. Before running the following script, the environment variable `export PARALLEL_DOWNLOAD_JOBS=8` needs to be set. Here, one can replace `8` with any number that sets how many files in the database will be downloaded from the web simultaneously.
```python
from astro_plasma import download_all
download_all()
```
Alternatively, one can use a custom data location as well. Please see the relevant *Note* provided near the end of this README.

# User Guide

## The following are code snippets that demonstrate the basic usage of `AstroPlasma`
> **Info**: A `jupyter-notebook` of this User Guide can be found in the `example-scripts` directory.

### Ionization modeling

This is how one would use astro_plasma to calculate the ionization state of any typical astrophysical plasma. This would be useful in any modeling that depends on calculating the ionization of the plasma. Determining temperature from density and calculating the free electron density in the plasma are a few examples of applications of `AstroPlasma`.

```python
# Import AstroPlasma Ionization module
from astro_plasma import Ionization
from astro_plasma.core.utils import AtmElement # for element naming using symbols (optional)
```

#### Let us calculate ionization fraction of $\bf{OVI\ (O^{5+}})$

In `AstroPlasma` elements are labeled by their atomic number.
- Atomic number of the desired element is passed to the `element` argument in several functions of `AstroPlasma`. For example, Oxygen corresponds to `element=8`.
- For the ionization state, `AstroPlasma` labels them according to the value passed to the `ion` argument. For example, ionization state III, corresponds to `ion=3`.
- Summarizing, to know the ionization state of $\bf{OVI}$, one needs to pass `element=8` and `ion=6`.


```python
fIon = Ionization.interpolate_ion_frac
```

Now, we are going to define typical physical values that characterize an astrophysical plasma.


```python
nH = 1.2e-04 # Hydrogen number density in cm^-3
temperature = 4.2e+05 # Temperature of the plasma in kelvin
metallicity = 0.99 # Metallicity of plasma with respect to solar
redshift = 0.001 # Cosmological redshift
mode = "CIE"
```

**Note**: The mode passed in the above code refers to the equilibrium state of the plasma. Right now, `AstroPlasma` only supports two equilibrium conditions, namely, *collisional ionization equilibrium* (`CIE` in code) and *photo-ionization equilibrium* (`PIE` in code).

For *photo-ionization equilibrium*, the photo-ionizing backgrounds that are used in the calculation of the *Cloudy* interpolation tables are *Haardt-Madau (2012)* extra-galactic UV/X-ray diffuse background and *Cosmic Microwave Background (CMB)* at any given redshift.


```python
# Let's get the ionization of OVI
element = AtmElement.Oxygen
ion = 6
fOVI = fIon(nH = nH,
            temperature = temperature,
            metallicity = metallicity,
            redshift = redshift,
            element = element,
            ion = ion,
            mode = mode,
            ) # This value is in log10
fOVI = pow(10, fOVI)
print(f"f_OVI = {fOVI:.3e}")
```
```
f_OVI = 8.880e-02
```

**Note**:
- The ionization fraction returned by `AstroPlasma` is on the **log10** scale.
- Currently, we **do not** support vectorization of these functions and indivdual values must be passed and **not** arrays. This can lead to errors or un-defined behavior.
- You can provide `element` and `ion` in 4 ways
  ```python
  # Using atomic number and ion count (int version of roman)
  fIon(element=8, ion=6) # OVI

  # Using the symbol of the element
  fIon(element='O', ion=6) # OVI

  # Using AtmElement for element
  fIon(element=AtmElement.Oxygen, ion=6)  # OVI

  # Using element and ion in one string
  # In this case explicit value of ion will be ignored
  fIon(element='OVI')
  ```
   > **Note** *We recommend using the last two methods as we think it is the most convenient to use and read.*

One can also caluculate other plasma quantities as follows

#### The total free electron density


```python
num_dens = Ionization.interpolate_num_dens

ne = num_dens(nH = nH,
              temperature = temperature,
              metallicity = metallicity,
              redshift = redshift,
              mode = mode,
              part_type = "electron",
              )
print(f"Free electron density = {ne:.3e} cm^-3")
```
```
Free electron density = 1.411e-04 cm^-3
```

In order to get
- **total particle number density**, use `part_type = "all"`
- **total ion number density**, use `part_type = "ion"`
- **total neutral particle number density**, use `part_type = "neutral"`
- **any particular ion number density**, use `element = "<element_name>"` (similar to `fIon`)


```python
num_dens = Ionization.interpolate_num_dens

n = num_dens(nH = nH,
              temperature = temperature,
              metallicity = metallicity,
              redshift = redshift,
              mode = mode,
              part_type = "all",
              )
ni = num_dens(nH = nH,
              temperature = temperature,
              metallicity = metallicity,
              redshift = redshift,
              mode = mode,
              part_type = "ion",
              )
nn = num_dens(nH = nH,
              temperature = temperature,
               metallicity = metallicity,
               redshift = redshift,
               mode = mode,
               part_type = "neutral",
               )

nHI = num_dens(nH = nH,
               temperature = temperature,
               metallicity = metallicity,
               redshift = redshift,
               mode = mode,
               element = "HI",
               )

print(f"Total particle density = {n:.3e} cm^-3")
print(f"Total ion density = {ni:.3e} cm^-3")
print(f"Total neutral particle density = {nn:.3e} cm^-3")
print(f"Total HI particle density = {nHI:.3e} cm^-3")
```
```
Total particle density = 2.714e-04 cm^-3
Total ion density = 1.304e-04 cm^-3
Total neutral particle density = 1.085e-10 cm^-3
Total HI particle density = 1.083e-10 cm^-3
```

Although it is straightforward to obtain mean particle mass, we provide functions to do so for the convenience of the user. We use the following relation for calculating these quantities.

$$\rho = n \mu m_p = n_e \mu_e m_p = n_i \mu_i m_p = n_H m_H X^{-1}$$


```python
mean_mass = Ionization.interpolate_mu

mu = mean_mass(nH = nH,
               temperature = temperature,
               metallicity = metallicity,
               redshift = redshift,
               mode = mode,
               part_type = "all",
               )
mu_e = mean_mass(nH = nH,
               temperature = temperature,
               metallicity = metallicity,
               redshift = redshift,
               mode = mode,
               part_type = "electron",
               )
mu_i = mean_mass(nH = nH,
               temperature = temperature,
               metallicity = metallicity,
               redshift = redshift,
               mode = mode,
               part_type = "ion",
               )
print(f"Mean particle mass = {mu:.2f} mp")
print(f"Mean free electron mass = {mu_e:.2f} mp")
print(f"Mean ion mass = {mu_i:.2f} mp")
```
```
Mean particle mass = 0.62 mp
Mean free electron mass = 1.19 mp
Mean ion mass = 1.29 mp
```

### Emission spectrum

`AstroPlasma` can be used in determing the emission spectrum emitted from a *one-zone* plasma. Here's the code that does that. This can be used as a starting point for modeling plasma emission from astrophysical objects like the *circumgalactic medium* or *galaxy clusters* by stacking emission from multiple such one-zones.


```python
# Import AstroPlasma EmissionSpectrum module
from astro_plasma import EmissionSpectrum
```


```python
gen_spectrum = EmissionSpectrum.interpolate_spectrum

# Generate spectrum
spectrum = gen_spectrum(nH = nH,
               temperature = temperature,
               metallicity = metallicity,
               redshift = redshift,
               mode = mode
               )
```

Let us plot the spectrum generated by `AstroPlasma`


```python
import matplotlib
import matplotlib.pyplot as plt

plt.loglog(spectrum[:,0], spectrum[:,1])
plt.xlabel(r"Energy (keV)")
plt.ylabel(r"Emissivity $4 \pi \nu j_{\nu}$ ($erg\ cm^{-3} s^{-1}$)")
plt.xlim(xmin = 1.0e-10, xmax=3.2)
plt.show()
```
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/dutta-alankar/AstroPlasma/main/misc/assets/example_spectrum_dark.png">
  <img alt="Emission spectrum of the example plasma" src="https://raw.githubusercontent.com/dutta-alankar/AstroPlasma/main/misc/assets/example_spectrum_light.png">
</picture>

> **Note**: `AstroPlasma` assumes by default that the data is located at `<module_location>/data/<ionization/emission>`.
The user can change this to something else using `Ionization.base_dir = "<new_ionization_data_location_dir>"` or `EmissionSpectrum.base_dir = "<new_emission_data_location_dir>"`, where these new directories must contain the valid `hdf5` data files.

**Note**: We haven't made the server online yet. As a temporary measure, please download and use the data hosted [here](https://datashare.mpcdf.mpg.de/s/eiGXTmgM8z6rr9w)
```
https://datashare.mpcdf.mpg.de/s/eiGXTmgM8z6rr9w
```

### Downloading files on demand

We made it easy for you in the code to download only the required files on the go using our built-in service (Cloudy Interpolator web application).

To activate this feature, you should create a `.env` file in the project root directory and provide the following information.

```sh
ASTROPLASMA_SERVER=http://web-server-url-here
```

Alternatively, you can export the environment variable

```sh
# bash / sh
export ASTROPLASMA_SERVER=http://web-server-url-here

# csh
setenv ASTROPLASMA_SERVER http://web-server-url-here
```

All the environment variables you can configure (either in env file or via export)

|Environment Variable|Default|Description|
|:----:|:----:|:----|
|ASTROPLASMA_SERVER|—|Base URL of the web server to enable file downloading. To get this information, you can open issue [here](https://github.com/dutta-alankar/AstroPlasma/issues/new?title=[REQUEST]%20Access%20to%20the%20pre-computed%20dataset&body=Hi,%20I%20want%20to%20access%20the%20webserver%20to%20download%20the%20dataset%0A%0AName:%20John%20Doe%0AEmail:%20john.doe@example.com)|
|PARALLEL_DOWNLOAD_JOBS|`4`|Parallel jobs spawned to download the files. You can increase or decrease based on the download bandwidth of your network connection.|
|`CHUNK_SIZE_MIN`|`128`|Minimum download chunk size (KiB). The adaptive downloader will not shrink the chunk below this value even on a slow connection.|
|`CHUNK_SIZE_MAX`|`8192`|Maximum download chunk size (KiB). The adaptive downloader will not grow the chunk above this value. If your download is aborted because of an unstable network, try decreasing this value.|
|`CHECK_OR_DOWNLOAD_APLASMA_DATA`|`1`|Controls whether `AstroPlasma` checks for, and attempts to download, missing data files at import time and during interpolation. Set to `0` to disable all network access and file-existence checks — useful when running on an offline HPC node where all data is already present locally. Example: `export CHECK_OR_DOWNLOAD_APLASMA_DATA=0`|
|`RUN_ON_GPU`|`0`|When set to `1`, `AstroPlasma` will use [CuPy](https://cupy.dev/) instead of NumPy to perform array operations on a CUDA-capable GPU. This can significantly accelerate large batch interpolation workloads. If `cupy` is not installed or no CUDA device is detected at import time, the code automatically falls back to NumPy and emits a `RuntimeWarning`. Example: `export RUN_ON_GPU=1`|

#### `CHECK_OR_DOWNLOAD_APLASMA_DATA` — Disable automatic data downloads

By default, `AstroPlasma` will try to download any missing data files from the internet the first time it is imported and whenever an interpolation needs a file that is not yet present locally.  If you are working on a machine that has the full database already available (e.g. an HPC node without outbound internet) you can suppress this behaviour entirely:

```sh
# bash / sh
export CHECK_OR_DOWNLOAD_APLASMA_DATA=0

# csh
setenv CHECK_OR_DOWNLOAD_APLASMA_DATA 0
```

Or place it in the project-root `.env` file:
```sh
CHECK_OR_DOWNLOAD_APLASMA_DATA=0
```

With this set to `0`:
- **No network requests** are made at import time or during interpolation.
- If a required data file is absent, a `FileNotFoundError` will be raised rather than triggering a download.
- All other `AstroPlasma` functionality remains unchanged.

#### `RUN_ON_GPU` — GPU-accelerated interpolation with CuPy

> **Note**: this variable was called `RUN_ON_CUDA` up to version 1.0.1. The old name is ignored, with a warning.

`AstroPlasma` can offload its array computations to a CUDA GPU via [CuPy](https://cupy.dev/).  Install CuPy for your CUDA version (see the [CuPy installation guide](https://docs.cupy.dev/en/stable/install.html)) and then set:

```sh
# bash / sh
export RUN_ON_GPU=1

# csh
setenv RUN_ON_GPU 1
```

Or place it in the project-root `.env` file:
```sh
RUN_ON_GPU=1
```

When `RUN_ON_GPU=1`:
- All internal array operations in `datasift.py`, `ionization.py`, and `spectrum.py` are dispatched to **CuPy** (instead of NumPy).
- HDF5 data is transferred to the GPU at load time via `cupy.asarray()`.
- Return values are **CuPy arrays**. Call `.get()` on them (or wrap with `numpy.asarray()`) to convert back to NumPy if needed.

If `cupy` is not installed or no CUDA-capable device is found at import time, `AstroPlasma` **automatically falls back to NumPy** and emits a `RuntimeWarning`:

```
RuntimeWarning: RUN_ON_GPU=1 but CuPy is unavailable or no CUDA device detected (...). Falling back to numpy.
```

> **Developer note — `scaling_func` must be backend-compatible**
>
> The internal `DataSift._interpolate` method accepts a `scaling_func` callable that is applied to both the grid arrays and the per-cell query vectors of density, temperature and metallicity.  When `RUN_ON_GPU=1` those arrays are **CuPy arrays**, so any `scaling_func` you supply must accept CuPy inputs.
>
> **Wrong** (raises `TypeError` on GPU):
> ```python
> import numpy as np
> result = Ionization._interpolate(..., scaling_func=np.log10)   # NumPy ufunc rejects CuPy arrays
> ```
>
> **Correct** — use the backend-agnostic shim from `compat`:
> ```python
> from astro_plasma.core.compat import np   # equals cupy when RUN_ON_GPU=1, numpy otherwise
> result = Ionization._interpolate(..., scaling_func=np.log10)
> ```
>
> The default (`scaling_func=None`) picks the coordinate by itself and is always safe.  Only custom callables that call NumPy directly need to be updated.

## How the interpolation works

Ionization fractions and emission spectra come from two tables of `Cloudy` models. Each is a grid in four quantities:

| Quantity | Ionization table | Emission table | Interpolated in |
|---|---|---|---|
| Hydrogen density ($\rm cm^{-3}$) | $10^{-6}$ to 1, 128 points | $10^{-6}$ to 1, 25 points | $\log_{10}$ |
| Temperature (K) | $6.3\times10^3$ to $3.2\times10^7$, 64 points | $6.3\times10^3$ to $10^8$, 25 points | $\log_{10}$ |
| Metallicity (solar) | 0.01 to 2, 16 points | 0.1 to 10, 15 points | $\log_{10}$ |
| Redshift | 0 to 1.2, 8 points | 0 to 2, 5 points | linear, only if not tabulated |

**Method.** The interpolation is multilinear: linear along each quantity between the two neighbouring grid values, independently of the others. With $x_q$ between 0 and 1 the position of the request between its neighbours in quantity $q$, a table entry at a corner of the surrounding cell has the weight

$$w = \prod_{q} \begin{cases} x_q & \text{upper neighbour} \\ 1-x_q & \text{lower neighbour} \end{cases}$$

**Logarithmic or linear.** A quantity is interpolated in $\log_{10}$ if its tabulated values are positive and span more than 1 dex, and linearly otherwise. Density, temperature and metallicity all qualify, and their grids are evenly spaced in log. Redshift starts at 0, so it is linear. The optional `scaling_func` argument of `interpolate_spectrum` replaces this choice for the first three.

**Redshift.** A redshift within 0.01 of a tabulated value (`REDSHIFT_MATCH_TOL` in `astro_plasma/core/datasift.py`) is not interpolated: only the table entries at that redshift are used. `redshift=0` therefore means the UV background at $z=0$. Other redshifts are interpolated between the two neighbours. The tabulated values are in `Ionization.red_data` and `EmissionSpectrum.red_data`.

**Interpolated values.** Ionization fractions are interpolated as $\log_{10}$ of the fraction. Emission spectra are interpolated as emissivity divided by $n_{\rm H}^2$ and multiplied by the requested $n_{\rm H}^2$ afterwards. The emissivity itself changes by a factor of 3 between neighbouring densities of the table, while this ratio hardly does.

**Outside the table**, the value at the nearest edge is used and a `RuntimeWarning` gives the covered range. To go further, generate a database for your range as described [below](#instructions-on-generating-cloudy-database).

**Number densities.** The abundance of metals scales with metallicity, $n_{\rm ion} = f_{\rm ion}\,A_{\rm el}\,(Z/Z_\odot)\,n_{\rm H}$. Hydrogen and helium only change through their mass fractions, by about 1%.

> **Results differ from version 1.0.1 and earlier.** Those versions
> - weighted the 16 surrounding entries by inverse distance in unscaled units, where temperature outweighs everything else. Neighbouring densities, metallicities and redshifts were in effect averaged equally, so `redshift=0` mixed in the next tabulated redshift;
> - read the table one density step too low (0.05 dex for ionization, 0.25 dex for emission). Emission was about 3 times too faint as a result. In the lowest density step this returned the values for $n_{\rm H} = 1\ \rm cm^{-3}$, about $10^{12}$ times too large for emission below $1.8\times10^{-6}\ \rm cm^{-3}$ ([#39](https://github.com/dutta-alankar/AstroPlasma/issues/39));
> - averaged emissivities without dividing by $n_{\rm H}^2$;
> - scaled `HI`, `HII` and helium ions with metallicity when requested as a single `element`;
> - counted each metal ion as many times as its charge in `part_type="ion"`.
>
> `PIE` results change most, since they depend on density and redshift.

## Note to contributors

The figures on this page are made by `example-scripts/readme_figures.py`. Rerun it when the interpolation or the database changes.

If you wish to contribute, fork this repo and open pull requests to the `dev` branch of this repo. Once everything gets tested and is found working, the new code will be merged with the `main` branch.

For a successful merge, the code must at least pass all the pre-existing tests. It is recommended to run `pre-commit` locally before pushing your changes to the repo for a proposed PR. To do so just run `pre-commit run --all-files`.

> **Note** It is recommended that the git pre-commit hook be installed using `pre-commit install` to check all the staged files.

### Instructions on generating a release

Releases are cut by pushing a tag. The `Release` workflow (`.github/workflows/release.yml`) then builds the distributions, rehearses the upload on TestPyPI, publishes to PyPI and finally creates the GitHub release with the `.tar.gz` and `.whl` attached.

**One-time setup.** Publishing uses [trusted publishing](https://docs.pypi.org/trusted-publishers/), so no API token is stored anywhere. On both [PyPI](https://pypi.org/manage/account/publishing/) and [TestPyPI](https://test.pypi.org/manage/account/publishing/), add a pending publisher with:

| Field | Value |
| --- | --- |
| PyPI project name | `astro-plasma` |
| Owner | `dutta-alankar` |
| Repository name | `AstroPlasma` |
| Workflow name | `release.yml` |
| Environment name | `pypi` (on PyPI) / `testpypi` (on TestPyPI) |

Then create the matching `pypi` and `testpypi` environments under *Settings → Environments*. Add required reviewers there if you want a manual gate before either upload.

**Cutting a release.**

1. Bump `version` in `pyproject.toml` and merge that to `main`. The workflow refuses to publish if the tag and this version disagree.
2. Tag the merge commit and push the tag:
   ```bash
   git checkout main && git pull
   git tag release_v1.1.0
   git push origin release_v1.1.0
   ```
3. Watch the run under *Actions*. It stops before PyPI if the version guard fails, if `twine check` fails, or if the wheel contents are wrong — the `Cloudy` `.h5` tables must never be packaged, and `solar_GASS10.abn` and `cooltable.dat` must always be.

> **Note**: A version number on PyPI is permanent and cannot be reused, even after deleting the file. If a release is broken, bump to the next patch version rather than retrying the same one. The TestPyPI step exists so mistakes surface before that point.

### Instructions on generating `Cloudy` database
All the codes required to generate the `Cloudy` database are in the `cloudy-codes` directory. This part of the code is not as clean and user-friendly as the rest of `AstroPlasma` because it is unnecessary for an average user. Although I plan to improve this as well in the near future. I have tested this using `Cloudy 17` ([link here to know more on `Cloudy`](https://pa.as.uky.edu/gary/cloudy-project))
#### Setting up and compiling `Cloudy`
- export `CLOUDY_DATA_PATH` to the `data` directory of `Cloudy` (for example, `c17.03/data`)
- I have tested my building the library using Makefiles in `source/sys_gcc_shared` directory of `Cloudy`. Run `make` from inside this directory. If `make` succeeds then `cloudy.exe` and a shared library `libcloudy.so` will get compiled.

#### Using `Cloudy` with codes hosted in `AstroPlasma` repo
- `AstroPlasma` has three directories inside `cloudy-codes`
  - `ionFrac` : Generates the ionization database.
  - `emmSpec` : Generates the emission spectra database (TODO: Work required to make compiled executable enabling faster calculation to generate the database).
  - `coolingFunction` : Generates cooling function for optically thin radiative cooling in equilibrium. This is an *extra* feature not directly used in `AstroPlasma`
- Generating *ionization* data
  - Copy `libcloudy.so` to `AstroPlasma/cloudy-codes/ionFrac/src`
  - From inside `AstroPlasma/cloudy-codes/ionFrac/src` directory, execute `bash ./compile-script.sh`. This will compile and generate the executables that creates the ionization data.
  - export `AstroPlasma/cloudy-codes/ionFrac/src` to `LD_LIBRARY_PATH`
  - Inside the `AstroPlasma/cloudy-codes/ionFrac/generateIonFraction-parallel.py` script, change the parameters (`total_size`, `batch_dim`, `nH`, `temperature`, `metallicity`, `redshift`) to desired resolution and range.
  - Now one can run this script in parallel using `mpiexec -n <nproc> python generateIonFraction-parallel.py`. I have tested this using `Python 3.11.6` with `mpi4py`, `numpy`, `h5py` and `colorama` packages installed.
  **Note for cluster usres**: A sample `slurm` command that can be copied and executed from the terminal of a cluster is also provided in `slurm-python-job`. However, this needed tweaking according to the specifics of the cluster. Since this job runs interactively, it is advisable to use something like gnu `screen` or `tmux` to run this in a detached terminal, as using these tools, interruptions in the connection to the cluster won't kill the job. Also, the user needs to make sure that the binaries compiled should be compiled for the compute nodes and not the login nodes if they are of different configurations. One can see the progress of the run in the log files generated by slurm. For example, `tail -F ~/AstroPlasma/cloudy-codes/ionFrac/IonCloudy-2325.log` enables you to see the running job status with jobID `2325` in this example.
  - Upon successful run, several ascii files with `ionization` in their name will get generated in a directory called `auto` that is created in `AstroPlasma/cloudy-codes/ionFrac/src`. The final `hdf5` files for the database is created in the `data` directory in`AstroPlasma/cloudy-codes/ionFrac/src`. This directory should be copied to `AstroPlasma/astro_plasma/data/` and renamed as `ionization`.
- Generating *emission* data
  - The steps are similar to the above. But in this case, both `libcloudy.so` and `cloudy.exe` files need to be copied to `AstroPlasma/cloudy-codes/emmSpec/` from the `source/sys_gcc_shared` directory of `Cloudy`.
- Generating optically thin radiative *Cooling* table
  - This is not used by `AstroPlasma` as of now but is a useful feature of `Cloudy` and hence included in the repo.
  - Copy `libcloudy.so` to `AstroPlasma/cloudy-codes/coolingFunction/`
  - From inside `AstroPlasma/cloudy-codes/coolingFunction/` directory, execute `bash ./compile-script.sh`. This will compile and generate the executables that can create the cooling tables.
  - Currently, there are two types of cooling tables available: one with plasma in equilibrium background radiation (PIE) and one without any background radiation (CIE). If you are unsure which one to use, *I would recommend PIE*.
  - export `AstroPlasma/cloudy-codes/coolingFunction` to `LD_LIBRARY_PATH`.
  - To generate the cooling table run `./hazy_coolingcurve_<PIE/CIE> <metallicity> <dT (log_10)> <True/False (progressbar display)>`. For example, `./hazy_coolingcurve_PIE 0.3 0.1 True` will create a cooling table for plasma with 0.3 solar metallicity. The temperature spacing in the table is set to 0.1 dex in this example. The table always starts from 10 K and runs till 10<sup>9</sup> K. `True` in command line arguments shows the progress bar as the code runs.
  - The name of the cooling table created is `cooltable_<PIE/CIE>_Z=<metallicity>.dat`.
  - Useful to note that the cooling loss rate from the tabulated Λ(T) in the file is n<sub>H</sub><sup>2</sup>Λ(T), where n<sub>H</sub>=ρX<sub>H</sub>/m<sub>H</sub>. Here ρ is density and n<sub>H</sub> is total Hydrogen number density of the plasma. Usually, X<sub>H</sub>=0.7154. The unit of Λ(T) in the table is erg cm<sup>3</sup> s<sup>-1</sup>. The photoionization background considered here is `Haardt-Madau 2012` at redshift 0.

Good luck generating the database! I understand that this can be daunting and non-intuitive for a beginner. If you encounter any issues, please don't hesitate to contact me for help!

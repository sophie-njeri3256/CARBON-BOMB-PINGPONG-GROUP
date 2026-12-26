"""
carbon_bombs_analysis.py

Analysis of the world's largest fossil fuel projects ("carbon bombs") and of
the climate-extreme exposure caused by the biggest one, Permian Delaware Tight.

How to run (from the project folder that contains the `data/` folder):

    python carbon_bombs_analysis.py

The script reads input files from  <project>/data
and writes figures to              <project>/figures

The functions are defined in the same order as the notebook sections:
    0. setup            -> get_project_dirs()
    1. data pre-processing
    2. the 20 largest carbon bombs
    3. exploring the dataset (by fuel, by country)
    4. birth cohort datasets, regional maps, country maps, intergenerational plots,
       sample summary (mean, median and 90% CI for World, born in 2025)
The last function, carbon_bombs_analysis(), calls all of them in order.
"""

# ----------------------------------------------------------------------------
# Modules
# ----------------------------------------------------------------------------
from pathlib import Path
import pickle
import textwrap

import numpy as np
import pandas as pd
import xarray as xr
import pycountry
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import EngFormatter  # axis labels like 16.8 M instead of 16800000

# Note: geopandas must be installed (the border file is a pickled GeoDataFrame),
# but we do not need to import it ourselves.


# ----------------------------------------------------------------------------
# Constants (values that never change while the script runs)
# ----------------------------------------------------------------------------
LARIDON_FILE = "fossil_fuel_megaprojects_co2_dataset_laridon_2025.xlsx"
KUHNE_FILE = "carbon_bombs_co2_dataset_kuhne_2022.xlsx"

PREFIX_PERMIAN = "ds_S2S_LH_MP_CO2_Carbon_Bombs_394_Permian_Delaware_Tight_all_hazards_all_"

HAZARD_NAMES = {
    "burntarea": "Wildfire",
    "cropfailedarea": "Crop failure",
    "driedarea": "Drought",
    "floodedarea": "River flood",
    "heatwavedarea": "Heatwave",
    "tropicalcyclonedarea": "Tropical cyclone",
}

# country names in the exposure data that pycountry cannot find by itself
COUNTRY_ALIASES = {
    "Bolivia (Plurinational State of)": "BOL",
    "Democratic Republic of the Congo": "COD",
    "China, Hong Kong SAR": "HKG",
    "Iran (Islamic Republic of)": "IRN",
    "Dem. People's Republic of Korea": "PRK",
    "Republic of Korea": "KOR",
    "Kosovo (under UNSC res. 1244)": "XKX",
    "China, Taiwan Province of China": "TWN",
    "Venezuela (Bolivarian Republic of)": "VEN",
    "United States Virgin Islands": "VIR",
    "State of Palestine": "PSE",
}

# shifts (in map degrees) so that the call-out boxes do not overlap
COUNTRY_OFFSETS = {
    "Belgium": (-25, 20),
    "Pakistan": (0, 35),
    "India": (0, -30),
    "China": (45, 20),
    "Brazil": (25, 0),
    "Mexico": (-25, 0),
    "Indonesia": (35, -40),
    "Bangladesh": (30, 5),
    "Democratic Republic of the Congo": (-25, -15),
    "Nigeria": (-25, 15),
    "Ethiopia": (-25, 0),
    "Philippines": (30, -30),
    "Viet Nam": (5, 0),
}

COHORTS = [1950, 1990, 2010, 2025]
COHORT_COLOURS = ["#c6dbef", "#6baed6", "#2171b5", "#08306b"]


# ----------------------------------------------------------------------------
# 0. Setup
# ----------------------------------------------------------------------------
def get_project_dirs():
    """Return (data_dir, fig_dir) and create them if they do not exist yet.

    The project folder is the folder of this script. If the script is stored in a
    sub-folder called notebooks/scripts/src, we go one level up instead.
    """
    script_dir = Path(__file__).resolve().parent
    if script_dir.name in ("notebooks", "scripts", "src"):
        project_dir = script_dir.parent
    else:
        project_dir = script_dir

    data_dir = project_dir / "data"
    fig_dir = project_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir, fig_dir


# ----------------------------------------------------------------------------
# 1. Data pre-processing
# ----------------------------------------------------------------------------
def build_carbon_bombs_dataset(data_dir, save_path=None):
    """Read and clean both Excel files and return an xarray.Dataset with all carbon bombs.

    data_dir  : folder that contains the two Excel files
    save_path : folder where ds_carbon_bombs.pkl is saved (optional)
    """
    laridon_xlsx = data_dir / LARIDON_FILE

    # --- Laridon Excel: coal -------------------------------------------------
    df_coal = pd.read_excel(laridon_xlsx, sheet_name="coal_combustion", header=1)
    df_coal = df_coal[["Country", "Project Name", "Best estimate", "P2.5", "P97.5"]]
    df_coal = df_coal.rename(columns={
        "Country": "country",
        "Project Name": "name",
        "Best estimate": "potential_emissions_best",
        "P2.5": "potential_emissions_p25",
        "P97.5": "potential_emissions_p975",
    })
    df_coal["fuel"] = "coal"
    df_coal = df_coal.dropna(subset=["name"])

    # status of the coal projects (operating or not)
    df_coal_status = pd.read_excel(laridon_xlsx, sheet_name="coal project - update GEM2025")
    df_coal_status = df_coal_status.iloc[1:, [1, 2, 3, 4]].copy()
    df_coal_status.columns = ["name", "country", "status", "status_detail"]
    df_coal_status = df_coal_status.reset_index(drop=True)
    df_coal_status["status_detail"] = df_coal_status["status_detail"].astype(str)
    df_coal_status["status_detail"] = df_coal_status["status_detail"].replace("0", "")
    df_coal_status["status_combo"] = df_coal_status["status"] + " - " + df_coal_status["status_detail"]
    df_coal_status = df_coal_status.dropna(subset=["name"])

    df_coal = pd.merge(
        df_coal,
        df_coal_status[["name", "country", "status_combo"]],
        on=["name", "country"],
        how="left",
    )

    # --- Laridon Excel: oil and gas -----------------------------------------
    df_oilgas = pd.read_excel(laridon_xlsx, sheet_name="oil&gas_combustion")
    df_oilgas = df_oilgas.iloc[1:, [0, 1, 3, 4, 5]].copy()  # skip the mixed header rows
    df_oilgas.columns = ["name", "country", "potential_emissions_best",
                         "potential_emissions_p25", "potential_emissions_p975"]
    df_oilgas = df_oilgas.reset_index(drop=True)
    df_oilgas["fuel"] = "oil-gas"
    df_oilgas = df_oilgas.dropna(subset=["name"])

    # --- combine coal and oil-gas, make sure the numbers are floats ---------
    df_laridon = pd.concat([df_coal, df_oilgas], ignore_index=True)
    for col in ["potential_emissions_best", "potential_emissions_p25", "potential_emissions_p975"]:
        df_laridon[col] = df_laridon[col].astype(float)

    # --- Kuhne Excel ----------------------------------------------------------
    df_kuhne = pd.read_excel(data_dir / KUHNE_FILE, sheet_name="Full Carbon Bombs List")
    df_kuhne["new"] = np.where(df_kuhne["New"] == "*", "yes", "no")
    df_kuhne["id"] = range(1, len(df_kuhne) + 1)
    df_kuhne = df_kuhne.rename(columns={"Name": "name", "Country": "country"})
    df_kuhne = df_kuhne[["id", "new", "name", "country"]]
    df_kuhne = df_kuhne.dropna(subset=["name"])

    # --- merge both sources, use the project name as index -----------------
    df_merged = pd.merge(df_laridon, df_kuhne, on=["name", "country"], how="outer")
    df_merged = df_merged.set_index("name")

    # --- build the xarray dataset ------------------------------------------
    ds = xr.Dataset.from_dataframe(df_merged[["country", "fuel", "id", "new", "status_combo"]])
    ds = ds.set_coords(["country", "fuel"])
    ds["potential_emissions"] = xr.DataArray(
        df_merged[["potential_emissions_p25", "potential_emissions_p975", "potential_emissions_best"]].values,
        dims=["name", "estimate"],
        coords={"name": df_merged.index, "estimate": ["low", "high", "best"]},
    )

    ds["total"] = len(df_merged)
    ds["total_oilgas"] = (df_merged["fuel"] == "oil-gas").sum()
    ds["total_coal"] = (df_merged["fuel"] == "coal").sum()
    ds["total_new"] = (df_merged["new"] == "yes").sum()

    # --- attributes (descriptions) -------------------------------------------
    ds.attrs["description"] = "Carbon bombs project dataset with potential CO2 emissions per project"
    ds["new"].attrs["description"] = "Indicates whether project was already in Kuhne database or not"
    ds["potential_emissions"].attrs["description"] = (
        "Provides different estimates for project CO2 emissions, a low estimate for the P2.5, "
        "a high estimate for the P97.5, and a best estimate"
    )
    ds["potential_emissions"].attrs["units"] = "GtCO2"
    ds["fuel"].attrs["description"] = "Indicates type of project based on Laridon database"

    # --- save ---------------------------------------------------------------
    if save_path is not None:
        with open(save_path / "ds_carbon_bombs.pkl", "wb") as f:
            pickle.dump(ds, f)

    return ds


# ----------------------------------------------------------------------------
# 2. The 20 largest carbon bombs
# ----------------------------------------------------------------------------
def plot_top_carbon_bombs(ds, n_top=20, title_input="Largest carbon bombs",
                          hatch_by="fuel", show_errorbars=True, save_path=None):
    """Bar plot of the n_top largest projects (best estimate), optionally with error bars.

    colour = country, hatching = fuel type (hatch_by="fuel") or
    operating status (hatch_by="status"), None = no hatching.
    show_errorbars = False draws the bars without error bars (and without the note in the title).
    """
    # select the n_top largest projects, sorted on the best estimate
    best_all = ds["potential_emissions"].sel(estimate="best")
    top = ds.sortby(best_all, ascending=False).isel(name=slice(0, n_top))

    # get plot data
    best = top["potential_emissions"].sel(estimate="best").values
    low = top["potential_emissions"].sel(estimate="low").values
    high = top["potential_emissions"].sel(estimate="high").values
    countries = top["country"].values
    fuels = top["fuel"].values
    names = top["name"].values
    statuses = top["status_combo"].values if "status_combo" in top else None

    country_list = list(dict.fromkeys(countries))  # unique countries, largest project first
    yerr = np.array([best - low, high - best])     # distances below and above the bar

    # colour palette: dark shades first, then light ones, so neighbours differ clearly
    tab20 = plt.get_cmap("tab20").colors
    palette = tab20[::2] + tab20[1::2]
    country_colour = {c: palette[i % 20] for i, c in enumerate(country_list)}

    # draw the bars
    fig, ax = plt.subplots(figsize=(14, 6.5))
    x = np.arange(len(best))  # len(best), not n_top: also works if there are fewer projects
    bars = ax.bar(
        x,
        best,
        color=[country_colour[c] for c in countries],
        edgecolor="black",
        linewidth=0.6,
        yerr=yerr if show_errorbars else None,
        capsize=3,
        error_kw={"elinewidth": 1, "ecolor": "black"},
    )

    # hatching
    if hatch_by == "fuel":
        for bar, fuel in zip(bars, fuels):
            if fuel == "coal":
                bar.set_hatch("///")
        hatch_handles = [
            Patch(facecolor="white", edgecolor="black", label="Oil & gas"),
            Patch(facecolor="white", edgecolor="black", hatch="///", label="Coal"),
        ]
        hatch_legend_title = "Fuel"

    elif hatch_by == "status" and statuses is not None:
        for bar, status in zip(bars, statuses):
            if not str(status).startswith("Operating"):
                bar.set_hatch("///")
        hatch_handles = [
            Patch(facecolor="white", edgecolor="black", label="Operating"),
            Patch(facecolor="white", edgecolor="black", hatch="///", label="Not operating or unknown"),
        ]
        hatch_legend_title = "Status"

    else:
        hatch_handles = []
        hatch_legend_title = ""

    # axes, labels and title
    wrapped = [textwrap.fill(name, 22) for name in names]  # break long names on 2 lines
    ax.set_xticks(x, wrapped, rotation=55, ha="right", rotation_mode="anchor", fontsize=8.5)
    ax.set_ylabel("Potential CO$_2$ emissions [GtCO$_2$]")
    title = f"{title_input}: potential CO$_2$ emissions from 2025"
    if show_errorbars:
        title += "\n(error bars: 95 % range, P2.5–P97.5)"
    ax.set_title(title)
    ax.grid(axis="y", color="0.85", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)

    # two legends: countries (colours) and fuel/status (hatching)
    country_handles = [Patch(facecolor=country_colour[c], edgecolor="black", label=c)
                       for c in country_list]
    legend_country = ax.legend(
        handles=country_handles, title="Country", loc="upper right",
        ncol=2, fontsize=8.5, frameon=False,
    )
    if hatch_handles:
        ax.add_artist(legend_country)
        ax.legend(
            handles=hatch_handles, title=hatch_legend_title,
            loc="center right", bbox_to_anchor=(1.0, 0.45),
            fontsize=8.5, frameon=False,
        )

    fig.tight_layout()
    if save_path is not None:
        fig.savefig(save_path, dpi=300, bbox_inches="tight")

    return fig, ax


# ----------------------------------------------------------------------------
# 3. Exploring the carbon bomb dataset
# ----------------------------------------------------------------------------
def summarise_by_fuel(ds):
    """Return number of projects and total best-estimate emissions per fuel (as a dict)."""
    totals_by_fuel = ds["potential_emissions"].groupby("fuel").sum()
    return {
        "n_oilgas": ds["total_oilgas"].item(),
        "n_coal": ds["total_coal"].item(),
        "sum_oilgas": totals_by_fuel.sel(fuel="oil-gas", estimate="best").item(),
        "sum_coal": totals_by_fuel.sel(fuel="coal", estimate="best").item(),
    }


def summarise_by_country(ds):
    """Return a dataset with the total potential emissions per country.

    It has the same structure as ds (dimension "name", coordinates "country" and "fuel"),
    so it can be given to plot_top_carbon_bombs().
    """
    emissions_by_country = (
        ds["potential_emissions"]
        .groupby("country")
        .sum()
        .rename({"country": "name"})
        .to_dataset(name="potential_emissions")
    )
    emissions_by_country["country"] = emissions_by_country["name"]
    emissions_by_country["fuel"] = ("name", ["mixed"] * emissions_by_country.sizes["name"])
    return emissions_by_country


def plot_overview_by_fuel(summary, save_path=None):
    """Two bar charts: number of projects per fuel (A) and total emissions per fuel (B)."""
    n_oilgas, n_coal = summary["n_oilgas"], summary["n_coal"]
    sum_oilgas, sum_coal = summary["sum_oilgas"], summary["sum_coal"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    panels = [
        (ax1, [n_oilgas, n_coal], "Number of projects",
         "A. Number of carbon bombs by fuel", "{:.0f}"),
        (ax2, [sum_oilgas, sum_coal], "Potential CO$_2$ emissions [GtCO$_2$]",
         "B. Total potential CO$_2$ emissions by fuel (best estimate)", "{:.0f} Gt"),
    ]

    for ax, values, ylabel, title, fmt in panels:
        bars = ax.bar(
            ["Oil & Gas", "Coal"], values,
            color=["#DD8452", "#55A868"], edgecolor="black", linewidth=0.8, width=0.55,
        )
        bars[1].set_hatch("///")
        ax.bar_label(bars, labels=[fmt.format(v) for v in values],
                     padding=4, fontsize=10, fontweight="bold")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.set_ylim(0, max(values) * 1.15)
        ax.grid(axis="y", color="0.85", linewidth=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)

    fig.suptitle("Carbon bombs overview by fuel type", fontsize=13, fontweight="bold")
    fig.tight_layout()
    if save_path is not None:
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
    return fig


def plot_fuel_and_country_rankings(ds, fig_dir):
    """Plots A, B and C: top 20 coal projects, top 20 oil & gas projects, top 20 countries."""
    # Plot A: coal (hatched = not operating, solid = operating)
    ds_coal = ds.where(ds["fuel"] == "coal", drop=True)
    fig_coal, _ = plot_top_carbon_bombs(
        ds_coal, n_top=20,
        title_input="Top 20 coal carbon bombs (by operating status)",
        hatch_by="status",
        save_path=fig_dir / "top20_coal.png",
    )

    # Plot B: oil & gas
    ds_og = ds.where(ds["fuel"] == "oil-gas", drop=True)
    fig_og, _ = plot_top_carbon_bombs(
        ds_og, n_top=20,
        title_input="Top 20 oil & gas carbon bombs",
        hatch_by=None,
        save_path=fig_dir / "top20_oilgas.png",
    )

    # Plot C: countries
    fig_country, _ = plot_top_carbon_bombs(
        summarise_by_country(ds), n_top=20,
        title_input="Top 20 countries by total potential emissions",
        hatch_by=None,
        show_errorbars=False,  # summed project ranges are not a reliable uncertainty
    )
    return fig_coal, fig_og, fig_country


# ----------------------------------------------------------------------------
# 4.1 Processing birth cohort datasets
# ----------------------------------------------------------------------------
def combine_years(data_dir, place, prefix):
    """Combine the yearly .pkl files of one spatial level ("regions"/"countries") into one dataset
    with a new dimension "birth_years"."""
    files = sorted(data_dir.glob(f"{prefix}{place}_year_*.pkl"))
    if not files:
        raise FileNotFoundError(f"No yearly files found for {place} in {data_dir}")

    years = [int(file.stem.split("_")[-1]) for file in files]
    datasets = []
    for file in files:
        with file.open("rb") as source:
            datasets.append(pickle.load(source))

    merged = xr.concat(datasets, dim=xr.IndexVariable("birth_years", years))
    merged.attrs["spatial_resolution"] = place
    return merged


def build_birth_cohort_datasets(data_dir, prefix=PREFIX_PERMIAN):
    """Create and save the regional and country datasets with all birth cohorts."""
    for place in ["regions", "countries"]:
        merged = combine_years(data_dir, place, prefix)
        output = data_dir / f"question7_{place}_by_birth_year.pkl"
        with output.open("wb") as target:
            pickle.dump(merged, target)
        print("Saved:", output, "| sizes:", dict(merged.sizes))


# ----------------------------------------------------------------------------
# 4.2 / 4.3 Loading data and plotting maps
# ----------------------------------------------------------------------------
def load_exposure_data(data_dir):
    """Load the regional and country exposure datasets and the country borders.

    Returns ds_regional, ds_countries, borders (country polygons) and regions
    (country polygons dissolved into regions, without the "World" region).
    """
    with (data_dir / "question7_regions_by_birth_year.pkl").open("rb") as file:
        ds_regional = pickle.load(file)
    with (data_dir / "question7_countries_by_birth_year.pkl").open("rb") as file:
        ds_countries = pickle.load(file)
    with (data_dir / "gdf_country_borders.pkl").open("rb") as file:
        borders = pickle.load(file).rename(columns={"abbreviation": "iso3"})

    regions = borders.dissolve(by="region").reset_index()
    regions = regions[regions["region"] != "World"]
    return ds_regional, ds_countries, borders, regions


def country_code(name):
    """Convert a country name to its 3-letter ISO code."""
    if name in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[name]
    return pycountry.countries.lookup(name).alpha_3


def make_bbox(show_boxes=True, edgecolor="black", alpha=0.8, pad=0.8):
    """Style of the call-out boxes (None if no boxes are wanted)."""
    if not show_boxes:
        return None
    return dict(facecolor="white", alpha=alpha, edgecolor=edgecolor, linewidth=0.5, pad=pad)


def plot_exposure_grid(ds, draw_fn, suptitle, save_path=None, **draw_kwargs):
    """Draw one map per hazard in a 3x2 grid, using the drawing function draw_fn."""
    fig, axes = plt.subplots(3, 2, figsize=(18, 12), constrained_layout=True)
    for ax, hazard in zip(axes.flat, ds["extreme"].values):
        draw_fn(ax, hazard, **draw_kwargs)
    fig.suptitle(suptitle, fontsize=14)
    if save_path is not None:
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
    return fig


def draw_region_map(ax, hazard, ds_regional, regions, show_boxes=True):
    """Map of the 2025 cohort exposure per region for one hazard."""
    # median and confidence interval for the 2025 cohort
    med = ds_regional["median_val"].sel(birth_years=2025, extreme=hazard).values.squeeze()
    low = ds_regional["ci_lower"].sel(birth_years=2025, extreme=hazard).values.squeeze()
    high = ds_regional["ci_upper"].sel(birth_years=2025, extreme=hazard).values.squeeze()

    table = pd.DataFrame({
        "region": ds_regional["region"].values,
        "exposure": med,
        "ci_lower": low,
        "ci_upper": high,
    })

    map_data = regions.merge(table, on="region")
    map_data.plot(column="exposure", cmap="RdYlBu_r", legend=True, ax=ax,
                  edgecolor="white", linewidth=0.5)

    # call-out boxes with median and confidence interval
    if show_boxes:
        for _, row in map_data.iterrows():
            point = row.geometry.representative_point()
            x, y = point.x, point.y + (15 if row["region"] == "Asia" else 0)

            short_name = textwrap.fill(row["region"], 14)
            label = (f"{short_name}\n"
                     f"{row['exposure']:.0f} "
                     f"[{row['ci_lower']:.0f}–{row['ci_upper']:.0f}]")
            ax.text(x, y, label, fontsize=5.5, ha="center", va="center",
                    bbox=make_bbox(alpha=0.8, pad=0.8))

    ax.set_title(HAZARD_NAMES[hazard])
    ax.axis("off")


def draw_country_map(ax, hazard, ds_countries, borders, show_boxes=True):
    """Map of the 2025 cohort exposure per country for one hazard.
    With show_boxes=True, the 5 most affected countries and Belgium get a call-out box."""
    med = ds_countries["median_val"].sel(birth_years=2025, extreme=hazard).squeeze().to_series()
    low = ds_countries["ci_lower"].sel(birth_years=2025, extreme=hazard).squeeze().to_series()
    high = ds_countries["ci_upper"].sel(birth_years=2025, extreme=hazard).squeeze().to_series()

    values = {country_code(name): value for name, value in med.items()}

    map_data = borders.assign(exposure=borders["iso3"].map(values))
    map_data.plot(column="exposure", cmap="RdYlBu_r", legend=True, ax=ax,
                  missing_kwds={"color": "lightgrey"}, edgecolor="white", linewidth=0.3)

    # top 5 countries, plus Belgium for comparison
    top5 = med.nlargest(5).index.tolist()
    if "Belgium" not in top5:
        top5.append("Belgium")

    if show_boxes:
        for name in top5:
            iso = country_code(name)
            match = map_data[map_data["iso3"] == iso]
            if match.empty:
                continue

            point = match.geometry.representative_point().iloc[0]
            dx, dy = COUNTRY_OFFSETS.get(name, (0, 0))
            color = "red" if name == "Belgium" else "black"

            ax.plot(point.x, point.y, marker="o", color=color, markersize=4, zorder=5)

            short_name = textwrap.fill(name, 14)
            label = f"{short_name}\n{med[name]:.0f} [{low[name]:.0f}–{high[name]:.0f}]"
            ax.annotate(
                label,
                xy=(point.x, point.y),
                xytext=(point.x + dx, point.y + dy),
                fontsize=5.5, ha="center", va="center",
                arrowprops=dict(arrowstyle="-", color=color, lw=0.6),
                bbox=make_bbox(edgecolor=color, alpha=0.88, pad=1.0),
                zorder=6,
            )

    ax.set_title(HAZARD_NAMES[hazard])
    ax.axis("off")


def plot_regional_maps(ds_regional, regions, fig_dir):
    """Regional maps without and with call-out boxes. Returns both figures."""
    fig_plain = plot_exposure_grid(
        ds_regional, draw_region_map,
        "Additional exposure for people born in 2025 (median)",
        save_path=fig_dir / "question8_regional_exposure_2025_noboxes.png",
        ds_regional=ds_regional, regions=regions, show_boxes=False,
    )
    fig_boxes = plot_exposure_grid(
        ds_regional, draw_region_map,
        "Additional exposure for people born in 2025 (median and 90% CI)",
        save_path=fig_dir / "question10_regional_exposure_2025.png",
        ds_regional=ds_regional, regions=regions, show_boxes=True,
    )
    return fig_plain, fig_boxes


def plot_country_maps(ds_countries, borders, fig_dir):
    """Country maps without and with call-out boxes. Returns both figures."""
    fig_plain = plot_exposure_grid(
        ds_countries, draw_country_map,
        "Additional exposure for people born in 2025 (median)",
        save_path=fig_dir / "question9_country_exposure_2025_noboxes.png",
        ds_countries=ds_countries, borders=borders, show_boxes=False,
    )
    fig_boxes = plot_exposure_grid(
        ds_countries, draw_country_map,
        "Additional exposure for people born in 2025 "
        "(Top 5 countries and Belgium for comparison, with median and 90% CI)",
        save_path=fig_dir / "question10_country_exposure_2025.png",
        ds_countries=ds_countries, borders=borders, show_boxes=True,
    )
    return fig_plain, fig_boxes


# ----------------------------------------------------------------------------
# 4.4 Intergenerational inequity
# ----------------------------------------------------------------------------
def cohort_values(ds, hazard, region, cohorts=COHORTS):
    """Median and error-bar lengths (below, above) for one hazard and one region."""
    data = ds.sel(birth_years=cohorts, extreme=hazard, region=region)
    med = data["median_val"].values.squeeze()
    low = data["ci_lower"].values.squeeze()
    high = data["ci_upper"].values.squeeze()
    return med, [med - low, high - med]


def plot_cohorts_by_hazard(ds, region="World", cohorts=COHORTS, save_path=None):
    """Bar plot of the birth cohorts, one panel per hazard."""
    fig, axes = plt.subplots(2, 3, figsize=(15, 8), constrained_layout=True)

    for ax, hazard in zip(axes.flat, ds["extreme"].values):
        med, yerr = cohort_values(ds, hazard, region, cohorts)
        labels = [str(year) for year in cohorts]
        ax.bar(labels, med, yerr=yerr, capsize=3, color=COHORT_COLOURS, edgecolor="black")
        ax.set_title(HAZARD_NAMES[hazard])
        ax.set_ylim(bottom=0)
        ax.yaxis.set_major_formatter(EngFormatter())

    fig.supxlabel("Birth year")
    fig.supylabel("People with at least one additional extreme over their lifetime")
    fig.suptitle(f"Exposure caused by the Permian Delaware Tight carbon bomb ({region})\n"
                 "bars = median, error bars = 90% CI")
    if save_path is not None:
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
    return fig


def plot_cohorts_by_region(ds, hazard="heatwavedarea", cohorts=COHORTS, save_path=None):
    """Grouped bars (one group per region, one bar per birth year) for one hazard."""
    table = (ds["median_val"]
             .sel(extreme=hazard, birth_years=cohorts)
             .squeeze()
             .drop_sel(region="World")
             .to_pandas()   # rows = birth years, columns = regions
             .T)            # flip: rows = regions, columns = birth years

    fig, ax = plt.subplots(figsize=(14, 6))
    table.plot.bar(ax=ax, color=COHORT_COLOURS, edgecolor="black", rot=0)
    ax.yaxis.set_major_formatter(EngFormatter())
    ax.set_xlabel("")
    ax.set_ylabel("People with at least one additional extreme")
    ax.set_title(f"{HAZARD_NAMES[hazard]}: additional exposure by region and birth year (median)")
    ax.legend(title="Birth year")
    fig.tight_layout()
    if save_path is not None:
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
    return fig


# ----------------------------------------------------------------------------
# 4.5 Sample summary (Task 13)
# ----------------------------------------------------------------------------
def plot_sample_summary(ds, region="World", birth_year=2025, save_path=None):
    """Summary of the samples for one region and one birth year, one panel per hazard.

    Each panel shows the mean (circle), the median (diamond) and the 90% CI (orange line).
    Returns the figure and a table (pandas DataFrame) with mean, std, median,
    CI lower, CI upper and number of samples for every hazard.
    """
    fig, axes = plt.subplots(2, 3, figsize=(15, 8), constrained_layout=True)
    stats = {}

    for ax, hazard in zip(axes.flat, ds["extreme"].values):
        point = ds.sel(extreme=hazard, region=region, birth_years=birth_year)
        mean, std, median, low, high, n = (
            point[v].values.item() for v in
            ["mean_val", "std_val", "median_val", "ci_lower", "ci_upper", "n_samples"]
        )
        label = HAZARD_NAMES[hazard]

        ax.hlines(0, low, high, color="orange", linewidth=5, label="90% CI")
        ax.plot(mean, 0, "o", color="#6baed6", markersize=8, label="Mean")
        ax.plot(median, 0, "D", color="black", markersize=7, label="Median")
        ax.set_title(label)
        ax.set_yticks([])
        ax.xaxis.set_major_formatter(EngFormatter())

        stats[label] = {"mean": mean, "std": std, "median": median,
                        "CI lower": low, "CI upper": high, "n_samples": n}

    axes.flat[0].legend()
    fig.supxlabel("People with at least one additional extreme over their lifetime")
    fig.suptitle(f"Sample summary, born in {birth_year} ({region})")
    if save_path is not None:
        fig.savefig(save_path, dpi=300, bbox_inches="tight")

    return fig, pd.DataFrame(stats).T.round(0)


# ----------------------------------------------------------------------------
# Main function: runs everything in the order of the notebook
# ----------------------------------------------------------------------------
def carbon_bombs_analysis(show_plots=True):
    """Run the complete analysis.

    show_plots : if True, all figures are shown on screen at the end
                 (they are always saved in the figures/ folder).
    """
    # 0. setup
    data_dir, fig_dir = get_project_dirs()

    # 1. data pre-processing
    print("1. Building the carbon bombs dataset ...")
    ds_carbon_bombs = build_carbon_bombs_dataset(data_dir, save_path=data_dir)
    print(ds_carbon_bombs)

    # 2. the 20 largest carbon bombs
    print("2. Plotting the 20 largest carbon bombs ...")
    plot_top_carbon_bombs(ds_carbon_bombs, n_top=20,
                          save_path=fig_dir / "top20_carbon_bombs.png")

    # 3. exploring the dataset
    print("3. Exploring the dataset by fuel and by country ...")
    summary = summarise_by_fuel(ds_carbon_bombs)
    plot_overview_by_fuel(summary, save_path=fig_dir / "carbon_bombs_overview_by_fuel.png")
    plot_fuel_and_country_rankings(ds_carbon_bombs, fig_dir)

    # 4.1 birth cohort datasets
    print("4.1 Combining the yearly birth cohort files ...")
    build_birth_cohort_datasets(data_dir)

    # 4.2 / 4.3 maps
    print("4.2 / 4.3 Drawing the regional and country maps ...")
    ds_regional, ds_countries, borders, regions = load_exposure_data(data_dir)
    plot_regional_maps(ds_regional, regions, fig_dir)
    plot_country_maps(ds_countries, borders, fig_dir)

    # 4.4 intergenerational inequity
    print("4.4 Comparing birth cohorts ...")
    plot_cohorts_by_hazard(ds_regional, region="World",
                           save_path=fig_dir / "question12_cohorts_by_hazard_world.png")
    plot_cohorts_by_region(ds_regional, hazard="heatwavedarea",
                           save_path=fig_dir / "question12_cohorts_by_region_heatwave.png")

    # 4.5 sample summary (Task 13)
    print("4.5 Summarising the samples (World, born in 2025) ...")
    _, sample_table = plot_sample_summary(
        ds_regional, region="World", birth_year=2025,
        save_path=fig_dir / "question13_sample_distribution_world_2025.png")
    print(sample_table)

    print(f"Done. Figures saved in {fig_dir}")
    if show_plots:
        plt.show()


if __name__ == "__main__":
    carbon_bombs_analysis()

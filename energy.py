"""Group 23 task 4: historical NEPRA anchor + stylised future Pakistan heat/energy model.

Empirical: ONLY the externally sourced FY2020–FY2024 NEPRA series in data/*.csv.
Projected 2030–2050 values: conditional SCENARIO results, NOT forecasts or a full IAM.
The study cities do not represent Pakistan's national load-weighted cooling climate.
The two separate historical system peaks are NON-COINCIDENT; their sum is a proxy.

Units: electricity GWh/TWh; installed nameplate MW/GW; power GW; CDD18 in
°C-day; emissions MtCO2 = TWh * tonnes/MWh; cost USD/MWh (assumed).
"""
from __future__ import annotations
from dataclasses import dataclass, replace
from pathlib import Path
import math
import numpy as np
import pandas as pd
from scipy.optimize import linprog

SOURCE = "https://www.nepra.org.pk/publications/State%20of%20Industry%20Reports/State%20of%20Industry%20Report%202024.pdf"
TECHS = ("hydro", "thermal", "nuclear", "renewable_nonhydro")
SSPS = ("ssp126", "ssp245", "ssp370", "ssp585")
ENERGY_POLICIES = ("constrained", "current_trends", "accelerated")
YEAR_END = 2050
BASE_YEAR = 2024

# Completely assumed climate CDD RATIOS for offline reproducibility, not real NEX outputs.
# 2050 values are stress-test assumptions; 2024 is 1.0 by definition.
ASSUMED_CDD_2050 = {
    "ssp126": (1.12, 1.25), "ssp245": (1.22, 1.48),
    "ssp370": (1.32, 1.63), "ssp585": (1.45, 1.83),
}
# 2050 nameplate capacity multipliers relative to NEPRA FY2024; NEVER policy commitments.
CAPACITY_MULTIPLIERS_2050 = {
    "constrained": {"hydro": 1.3, "thermal": 1.3, "nuclear": 1.3, "renewable_nonhydro": 2.5},
    "current_trends": {"hydro": 1.8, "thermal": 1.2, "nuclear": 2.0, "renewable_nonhydro": 8.0},
    "accelerated": {"hydro": 2.0, "thermal": 0.9, "nuclear": 2.0, "renewable_nonhydro": 15.0},
}
STORAGE_FIRM_GW_2050 = {"constrained": 2.0, "current_trends": 7.0, "accelerated": 15.0}
NONCOOL_GROWTH_SSP = {"ssp126": .020, "ssp245": .025, "ssp370": .015, "ssp585": .030}

# Technology-specific annual energy-availability assumptions for FUTURE model years
ANNUAL_AVAILABILITY = {"hydro": .43, "thermal": .42, "nuclear": .74, "renewable_nonhydro": .27}
# A one-number "firm" contribution is an approximation, not an adequacy study
PEAK_FIRM_CREDIT = {"hydro": .55, "thermal": .70, "nuclear": .85, "renewable_nonhydro": .10}
VARIABLE_COST_USD_MWH = {"hydro": 35., "thermal": 85., "nuclear": 70., "renewable_nonhydro": 32.}
DIRECT_EMISSIONS_T_PER_MWH = {"hydro": 0., "thermal": .70, "nuclear": 0., "renewable_nonhydro": 0.}


@dataclass(frozen=True)
class Parameters:
    """All uncertainty parameters are assumptions; ranges are not confidence intervals."""
    baseline_cooling_fraction: float = .15
    cooling_access_multiplier_2050: float = 1.7
    cooling_efficiency_gain_2050: float = .25
    annual_cdd_elasticity: float = .80
    peak_cooling_share: float = .30
    peak_cdd_elasticity: float = 1.10
    peak_energy_scaling: float = .85
    noncool_growth_multiplier: float = 1.0
    storage_firm_multiplier: float = 1.0
    capital_cost_not_modelled: bool = True


def read_history(path: str | Path) -> pd.DataFrame:
    """Read published NEPRA tabulation and fail when identities or years are inconsistent."""
    d = pd.read_csv(path)
    need = ["fy_end", "net_generation_gwh", "hydro_gwh", "thermal_gwh", "nuclear_gwh",
            "renewable_nonhydro_gwh", "imports_gwh", "installed_mw", "hydro_mw",
            "thermal_mw", "nuclear_mw", "renewable_nonhydro_mw", "cppag_peak_mw", "ke_peak_mw", "cppag_retail_sales_gwh", "ke_retail_sales_gwh"]
    if set(need) - set(d.columns):
        raise ValueError(f"Missing columns: {sorted(set(need)-set(d.columns))}")
    if d.fy_end.astype(int).tolist() != list(range(2020, 2025)):
        raise ValueError("Expected exactly one observation per FY2020–FY2024")
    if d[need[1:]].isna().any().any() or (d[need[1:]] < 0).any().any():
        raise ValueError("Unexpected negative/missing historical quantities")
    generation_components = [t + "_gwh" for t in TECHS] + ["imports_gwh"]
    capacity_components = [t + "_mw" for t in TECHS]
    # NEPRA individually rounded GWh sums can differ by 0.01 GWh.
    if not np.allclose(d[generation_components].sum(axis=1), d.net_generation_gwh, rtol=0, atol=.03):
        raise ValueError("NEPRA generation sub-totals fail reconciliation")
    if not np.allclose(d[capacity_components].sum(axis=1), d.installed_mw, rtol=0, atol=1):
        raise ValueError("NEPRA installed-capacity sub-totals fail reconciliation")
    d["net_generation_twh"] = d.net_generation_gwh / 1000
    d["retail_electricity_sales_twh"] = (d.cppag_retail_sales_gwh + d.ke_retail_sales_gwh)/1000
    if (d.retail_electricity_sales_twh >= d.net_generation_twh).any():
        raise ValueError("Retail sales should not exceed net generation in NEPRA record")
    d["capacity_gw"] = d.installed_mw / 1000
    d["noncoincident_peak_sum_gw"] = (d.cppag_peak_mw + d.ke_peak_mw) / 1000
    d["peak_sum_is_coincident"] = False
    return d


def baseline_record(history: pd.DataFrame) -> pd.Series:
    return history.loc[history.fy_end == BASE_YEAR].iloc[0]


def progress(year: int) -> float:
    if not BASE_YEAR <= year <= YEAR_END:
        raise ValueError("This Task 4 model covers 2024–2050 only; do not extrapolate to 2100")
    return (year - BASE_YEAR) / (YEAR_END - BASE_YEAR)


def cdd_ratio_offline_assumption(ssp: str, year: int) -> dict:
    """Transparent fallback ONLY for offline model demonstration."""
    if ssp not in ASSUMED_CDD_2050:
        raise ValueError(f"Unknown SSP {ssp}")
    p = progress(year)
    rannual, rpeak = ASSUMED_CDD_2050[ssp]
    return {"annual_cdd18_ratio": 1+p*(rannual-1),
            "peakday_cdd18_ratio": 1+p*(rpeak-1),
            "cdd_basis": "ASSUMED_STRESS_TEST_NOT_OBSERVED"}


def load_cdd_ratios_csv(path: Path) -> pd.DataFrame:
    """Accept CDD ratios derived externally from actual Task 2 climate data.

    File columns: scenario,year,annual_cdd18_ratio,peakday_cdd18_ratio,cdd_basis
    Optional: model (CMIP6 member). No implicit averaging of climate model members.
    The climate index is for the specified sites, not a nationally weighted exposure.
    """
    d = pd.read_csv(path)
    need = {"scenario", "year", "annual_cdd18_ratio", "peakday_cdd18_ratio", "cdd_basis"}
    if not need.issubset(d):
        raise ValueError(f"CDD input missing {need-set(d.columns)}")
    if d.duplicated(["scenario", "year"] + (["model"] if "model" in d else [])).any():
        raise ValueError("Duplicate CDD rows")
    for key in ("annual_cdd18_ratio", "peakday_cdd18_ratio"):
        if not np.isfinite(d[key]).all() or not d[key].gt(0).all():
            raise ValueError(f"Invalid CDD ratio: {key}")
    if d.cdd_basis.isna().any() or d.cdd_basis.astype(str).str.strip().eq("").any():
        raise ValueError("CDD basis cannot be empty")
    return d


def get_cdd(ssp: str, year: int, cdd_data: pd.DataFrame | None = None) -> dict:
    if cdd_data is None:
        return cdd_ratio_offline_assumption(ssp, year)
    # For a complete climate ensemble, user must choose model before running energy dispatch;
    # silently averaging four members would hide uncertainty.
    hit = cdd_data.loc[(cdd_data.scenario == ssp) & (cdd_data.year == year)]
    if len(hit) != 1:
        raise ValueError(f"Expected one CDD scenario-year; got {len(hit)} for {ssp} {year}. Select a model or aggregate explicitly")
    return hit.iloc[0][["annual_cdd18_ratio","peakday_cdd18_ratio","cdd_basis"]].to_dict()


def electricity_demand(ssp: str, year: int, history: pd.DataFrame,
                       params: Parameters=Parameters(), cdd_data: pd.DataFrame | None=None) -> dict:
    """Gross generation-equivalent energy demand (TWh), not measured retail consumption."""
    base = baseline_record(history)
    cdd = get_cdd(ssp,year,cdd_data)
    p = progress(year)
    t = year - BASE_YEAR
    noncool_growth = (1+NONCOOL_GROWTH_SSP[ssp]*params.noncool_growth_multiplier)**t
    base_energy_twh = float(base.net_generation_twh)
    uptake = 1+p*(params.cooling_access_multiplier_2050-1)
    efficiency = 1 + p*params.cooling_efficiency_gain_2050
    cdd_load = float(cdd["annual_cdd18_ratio"])**params.annual_cdd_elasticity
    noncool = base_energy_twh*(1-params.baseline_cooling_fraction)*noncool_growth
    cool = base_energy_twh*params.baseline_cooling_fraction*noncool_growth*uptake*cdd_load/efficiency
    annual = noncool + cool
    # Base point exactly equals FY2024 net generation; CDD peaks change it only after 2024.
    peak_base = float(base.noncoincident_peak_sum_gw)*(annual/base_energy_twh)**params.peak_energy_scaling
    # Anomaly relative to the changed annual CDD avoids counting annual heat-demand growth twice.
    hw_excess = max(0.,float(cdd["peakday_cdd18_ratio"])-float(cdd["annual_cdd18_ratio"]))
    hw_uplift_fraction = params.peak_cooling_share*params.peak_cdd_elasticity*hw_excess
    return {"scenario":ssp,"year":year,"annual_demand_generation_equivalent_twh":annual,
            "noncooling_twh":noncool,"cooling_twh":cool,
            "annual_cdd18_ratio":float(cdd["annual_cdd18_ratio"]),
            "peakday_cdd18_ratio":float(cdd["peakday_cdd18_ratio"]),
            "cdd_basis":str(cdd["cdd_basis"]),
            "peak_without_extra_heatwave_gw":peak_base,
            "heatwave_peak_uplift_gw":peak_base*hw_uplift_fraction,
            "summer_peak_screen_gw":peak_base*(1+hw_uplift_fraction),
            "peak_is_noncoincident_proxy": True,
            "base_fy_2024_peak_proxy_gw":float(base.noncoincident_peak_sum_gw),
            "fy2024_observed_retail_sales_twh":float(base.retail_electricity_sales_twh),
            "future_retail_sales_twh_if_2024_sales_to_generation_ratio_constant":annual*float(base.retail_electricity_sales_twh/base.net_generation_twh),
            "projections_are_stylised": year>BASE_YEAR}


def capacity_gw(history:pd.DataFrame, policy: str,year:int) -> dict:
    if policy not in CAPACITY_MULTIPLIERS_2050:
        raise ValueError(policy)
    b=baseline_record(history)
    p=progress(year)
    return {tech:float(b[f"{tech}_mw"])/1000*(1+p*(CAPACITY_MULTIPLIERS_2050[policy][tech]-1)) for tech in TECHS}


def energy_dispatch(ssp: str, policy: str, year: int, history: pd.DataFrame,
                    params: Parameters=Parameters(), cdd_data: pd.DataFrame | None=None) -> dict:
    """Cost-minimising annual dispatch with availability caps, NOT full capacity expansion.

    2024 is a HISTORICAL BYPASS using observed generation, because a generic least-cost
    LP cannot reproduce historical technology dispatch without additional constraints.
    """
    d=electricity_demand(ssp,year,history,params,cdd_data)
    b=baseline_record(history)
    cap=capacity_gw(history,policy,year)
    if year==BASE_YEAR:
        generated={tech:float(b[f"{tech}_gwh"])/1000 for tech in TECHS}
        generated["imports"] = float(b["imports_gwh"])/1000
        # Report published rounded aggregate, not rounded sum of components.
        unserved = 0.
        actual_total = float(b.net_generation_twh)
        dispatch_mode="OBSERVED_NEPR A_NET_GENERATION".replace(" ", "")
    else:
        # Installed GW × 8760 hours/yr × observed/assumed availability; TWh = /1000
        annual_limits = np.array([cap[t]*8.76*ANNUAL_AVAILABILITY[t] for t in TECHS])
        c=np.array([VARIABLE_COST_USD_MWH[t] for t in TECHS]+[3000.])
        A_eq=np.ones((1,len(TECHS)+1)); b_eq=np.array([d["annual_demand_generation_equivalent_twh"]])
        A_ub=np.eye(len(TECHS),len(TECHS)+1)
        res=linprog(c,A_ub=A_ub,b_ub=annual_limits,A_eq=A_eq,b_eq=b_eq,bounds=(0,None),method="highs")
        if not res.success:
            raise RuntimeError(res.message)
        generated={t:float(res.x[i]) for i,t in enumerate(TECHS)}
        generated["imports"]=0.  # explicit assumption; not imported supply scenario
        unserved=float(res.x[-1]); actual_total=sum(generated.values())
        dispatch_mode="STYLISED_LP_ANNUAL_DISPATCH"
    firm=sum(cap[t]*PEAK_FIRM_CREDIT[t] for t in TECHS)
    storage=STORAGE_FIRM_GW_2050[policy]*progress(year)*params.storage_firm_multiplier
    firm += storage
    peak=d["summer_peak_screen_gw"]
    row={**d,"energy_policy":policy,"generation_twh":actual_total,
         "unserved_twh":unserved,"firm_capacity_screen_gw":firm,
         "storage_capacity_credit_gw":storage,
         "firm_peak_gap_screen_gw":max(0.,peak-firm),
         "peak_firm_reserve_margin_fraction":(firm-peak)/peak,
         "dispatch_mode":dispatch_mode,
         "direct_operational_emissions_mtco2_assumed_factor":generated["thermal"]*DIRECT_EMISSIONS_T_PER_MWH["thermal"]}
    for tech in TECHS:
        row[f"capacity_{tech}_gw"]=cap[tech]
        row[f"generation_{tech}_twh"]=generated[tech]
    row["generation_imports_twh"]=generated["imports"]
    return row

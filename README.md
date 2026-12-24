# Heatwaves and the Limits of the Human Body

Group 23 · ENV462 / ENGG562 · LUMS · December 2026

Offline reproduction of the eight-page reevaluated paper. The main historical finding is that Sibi leads in days reaching 40°C while Jacobabad leads in hours reaching a pressure-aware wet bulb of 28°C. Future comparisons cover daily maximum air temperature across four cities, four models, four pathways and three windows.

## Run from this directory

Use an existing Python 3.11 environment with the versions in requirements.txt. The verification run used Python 3.11.1 on Windows. These commands need no account, API keys or network.

```sh
python -c "from reproduce import verify; verify()"
python -m pytest -q -p no:cacheprovider
python reproduce.py
```

The first command checks all 15 data files against SHA256SUMS. The tests run the workflow in a temporary folder. The last command writes to results/ and replaces files with matching names there. For a new output directory, substitute a fresh path in this command.

```sh
python -c "from pathlib import Path; from reproduce import main; main(Path('run_01'))"
```

## Reading the outputs

| Paper location | Calculation | Files under the output directory |
|---|---|---|
| Figure 1 and Finding 1 | reproduce.history, climate.py, metrics.py and plots.plot_historical | history.csv and four_city_historical_heat_exposure.png |
| Table 1 | reproduce.projections and models_from_csv | models.csv and table.csv, covering 16 city and pathway pairs with three values each |
| Figures 2 and 3 | reproduce.projections and plots.plot_scenarios | scenarios.csv, climate_2050_model_spread.png and climate_decadal_trajectories.png |
| Finding 3 | reproduce.history | below40_hi103 in history.csv counts high heat-index days below 40°C |
| Table 2 | Author recommendations drawn from policy review | No computed output or intervention-effect estimate |
| Finding 4 | reproduce.context and energy.energy_dispatch | ages.csv and energy.csv |
| External mortality paragraph | reproduce.main selects the published regional rates | cil_rates.csv |

Figure 1 plots annual exceedance days. The paper also discusses wet-bulb hours, reported separately in history.csv. The two projection graphics are new implementations of the final figures using the same metrics. Their original plotting source was unavailable. Layout, fonts and PNG bytes can differ.

## Numerical checks and limits

- test_results.py compares 768 model metric rows against an archived reference within 0.00001 absolute tolerance, checks the 192 groups, and checks all 48 displayed Table 1 cells. The reference and transcription are test fixtures. Neither drives the results.
- The paper uses annual averages. Calculate the four-model medians after reading the saved model CSV, then format to two decimals. Rounding an already aggregated CSV can change Faisalabad SSP1-2.6 heatwave days from 13.73 to 13.72 and Sibi SSP3-7.0 very hot days from 42.43 to 42.42.
- Other checks cover model calendars, local daylight-saving transitions, provenance records, historical thresholds, census percentages, energy, CIL rates and figure production. For image review, compare the relationships and scales with the final paper. The figure file-size test alone cannot establish visual accuracy.
- The original portable archive yielded 60 passes, one failure and nine setup errors. It lacked data/nepra_fy2020_2024.csv and data/references/city_population_2023.csv. A separate copy supplemented from the workspace passed all 70 legacy tests. That broader suite includes old acquisition and health workflows. This release uses the final district census calculation, so the older city-proper population file and its tests are excluded. The historical and energy inputs needed for the paper are included.
- Calculations start at processed records. This package does not replicate raw downloads, reparse the PBS workbooks or NEPRA report, independently fit a mortality model, verify source websites, reproduce policy judgements or evaluate health interventions. Daily Tmax alone cannot establish future humidity exposure. The energy case is a sensitivity analysis with assumed parameters.

See [Sources and release limits](SOURCES.md) before redistributing data.

## Credits and AI disclosure

The paper lists Alisha Baba, Tayyiba Shafiq, Sanjay Kumar, Muhammad Siddique and Umer Mahmood. It describes proposed responsibilities awaiting individual confirmation. Muhammad Siddique's proposed remit covers population vulnerability, published mortality evidence and health-surveillance limitations. Tayyiba Shafiq's remit concerns scenario literature and interpretation. Umer Mahmood's concerns adaptation policy, editing and coordination. No individual coding authorship is claimed.

The paper discloses ChatGPT and Codex assistance with code, public-source retrieval, figures, checks and editing, and a Claude draft review. Codex also helped curate this offline release, write the new projection plots and tests, and compare the final paper with the outputs. The calculations use existing records. Missing observations were not generated.

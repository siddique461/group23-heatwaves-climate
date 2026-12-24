# Sources and release limits

The analysis follows Group23_FINAL_Reevaluated_SUBMIT_AFTER_PR.pdf, the eight-page December 2026 version. The paper records 24 December 2026 access dates for several sources. Those dates come from the paper. This local audit did not contact any provider.

## Data lineage

| Staged files | Origin and transformations |
|---|---|
| data/Karachi.csv.gz, Faisalabad.csv.gz, Jacobabad.csv.gz, Sibi.csv.gz | Lossless compression of the four project ERA5 input CSVs. The original workspace stored the first two in data/era5_land and the others in data/four_city/<city>/data/era5_land. Source identifiers and 160 archived response hashes are in history_sources.csv. |
| data/245.csv.gz | ssp245_release/daily.csv.gz includes 1995–2014 historical records shared across pathways and SSP2-4.5 daily Tmax. |
| data/126.csv.gz, 370.csv.gz, 585.csv.gz | The respective ssp126_release, ssp370_release and ssp585_release future.csv.gz files. Daily maximum temperature is in kelvin. |
| data/sources.csv | ssp370_release/combined_manifest.csv. Original provider URLs, paths relative to the acquisition archive, calendars by record count and 2,240 point-year hashes. The remote files and raw cache are outside this release. |
| data/reference.csv | ssp370_release/all_comparisons.csv, also present in the downloaded package under data_processed. Used only for regression checks. |
| data/paper_table.csv | Transcription extracted from the 16 rows of Table 1 in the eight-page PDF for tests. |
| data/census.csv | outputs/heat_vulnerability_census_districts.csv. The earlier heat_vulnerability_audit.py extracted 2023 PBS Table 4 using three district workbooks. The source_url, sha256, sheet and district_header_row fields identify the inputs. The temporary audit regenerated the same file from the workbooks. |
| data/nepra.csv | outputs/energy_nepra_validated.csv, the validated FY2020–24 extract from NEPRA State of Industry Report 2024, tables 4, 7 and 54. Original input data/nepra_fy2020_2024.csv was available for the legacy test rerun. |
| data/cil_regions.csv | Code_and_Data_For_PR/external_sources/CIL_2026_Pakistan_regions_verified_excerpt.csv. This excerpt contains eight published rates with regional IDs, scenario and origin URLs. |

SHA256SUMS covers the staged files under data/. Verifying those bytes cannot verify absent raw responses, upstream corrections or their licences.

## Interpretation and external references

- [Open-Meteo historical weather](https://open-meteo.com/en/docs/historical-weather-api) supplied ERA5-Land temperature and dew point and separate ERA5 surface pressure. The code uses UTC timestamps, local Asia/Karachi days and 23/25-hour daylight-saving transitions. The study counts runs of three or more days at or above the May–September historical 95th percentile. [WPC heat-index method](https://www.wpc.ncep.noaa.gov/html/heatindex_equation.shtml) is applied with the project's reporting domain. Counts omit unclassified hours.
- [NASA NEX-GDDP-CMIP6](https://www.nccs.nasa.gov/data-collections/nex-gddp-cmip6/) provides ACCESS-CM2, CanESM5, MIROC6 and MRI-ESM2-0 simulations. Each model and city uses its own historical reference. CanESM5 retains its no-leap calendar. The windows are 2026–35, 2036–45 and 2046–55. Ranges describe four models, not confidence intervals. All changes are conditional projections.
- PBS district counts are summed over All localities, including seven districts for Karachi. Geographic and time boundaries differ from the weather points and CIL regions. Do not multiply the regional rates by these counts or sum rates across Karachi.
- [Climate Impact Lab's March 2026 release](https://github.com/ClimateImpactLab/data-adaptation-report-mortality) supplies net annual mortality rate changes per 100,000 for 2040–59 versus 2001–10 under approximately 3°C warming by 2100 and SSP2 v1.1 demographics. No local deaths were observed or simulated by this workflow.
- [NEPRA 2024](https://www.nepra.org.pk/publications/State%20of%20Industry%20Reports/State%20of%20Industry%20Report%202024.pdf) anchors the separate 2050 SSP2-4.5-labelled current-trends stress test. SciPy HiGHS solves annual dispatch with assumed parameters. The post-solve firm-peak gap uses a proxy from two non-coincident peaks. Zero annual unmet energy does not demonstrate hourly adequacy.
- Table 2 is a qualitative synthesis. Relevant paper citations include [Karachi 2017](https://www.ghhin.org/wp-content/uploads/HeatwaveManagementPlan.pdf), [Ahmedabad 2019](https://www.nrdc.org/sites/default/files/ahmedabad-heat-action-plan-2019.pdf) and [Pakistan's National Adaptation Plan](https://unfccc.int/documents/631045). No activation logs or observed effects are included.

## Review before public distribution

No open licence is asserted for the group code or third-party datasets. Confirm team permission and the applicable redistribution, attribution and derivative-data terms for Open-Meteo, Copernicus ERA5 and ERA5-Land, NASA and the contributing CMIP6 models, PBS, NEPRA and CIL. The CIL URLs use a mutable main branch and the excerpt does not identify an immutable upstream revision. Check the source-specific notices and mapping before redistribution. The original manuscript, raw caches, provider workbooks and PDF figures are excluded. The two new projection plots draw on the calculated data.

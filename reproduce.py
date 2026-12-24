"""Run from the repository root with Python 3.11."""
from hashlib import sha256
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
import climate as c
import energy
import plots
from metrics import heat_index_f, tmax_metrics

DATA = Path('data')


def verify():
    for line in Path('SHA256SUMS').read_text().splitlines():
        digest, name = line.split()
        if sha256(Path(name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Input checksum mismatch: {name}')


def history():
    rows = {}
    expected = c.expected_local_hour_counts('1995-01-01', '2014-12-31')
    for city in plots.cities:
        df = c.read_era5_standard_csv(DATA / f'{city}.csv.gz')
        df = df[df.date.dt.year.between(1995, 2014)].copy()
        if not df.groupby('date').utc.nunique().equals(expected) or not df.city.eq(city).all():
            raise ValueError(city)
        df['hi'] = heat_index_f(df.temperature_c, df.relative_humidity_pct)
        daily = df.groupby('date').agg(tmax_used_c=('temperature_c','max'),
                                       hi=('hi','max'), wb=('wetbulb_pressure_c','max')).reset_index()
        threshold = daily.loc[daily.date.dt.month.between(5,9),'tmax_used_c'].quantile(.95)
        row = tmax_metrics(daily, threshold)
        del row['mean_tmax_c']
        for level in (28,30):
            row[f'wetbulb_c_ge{level}_days'] = (daily.wb >= level).sum()
        for level in (90,103):
            row[f'heatindex_f_ge{level}_days'] = (daily.hi >= level).sum()
        row['wetbulb_hours'] = (df.wetbulb_pressure_c >= 28).sum()
        row['below40_hi103'] = ((daily.hi >= 103) & (daily.tmax_used_c < 40)).sum()
        rows[city] = row
    return pd.DataFrame(rows).T.rename_axis('city') / 20


def projections(out):
    daily = pd.concat([pd.read_csv(DATA / f'{tag}.csv.gz', parse_dates=['date'],
                                  float_precision='round_trip') for tag in ('245','585','126','370')])
    data = {}
    for (model, scenario, city, year), group in daily.groupby(
            ['model','scenario','city',daily.date.dt.year]):
        v = group.set_index('date').tasmax_K
        if not v.index.equals(c.expected_nasa_dates(model, year)) or not np.isfinite(v).all():
            raise ValueError((model, scenario, city, year))
        data[model,scenario,city,year] = v - 273.15
    if len(data) != 2240:
        raise ValueError('Expected 2,240 complete point-years')
    rows = []
    for model, city in product(c.MODELS, plots.cities):
        def period(scenario, years):
            return [data[model,scenario,city,y] for y in years]

        base = period('historical',range(1995,2015))
        b = pd.concat(base)
        threshold = b[b.index.month.isin(range(5,10))].quantile(.95)

        def means(series):
            return pd.DataFrame([tmax_metrics(v.rename('tmax_used_c').reset_index(), threshold)
                                 for v in series]).mean()

        ref = means(base)
        for scenario, window in product(c.SSPS, plots.windows):
            future = means(period(scenario,range(window-4,window+6)))
            for key in plots.metrics:
                rows.append([model,city,scenario,window,key,ref[key],future[key],future[key]-ref[key]])
    results = pd.DataFrame(rows,columns='model city scenario window metric baseline future change'.split())
    # Match the publication pipeline's CSV boundary before calculating medians.
    results.to_csv(out/'models.csv', index=False)
    saved = pd.read_csv(out/'models.csv')
    stats = saved.groupby(['city','window','metric','scenario']).change.agg(['median','min','max']).unstack()
    stats.columns = [f'{stat}_{ssp[3:]}' for stat,ssp in stats.columns]
    return results, stats.reset_index()


def context():
    census = pd.read_csv(DATA/'census.csv')
    ages = census[census.locality == 'All localities'].groupby(
        ['study_city','age_group']).population.sum().unstack()
    ages['under18_pct'] = 100*(ages['0-4'] + ages['5-17']) / ages.sum(axis=1)
    ages['older_pct'] = 100*ages['65+'] / ages[['0-4','5-17','18-64','65+']].sum(axis=1)
    run = energy.energy_dispatch('ssp245','current_trends',2050,energy.read_history(DATA/'nepra.csv'))
    return ages, pd.Series(run)


def models_from_csv(out):
    # The final Table 1 reports three metrics and all four scenarios for 2046–55.
    records = pd.read_csv(out/'models.csv')
    medians = records[records.window == 2050].groupby(['city','scenario','metric']).change.median()
    order = pd.MultiIndex.from_product([plots.cities, c.SSPS], names=['city','scenario'])
    return medians.unstack().loc[order, ['mean_tmax_c','days_ge40c','heatwave_days']]


def main(out=Path('results')):
    verify()
    out.mkdir(exist_ok=True)
    h = history()
    ages, run = context()
    models, stats = projections(out)
    h.to_csv(out/'history.csv')
    ages.to_csv(out/'ages.csv')
    run.to_csv(out/'energy.csv')
    stats.to_csv(out/'scenarios.csv',index=False)
    table = models_from_csv(out)
    table.to_csv(out/'table.csv', float_format='%.2f')
    cil = pd.read_csv(DATA/'cil_regions.csv')
    rates = cil.set_index('region_label').change_net_deaths_per_100000
    rates.to_csv(out/'cil_rates.csv')
    plots.plot_historical(h,out/'four_city_historical_heat_exposure.png')
    plots.plot_scenarios(stats,out)
    return h, ages, run, models, stats


if __name__ == '__main__':
    main()

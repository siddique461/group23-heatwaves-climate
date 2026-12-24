import numpy as np
import pandas as pd
import pytest
import reproduce as r


@pytest.fixture(scope='module')
def replay(tmp_path_factory):
    out = tmp_path_factory.mktemp('results')
    return out, r.main(out)


def test_history(replay):
    h = replay[1][0]
    np.testing.assert_allclose(h[['days_ge40c','days_ge45c','wetbulb_hours','heatwave_days','below40_hi103']],
        [[1,0,7.85,3.45,29.1],[41.15,2.85,21.8,6.6,71.2],
         [93.7,10.55,99.95,5.35,57.15],[102.3,13.95,87.45,5.4,37.45]])
    assert h.loc['Karachi','heatindex_f_ge103_days'] == 29.55


def test_models(replay):
    models = replay[1][3]
    keys = ['model','city','scenario','window','metric']
    ref = pd.read_csv('data/reference.csv').set_index(keys).sort_index()
    actual = models.set_index(keys).sort_index()
    assert len(actual) == 768 and actual.index.is_unique and actual.index.equals(ref.index)
    np.testing.assert_allclose(actual, ref[actual.columns], rtol=0, atol=1e-5)


def test_paper_table_and_ranges(replay):
    out, (_, _, _, _, stats) = replay
    keys = ['city','scenario']
    def read(path):
        return pd.read_csv(path).set_index(keys).sort_index()
    pd.testing.assert_frame_equal(read(out/'table.csv'),read('data/paper_table.csv'))
    s = stats.set_index(['city','window','metric'])
    for city, expected in [('Karachi',[1.43,1.62,2.60,3.30]),('Faisalabad',[29.45,30.40,22.88,46.85])]:
        row = s.loc[city,2050,'days_ge40c']
        np.testing.assert_allclose([row['median_'+x] for x in ['126','245','370','585']],
                                   expected,atol=.00500001,rtol=0)
    sibi = s.loc['Sibi',2050,'mean_tmax_c']
    assert list(sibi[['median_370','min_370','max_370','min_126','max_126','min_585','max_585']].round(2)) == [
        2.37,2.19,3.43,1.05,2.53,2.72,3.87]


def test_context(replay):
    ages, run = replay[1][1:3]
    assert list(ages.loc[['Jacobabad','Sibi'],'under18_pct'].round(2)) == [58.13,55.18]
    assert ages.loc['Karachi','65+'] == 721907
    assert round(ages.loc['Faisalabad','older_pct'],2) == 3.90
    assert round(run.annual_demand_generation_equivalent_twh,2) == 283.96
    assert run.unserved_twh == 0
    assert round(run.firm_peak_gap_screen_gw,2) == 11.97


def test_figures(replay):
    for name in ['four_city_historical_heat_exposure','climate_2050_model_spread','climate_decadal_trajectories']:
        assert (replay[0]/(name+'.png')).stat().st_size > 10000


def test_mortality_excerpt(replay):
    rates = pd.read_csv(replay[0]/'cil_rates.csv').set_index('region_label').iloc[:,0]
    assert len(rates) == 8 and rates.index.is_unique
    k = rates.loc[['Karachi Central','Karachi East','Karachi South','Karachi West','Malir']]
    assert (k.min(), k.max()) == (15.51,21.87)
    assert list(rates.loc[['Jacobabad (Jakobabad in source)','Faisalabad','Sibi']]) == [88.37,80.74,65.19]


def test_coverage_and_ranges(replay):
    _, _, _, models, stats = replay[1]
    assert len(stats) == 48
    assert len(models.groupby(['model','city','scenario','window'])) == 192
    for (city, window, metric, scenario), group in models.groupby(['city','window','metric','scenario']):
        assert set(group.model) == set(r.c.MODELS)
        entry = stats.set_index(['city','window','metric']).loc[city,window,metric]
        actual = [entry[key+'_'+scenario[3:]] for key in ['min','median','max']]
        np.testing.assert_allclose(actual, group.change.agg(['min','median','max']), rtol=0, atol=1e-10)


def test_calendars():
    hours = r.c.expected_local_hour_counts('1995-01-01','2014-12-31')
    assert len(hours) == 7305 and set(hours) == {23,24,25}
    assert len(r.c.expected_nasa_dates('CanESM5', 2040)) == 365
    assert len(r.c.expected_nasa_dates('ACCESS-CM2', 2040)) == 366


def test_provenance():
    records = pd.read_csv('data/sources.csv')
    assert len(records) == 2240 and records.status.eq('validated').all()
    assert not records.duplicated(['model','city','scenario','year']).any()
    for path, count in [('data/history_sources.csv',160),('data/sources.csv',2240)]:
        ledger = pd.read_csv(path)
        assert len(ledger) == count and ledger.sha256.str.fullmatch('[a-fA-F0-9]{64}').all()

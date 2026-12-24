import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from itertools import product
HISTORY = "ERA5-Land temperature and dew point + ERA5 surface pressure via Open-Meteo"
def plot_historical(summary, destination):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4), layout="constrained")
    pairs = [(["days_ge40c", "days_ge45c"], ["≥40°C", "≥45°C"], "Daily maximum air temperature"),
             (["wetbulb_c_ge28_days", "wetbulb_c_ge30_days"], ["≥28°C", "≥30°C"], "Hourly wet bulb"),
             (["heatindex_f_ge90_days", "heatindex_f_ge103_days"], ["≥90°F", "≥103°F"], "Hourly heat index")]
    for ax, (cols, labels, title) in zip(axes, pairs):
        summary[cols].set_axis(labels, axis=1).plot.bar(ax=ax, color=["#167280", "#a9492b"], rot=24)
        ax.set(title=title, xlabel="", ylabel="Mean exceedance days per year")
        ax.grid(axis="y", alpha=.22)
        ax.set_axisbelow(True)
        ax.legend(title="Threshold", frameon=False)
    fig.suptitle(f"Heat exposure, 1995–2014\n{HISTORY}\nHeat-index counts reflect the study reporting domain")
    fig.savefig(destination, dpi=300)
    plt.close(fig)
cities=['Karachi','Faisalabad','Jacobabad','Sibi']
windows=[2030,2040,2050]
metrics=['mean_tmax_c','days_ge40c','days_ge45c','heatwave_days']
pathways = ['126', '245', '370', '585']
colors = ['#2166ac', '#13877c', '#ca881c', '#bf4441']
labels = ['SSP1-2.6', 'SSP2-4.5', 'SSP3-7.0', 'SSP5-8.5']


def plot_scenarios(stats, out):
    """Redraw the paper's two projection figures from computed ensemble statistics."""
    s = stats.set_index(['city', 'window', 'metric'])
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 6), sharey=True)
    fig.subplots_adjust(left=.10, right=.98, bottom=.21, top=.80, wspace=.08)
    for ax, metric, title, unit in zip(
            axes, metrics[:2], ['Mean daily maximum temperature', 'Very hot days (≥40°C)'],
            ['°C', 'days / year']):
        panel = s.loc[[(city, 2050, metric) for city in cities]]
        for j, (tag, label, color) in enumerate(zip(pathways, labels, colors)):
            y = np.arange(4) + (j-1.5)*.17
            ax.hlines(y, panel['min_'+tag], panel['max_'+tag], color=color, lw=2, alpha=.8)
            ax.scatter(panel['median_'+tag], y, label=label, color=color, zorder=3)
        ax.set_yticks(range(4), cities)
        ax.set_xlabel(f'Change ({unit})')
        ax.set_title(title, loc='left', fontweight='bold')
        ax.grid(axis='x', alpha=.17)
        ax.spines[['left','right','top']].set_visible(False)
    fig.suptitle('2046–2055 versus each model’s 1995–2014 baseline', weight='bold', fontsize=16)
    fig.text(.5,.099,'Dots show four-model medians. Lines span the model minimum and maximum.', ha='center')
    fig.legend(*axes[0].get_legend_handles_labels(), loc='lower center', ncol=4, frameon=False)
    fig.savefig(out/'climate_2050_model_spread.png', dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(12, 6.8), sharex=True, sharey=True)
    fig.subplots_adjust(left=.085, right=.98, bottom=.20, top=.84, hspace=.30, wspace=.08)
    for ax, city in zip(axes.flat, cities):
        panel = s.loc[[(city, w, 'mean_tmax_c') for w in windows]]
        for tag, label, color in zip(pathways, labels, colors):
            ax.plot(windows, panel['median_'+tag], 'o-', color=color, label=label, ms=4)
        ax.set_title(city, loc='left', fontweight='bold')
        ax.set_xticks(windows)
        ax.grid(alpha=.17)
        ax.spines[['right','top']].set_visible(False)
    for ax in axes[:,0]:
        ax.set_ylabel('Mean daily Tmax change (°C)')
    fig.suptitle('Projected warming across three decade-centred windows', weight='bold', fontsize=16)
    fig.text(.5,.085,'Four-model medians. Lines connect decadal averages, not annual temperatures.', ha='center')
    fig.legend(*axes[0,0].get_legend_handles_labels(), loc='lower center', ncol=4, frameon=False)
    fig.savefig(out/'climate_decadal_trajectories.png', dpi=180)
    plt.close(fig)

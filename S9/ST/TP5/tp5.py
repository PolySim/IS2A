from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.seasonal import MSTL, seasonal_decompose


def load_data(filename=None):
    if filename is None:
        filename = Path(__file__).resolve().parent / "data.txt"
    with open(filename, "r") as f:
        data = f.readlines()
        res = np.array([int(line.strip()) for line in data])
        f.close()
        return res


def create_range_date(start, end):
    return np.arange(np.datetime64(start), np.datetime64(end), np.timedelta64(30, "m"))


def show_data(data, dates):
    plt.plot(dates, data, label="Demande d'électricité")
    plt.xlabel("Horaire")
    plt.ylabel("Mwh")
    plt.title(
        "Demande d'électricité en MWh par demi-heure en Angleterre et au Pays de Galles."
    )
    plt.legend()
    plt.show()


def display_stationarity(dates, data):
    serie = pd.Series(data, index=dates)

    # 48 valeurs = 24 h si une mesure toutes les 30 min
    moyenne_mobile = serie.rolling(window=48).mean()
    variance_mobile = serie.rolling(window=48).var()

    plt.figure(figsize=(15, 5))
    plt.plot(dates, data, label="Série originale", alpha=0.5)
    plt.plot(dates, moyenne_mobile, label="Moyenne mobile")
    plt.xlabel("Date")
    plt.ylabel("Valeur")
    plt.title("Évolution de la moyenne mobile")
    plt.legend()
    plt.show()

    plt.figure(figsize=(15, 5))
    plt.plot(dates, variance_mobile, label="Variance mobile")
    plt.xlabel("Date")
    plt.ylabel("Variance")
    plt.title("Évolution de la variance mobile")
    plt.legend()
    plt.show()


def display_saisonial_trend(dates, data):
    serie = pd.Series(data, index=pd.to_datetime(dates))
    result = seasonal_decompose(serie, model="additive", period=48)
    fig = result.plot()
    fig.set_size_inches(15, 10)
    plt.show()

    return result


def get_results(dates, data):
    serie = pd.Series(data, index=pd.DatetimeIndex(dates, freq="30min"))
    return MSTL(serie, periods=(48, 336)).fit()


def display_multi_saisonial(dates, data):
    result = get_results(dates, data)

    result.plot()
    plt.show()


def display_acf_pacf(residus):
    _fig, axes = plt.subplots(2, 1, figsize=(15, 8))
    plot_acf(residus, lags=100, ax=axes[0])
    axes[0].set_title("ACF des résidus")

    plot_pacf(residus, lags=100, ax=axes[1], method="ywm")
    axes[1].set_title("PACF des résidus")

    plt.tight_layout()
    plt.show()


def fit_ARMA(residus, p, q):
    model = ARIMA(residus, order=(p, 0, q))
    return model.fit()


def find_best_params(residus):
    models = [(x, y) for x in range(4) for y in range(4)]
    best_AIC = float("inf")
    val = (0, 0)

    for p, q in models:
        res = fit_ARMA(residus, p, q)
        if best_AIC > res.aic:
            best_AIC = res.aic
            val = (p, q)

    print(val, best_AIC)


def test_ARMA(train, test, p, q):
    model = fit_ARMA(train, p, q)

    predictions = model.forecast(steps=len(test))

    mae = mean_absolute_error(test, predictions)
    rmse = np.sqrt(mean_squared_error(test, predictions))

    return model.aic, mae, rmse, model.bic


def compare_models(residus):
    split_index = int(len(residus) * 0.8)

    train = residus.iloc[:split_index]
    test = residus.iloc[split_index:]

    results = []

    for p, q in [(x, y) for x in range(3) for y in range(3)]:
        aic, mae, rmse, bic = test_ARMA(train, test, p, q)
        results.append(
            {
                "p": p,
                "q": q,
                "AIC": aic,
                "BIC": bic,
                "MAE": mae,
                "RMSE": rmse,
            }
        )

    return pd.DataFrame(results).sort_values("BIC")


def display_residu_arma(residus_arma):
    plt.figure(figsize=(15, 5))

    plt.plot(residus_arma, label="Résidus")
    plt.axhline(0, color="black", linestyle="--")

    plt.title("Résidus du modèle ARMA(1,0)")
    plt.xlabel("Temps")
    plt.ylabel("Résidu")
    plt.legend()

    plt.show()


def ljung_box(residus_arma):
    return acorr_ljungbox(
        residus_arma,
        lags=[10, 20, 48, 96, 336],
        model_df=1,  # ARMA(1,0) => p + q = 1
        return_df=True,
    )


def forecast_series(serie, steps=96):
    """Prévoit la série avec MSTL + ARMA(1,0) sur ses résidus."""
    decomposition = MSTL(serie, periods=(48, 336)).fit()
    model = fit_ARMA(decomposition.resid.dropna(), 1, 0)
    residual_forecast = model.get_forecast(steps=steps)

    # La tendance est supposée stable sur les deux prochains jours.
    baseline = np.full(steps, decomposition.trend.iloc[-48:].mean())
    for column, period in (("seasonal_48", 48), ("seasonal_336", 336)):
        last_cycle = decomposition.seasonal[column].iloc[-period:].to_numpy()
        baseline += np.resize(last_cycle, steps)

    future_dates = pd.date_range(
        serie.index[-1] + pd.Timedelta(minutes=30), periods=steps, freq="30min"
    )
    intervals = residual_forecast.conf_int(alpha=0.05).to_numpy()
    forecast = pd.DataFrame(
        {
            "prediction": baseline + residual_forecast.predicted_mean.to_numpy(),
            "lower_95": baseline + intervals[:, 0],
            "upper_95": baseline + intervals[:, 1],
        },
        index=future_dates,
    )
    return forecast, model


def save_diagnostic_plots(residus_arma, figure_dir):
    figure_dir.mkdir(parents=True, exist_ok=True)
    rolling_variance = residus_arma.rolling(window=48).var()

    fig, axes = plt.subplots(2, 1, figsize=(15, 8), sharex=True)
    axes[0].plot(residus_arma.index, residus_arma, linewidth=0.6)
    axes[0].axhline(0, color="black", linestyle="--")
    axes[0].set_ylabel("Résidu (MWh)")
    axes[0].set_title("Résidus du modèle ARMA(1,0)")
    axes[1].plot(rolling_variance.index, rolling_variance)
    axes[1].set_ylabel("Variance mobile (48 points)")
    axes[1].set_xlabel("Date")
    fig.tight_layout()
    fig.savefig(figure_dir / "diagnostic_residus.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(15, 5))
    plot_acf(residus_arma, lags=336, ax=ax)
    ax.set_title("ACF des résidus du modèle ARMA(1,0)")
    ax.set_xlabel("Retard (demi-heures)")
    fig.tight_layout()
    fig.savefig(figure_dir / "acf_residus.png", dpi=150)
    plt.close(fig)


def save_forecast_plot(serie, forecast, figure_dir):
    figure_dir.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(15, 5))
    recent = serie.iloc[-336:]
    ax.plot(recent.index, recent, label="Observations (7 derniers jours)")
    ax.plot(forecast.index, forecast["prediction"], label="Prévision (2 jours)")
    ax.fill_between(
        forecast.index,
        forecast["lower_95"],
        forecast["upper_95"],
        alpha=0.25,
        label="Intervalle conditionnel à 95 %",
    )
    ax.set_title("Prévision de la demande d'électricité")
    ax.set_xlabel("Date")
    ax.set_ylabel("Demande (MWh par demi-heure)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figure_dir / "prevision_2_jours.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    plt.switch_backend("Agg")
    data = load_data()
    dates = create_range_date("2000-06-05 00:00", "2000-08-28 00:00")
    serie = pd.Series(data, index=pd.DatetimeIndex(dates, freq="30min"))
    result = get_results(dates, data)
    residus = result.resid.dropna()

    # show_data(data, dates)
    # display_stationarity(dates, data)
    # display_saisonial_trend(dates, data)
    # display_multi_saisonial(dates, data)
    # display_acf_pacf(residus)
    # print(compare_models(residus))
    model = fit_ARMA(residus, 1, 0)
    residus_arma = model.resid

    figure_dir = Path(__file__).resolve().parent / "figure"
    save_diagnostic_plots(residus_arma, figure_dir)
    print("Test de Ljung-Box des résidus ARMA(1,0) :")
    print(ljung_box(residus_arma))

    forecast, _ = forecast_series(serie)
    save_forecast_plot(serie, forecast, figure_dir)
    print("\nPrévision des deux prochains jours :")
    print(forecast.iloc[[0, 47, 48, 95]].round(1))

    # Contrôle rétrospectif sur les deux derniers jours observés.
    backtest, _ = forecast_series(serie.iloc[:-96])
    observed = serie.iloc[-96:]
    print("\nContrôle sur les deux derniers jours connus :")
    print(f"MAE = {mean_absolute_error(observed, backtest['prediction']):.1f} MWh")
    print(
        f"RMSE = {np.sqrt(mean_squared_error(observed, backtest['prediction'])):.1f} MWh"
    )
    coverage = (
        (observed >= backtest["lower_95"]) & (observed <= backtest["upper_95"])
    ).mean()
    print(f"Couverture de l'intervalle à 95 % = {coverage:.1%}")

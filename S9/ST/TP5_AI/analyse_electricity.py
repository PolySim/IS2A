"""TP de séries temporelles : quatre parties, figures et résultats.
Exécution : ../venv/bin/python analyse_electricity.py
"""

import os
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(DOSSIER / ".cache" / "matplotlib"))
os.environ.setdefault("XDG_CACHE_HOME", str(DOSSIER / ".cache"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.seasonal import seasonal_decompose

(DOSSIER / "figures").mkdir(exist_ok=True)
(DOSSIER / "resultats").mkdir(exist_ok=True)


def enregistrer_figure(nom):
    plt.tight_layout()
    plt.savefig(DOSSIER / "figures" / nom, dpi=150)
    plt.close()


# Chargement : 48 mesures par jour, 336 par semaine.
valeurs = np.loadtxt(DOSSIER / "electricity.txt")
dates = pd.date_range("2000-06-05", periods=len(valeurs), freq="30min")
serie = pd.Series(valeurs, index=dates)

# PARTIE 1 : série, moyenne et variance mobiles, décomposition classique.
fig, axes = plt.subplots(2, 1, figsize=(10, 6))
serie.plot(ax=axes[0], title="Demande d'électricité du 5 juin au 27 août 2000")
serie.iloc[:336].plot(ax=axes[1], title="Zoom sur la première semaine")
for ax in axes:
    ax.set_ylabel("MWh")
enregistrer_figure("1_serie.png")

fig, axes = plt.subplots(2, 1, figsize=(10, 5), sharex=True)
serie.rolling(336).mean().plot(ax=axes[0], title="Moyenne mobile sur une semaine")
serie.rolling(336).var().plot(ax=axes[1], title="Variance mobile sur une semaine")
axes[0].set_ylabel("MWh")
axes[1].set_ylabel("MWh²")
enregistrer_figure("2_moyenne_variance.png")

# Une période de 336 points contient les sept profils quotidiens de la semaine.
decomposition = seasonal_decompose(
    serie, model="multiplicative", period=336, extrapolate_trend=336
)
fig = decomposition.plot()
fig.set_size_inches(10, 7)
fig.axes[0].set_ylabel("Série (MWh)")
fig.axes[1].set_ylabel("Tendance (MWh)")
fig.axes[2].set_ylabel("Saison (facteur)")
fig.axes[3].set_ylabel("Résidu (facteur)")
fig.axes[3].set_ylim(decomposition.resid.min() - 0.02, decomposition.resid.max() + 0.02)
fig.axes[3].axhline(1, color="red", linestyle="--")
enregistrer_figure("3_decomposition.png")

# PARTIE 2 : les deux derniers jours sont gardés pour tester les prévisions.
train, test = serie.iloc[:-96], serie.iloc[-96:]
decomposition_train = seasonal_decompose(
    train, model="multiplicative", period=336, extrapolate_trend=336
)
# Le résidu multiplicatif est proche de 1. On le centre sur 0 et l'exprime en %.
residus_train = 100 * (decomposition_train.resid - 1)

fig, axes = plt.subplots(2, 2, figsize=(10, 7))
plot_acf(train, lags=336, ax=axes[0, 0], title="ACF de la série brute")
plot_pacf(train, lags=48, method="ywm", ax=axes[0, 1], title="PACF de la série brute")
plot_acf(residus_train, lags=96, ax=axes[1, 0], title="ACF après décomposition")
plot_pacf(
    residus_train,
    lags=48,
    method="ywm",
    ax=axes[1, 1],
    title="PACF après décomposition",
)
enregistrer_figure("4_acf_pacf.png")

# Pour prévoir la demande, on garde la dernière tendance et on répète la saison.
base_test = decomposition_train.trend.iloc[-1] * np.resize(
    decomposition_train.seasonal.iloc[-336:].to_numpy(), 96
)
ordres = [(1, 0), (0, 1), (1, 1), (2, 1), (2, 2)]
modeles = {}
resultats = []
for p, q in ordres:
    # d = 0 : ARIMA(p, 0, q) correspond à un ARMA(p, q).
    modele = ARIMA(residus_train, order=(p, 0, q)).fit(method_kwargs={"maxiter": 200})
    modeles[p, q] = modele
    prediction = base_test * (1 + modele.forecast(96).to_numpy() / 100)
    erreurs = test.to_numpy() - prediction
    rmse = np.sqrt(np.mean(erreurs**2))
    mae = np.mean(np.abs(erreurs))
    resultats.append([p, q, modele.aic, modele.bic, rmse, mae])

comparaison = pd.DataFrame(resultats, columns=["p", "q", "AIC", "BIC", "RMSE", "MAE"])
comparaison.to_csv(DOSSIER / "resultats" / "comparaison_arma.csv", index=False)
print("Comparaison des modèles :")
print(comparaison.round(2).to_string(index=False))
meilleur = comparaison.loc[comparaison.BIC.idxmin()]
p, q = int(meilleur.p), int(meilleur.q)
modele_choisi = modeles[p, q]
print(f"\nModèle retenu par le BIC : ARMA({p},{q})")

prediction_test = base_test * (1 + modele_choisi.forecast(96).to_numpy() / 100)
plt.figure(figsize=(10, 4))
plt.plot(test.index, test, label="Observations réservées")
plt.plot(test.index, prediction_test, label=f"Prévision ARMA({p},{q})")
plt.title("Évaluation sur les 26 et 27 août 2000")
plt.ylabel("MWh")
plt.legend()
enregistrer_figure("6_test.png")
pd.DataFrame(
    {
        "date": test.index,
        "observation_MWh": test.to_numpy(),
        "prevision_MWh": prediction_test,
    }
).to_csv(DOSSIER / "resultats" / "evaluation_2_jours.csv", index=False)

# PARTIE 3 : résidus du modèle retenu et test de Ljung–Box.
residus = modele_choisi.resid
tests = acorr_ljungbox(residus, lags=[12, 48, 336], model_df=p + q)
tests.to_csv(DOSSIER / "resultats" / "ljung_box.csv", index_label="retard")
print("\nMoyenne des résidus :", round(residus.mean(), 4))
print("Tests de Ljung–Box :")
print(tests)

fig, axes = plt.subplots(3, 1, figsize=(10, 7))
residus.plot(ax=axes[0], title="Résidus du modèle retenu")
axes[0].axhline(0, color="red", linestyle="--")
axes[0].set_ylabel("Écart (%)")
residus.rolling(336).var().plot(ax=axes[1], title="Variance mobile des résidus")
axes[1].set_ylabel("Variance")
plot_acf(residus, lags=336, ax=axes[2], title="ACF des résidus")
enregistrer_figure("5_residus.png")

# PARTIE 4 : réestimation sur toute la série et prévision de 96 demi-heures.
residus_complets = 100 * (decomposition.resid - 1)
modele_final = ARIMA(residus_complets, order=(p, 0, q)).fit(
    method_kwargs={"maxiter": 200}
)
futur = modele_final.get_forecast(steps=96)
base_future = decomposition.trend.iloc[-1] * np.resize(
    decomposition.seasonal.iloc[-336:].to_numpy(), 96
)
prediction = base_future * (1 + futur.predicted_mean.to_numpy() / 100)
intervalles = futur.conf_int(alpha=0.05).to_numpy()
borne_basse = base_future * (1 + intervalles[:, 0] / 100)
borne_haute = base_future * (1 + intervalles[:, 1] / 100)
dates_futures = pd.date_range(
    serie.index[-1] + pd.Timedelta(minutes=30), periods=96, freq="30min"
)

plt.figure(figsize=(10, 4))
plt.plot(serie.iloc[-336:], label="Observations")
plt.plot(dates_futures, prediction, label="Prévisions", color="orange")
plt.fill_between(
    dates_futures,
    borne_basse,
    borne_haute,
    color="orange",
    alpha=0.25,
    label="Intervalle à 95 %",
)
plt.title("Prévisions des 28 et 29 août 2000")
plt.ylabel("MWh")
plt.legend()
enregistrer_figure("7_previsions.png")

previsions = pd.DataFrame(
    {
        "date": dates_futures,
        "prevision_MWh": prediction,
        "borne_basse_95_MWh": borne_basse,
        "borne_haute_95_MWh": borne_haute,
    }
)
previsions.to_csv(DOSSIER / "resultats" / "previsions_2_jours.csv", index=False)
print("\nPrévision moyenne par jour (MWh) :")
print(previsions.set_index("date").prevision_MWh.resample("D").mean().round(1))
print("\nLes figures et les résultats sont enregistrés dans figures/ et resultats/.")

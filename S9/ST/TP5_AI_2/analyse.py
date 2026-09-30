"""Analyse de la demande électrique. Exécution : python analyse.py."""

import os
from pathlib import Path

# Cache local pour fonctionner aussi lorsque le dossier personnel est protégé.
os.environ.setdefault("MPLCONFIGDIR", "/tmp/tp5-matplotlib")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.seasonal import seasonal_decompose

# À adapter pour un nouveau fichier contenant une valeur par ligne.
DOSSIER = Path(__file__).resolve().parent
FICHIER = DOSSIER / "data.txt"
DEBUT = "2000-06-05"
FREQUENCE = "30min"
PERIODE_JOUR = 48
PERIODE_SEMAINE = 7 * PERIODE_JOUR
HORIZON = 2 * PERIODE_JOUR
ORDRES = [(1, 0), (2, 0), (0, 1), (0, 2), (1, 1), (2, 1), (1, 2), (2, 2)]
GRAPHIQUES = DOSSIER / "graphiques"
GRAPHIQUES.mkdir(exist_ok=True)

plt.rcParams.update({"figure.figsize": (12, 5), "axes.grid": True})


def enregistrer(fig, nom):
    fig.tight_layout()
    fig.savefig(GRAPHIQUES / nom, dpi=140)
    plt.close(fig)


# PARTIE 1 : analyse graphique
valeurs = np.loadtxt(FICHIER)
dates = pd.date_range(DEBUT, periods=len(valeurs), freq=FREQUENCE)
serie = pd.Series(valeurs, index=dates, name="Demande (MWh)")
if len(serie) < 2 * PERIODE_SEMAINE + HORIZON or not np.isfinite(valeurs).all():
    raise ValueError(
        "Il faut des valeurs finies et au moins deux semaines + deux jours."
    )

fig, axes = plt.subplots(3, 1, figsize=(12, 9), sharex=True)
serie.plot(ax=axes[0], linewidth=0.6, title="Demande électrique par demi-heure")
serie.rolling(PERIODE_SEMAINE).mean().plot(
    ax=axes[1], title="Moyenne mobile sur une semaine", color="tab:orange"
)
serie.rolling(PERIODE_SEMAINE).var().plot(
    ax=axes[2], title="Variance mobile sur une semaine", color="tab:green"
)
axes[0].set_ylabel("MWh")
axes[1].set_ylabel("MWh")
axes[2].set_ylabel("MWh²")
enregistrer(fig, "01_serie_mobiles.png")

# Une période hebdomadaire contient aussi les variations intrajournalières.
decomposition = seasonal_decompose(serie, model="additive", period=PERIODE_SEMAINE)
fig = decomposition.plot()
fig.set_size_inches(12, 9)
enregistrer(fig, "02_decomposition.png")


# PARTIE 2 : modélisation
# Les deux derniers jours sont réservés à une prévision hors échantillon.
train, test = serie.iloc[:-HORIZON], serie.iloc[-HORIZON:]
fig, axes = plt.subplots(2, 1, figsize=(12, 8))
plot_acf(train, lags=2 * PERIODE_SEMAINE, ax=axes[0], zero=False)
plot_pacf(train, lags=2 * PERIODE_JOUR, method="ywm", ax=axes[1], zero=False)
axes[0].set_title("ACF — données d'apprentissage")
axes[1].set_title("PACF — données d'apprentissage")
enregistrer(fig, "03_acf_pacf.png")

resultats = []
for p, q in ORDRES:
    # ARMA(p,q) = ARIMA(p,0,q). La division par 1000 facilite l'optimisation.
    modele = ARIMA(train / 1000, order=(p, 0, q), trend="c").fit()
    prediction = modele.forecast(HORIZON) * 1000
    erreurs = test - prediction
    resultats.append(
        {
            "p": p,
            "q": q,
            "AIC": modele.aic,
            "BIC": modele.bic,
            "RMSE": np.sqrt(np.mean(erreurs**2)),
            "MAE": np.mean(np.abs(erreurs)),
            "convergence": bool(modele.mle_retvals["converged"]),
        }
    )

comparaison = pd.DataFrame(resultats)
valides = comparaison[comparaison["convergence"]]
if valides.empty:
    raise RuntimeError("Aucun modèle n'a convergé.")
meilleur = valides.loc[valides["BIC"].idxmin()]
p, q = int(meilleur["p"]), int(meilleur["q"])
print("\nComparaison sur l'apprentissage (erreurs sur les deux derniers jours) :")
print(comparaison.round(2).to_string(index=False))
print(f"\nModèle retenu au BIC : ARMA({p},{q})")
print("Meilleur AIC :", valides.loc[valides["AIC"].idxmin(), ["p", "q"]].tolist())
print("Meilleur RMSE :", valides.loc[valides["RMSE"].idxmin(), ["p", "q"]].tolist())


# PARTIE 3 : diagnostic du modèle
# Réajustement sur toutes les observations pour le diagnostic et la prévision finale.
modele_final = ARIMA(serie / 1000, order=(p, 0, q), trend="c").fit()
if not modele_final.mle_retvals["converged"]:
    raise RuntimeError("Le réajustement final n'a pas convergé.")
# On retire le début, plus sensible à l'initialisation des erreurs.
residus = (modele_final.resid * 1000).iloc[max(p, q) :]
fig, axes = plt.subplots(3, 1, figsize=(12, 10))
residus.plot(ax=axes[0], linewidth=0.6, title="Résidus du modèle retenu")
axes[0].axhline(0, color="black", linewidth=0.8)
axes[0].set_ylabel("MWh")
residus.rolling(PERIODE_SEMAINE).var().plot(
    ax=axes[1], title="Variance mobile des résidus sur une semaine"
)
axes[1].set_ylabel("MWh²")
plot_acf(residus, lags=2 * PERIODE_SEMAINE, ax=axes[2], zero=False)
axes[2].set_title("ACF des résidus")
enregistrer(fig, "04_residus.png")

blancheur = acorr_ljungbox(
    residus,
    lags=[24, PERIODE_JOUR, HORIZON, PERIODE_SEMAINE],
    model_df=p + q,
    return_df=True,
)
print("\nTest de Ljung-Box (H0 : absence d'autocorrélation jusqu'au retard testé) :")
print(blancheur.to_string())
print(f"Moyenne des résidus : {residus.mean():.2f} MWh")
variance_mobile = residus.rolling(PERIODE_SEMAINE).var().dropna()
print(
    f"Variance mobile des résidus : {variance_mobile.min():.0f} à {variance_mobile.max():.0f} MWh²"
)


# PARTIE 4 : prévision de la série
prevision = modele_final.get_forecast(steps=HORIZON)
moyenne = prevision.predicted_mean * 1000
intervalle = prevision.conf_int(alpha=0.05) * 1000
fig, ax = plt.subplots()
serie.iloc[-PERIODE_SEMAINE:].plot(ax=ax, label="Observations", linewidth=1)
moyenne.plot(ax=ax, label=f"Prévision ARMA({p},{q})", color="tab:orange")
ax.fill_between(
    moyenne.index,
    intervalle.iloc[:, 0],
    intervalle.iloc[:, 1],
    color="tab:orange",
    alpha=0.2,
    label="Intervalle de prévision à 95 %",
)
ax.set_title("Prévision de la demande électrique pour les deux prochains jours")
ax.set_ylabel("MWh")
ax.legend()
enregistrer(fig, "05_previsions.png")
print("\nPrévisions au début et à la fin de l'horizon :")
print(
    pd.DataFrame(
        {
            "prevision": moyenne,
            "borne_basse": intervalle.iloc[:, 0],
            "borne_haute": intervalle.iloc[:, 1],
        }
    )
    .iloc[[0, -1]]
    .round(2)
)

"""Analyse de data.txt : exécuter `python analyse.py` dans le venv existant.

Pour réutiliser le script, modifier les paramètres ci-dessous.
Le fichier doit contenir une valeur strictement positive par ligne.
"""

import os
import tempfile
from pathlib import Path

# Cache temporaire pour fonctionner aussi dans un environnement restreint.
os.environ.setdefault(
    "MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "tp3-matplotlib")
)
os.environ.setdefault("XDG_CACHE_HOME", str(Path(tempfile.gettempdir()) / "tp3-cache"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.seasonal import seasonal_decompose

# Paramètres à adapter au nouveau jeu de données.
DOSSIER = Path(__file__).resolve().parent
FICHIER = DOSSIER / "data.txt"
DEBUT = "1949-01-01"
FREQUENCE = "MS"  # Début de mois.
PERIODE = 12  # Saison annuelle pour des données mensuelles.
TAILLE_TEST = 12  # Dernière année réservée à l'évaluation.
HORIZON = 2  # Deux mois, car les observations sont mensuelles.
ORDRES = [(p, q) for p in range(3) for q in range(3)]
GRAPHIQUES = DOSSIER / "graphiques"
GRAPHIQUES.mkdir(exist_ok=True)


def sauver(nom):
    """Enregistrer le graphique courant puis libérer la figure."""
    plt.tight_layout()
    plt.savefig(GRAPHIQUES / nom, dpi=150)
    plt.close()


valeurs = np.loadtxt(FICHIER)
if valeurs.ndim != 1 or not np.isfinite(valeurs).all() or (valeurs <= 0).any():
    raise ValueError("Le fichier doit contenir une colonne de nombres positifs finis.")
if len(valeurs) - TAILLE_TEST < 3 * PERIODE:
    raise ValueError(
        "Prévoir au moins trois saisons d'apprentissage et une période de test."
    )
serie = pd.Series(
    valeurs, index=pd.date_range(DEBUT, periods=len(valeurs), freq=FREQUENCE)
)
serie.name = "Passagers (milliers)"

# --- Partie 1 : analyse graphique ---
moyenne_mobile = serie.rolling(PERIODE).mean()
variance_mobile = serie.rolling(PERIODE).var()
fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
serie.plot(ax=axes[0], title="Nombre mensuel de passagers", ylabel="Milliers")
moyenne_mobile.plot(
    ax=axes[1], title=f"Moyenne mobile sur {PERIODE} mois", ylabel="Milliers"
)
variance_mobile.plot(
    ax=axes[2], title=f"Variance mobile sur {PERIODE} mois", ylabel="Milliers²"
)
sauver("01_serie_moments.png")

decomposition = seasonal_decompose(serie, model="multiplicative", period=PERIODE)
fig = decomposition.plot()
fig.set_size_inches(10, 8)
sauver("02_decomposition.png")

# --- Partie 2 : modélisation ---
apprentissage, test = serie.iloc[:-TAILLE_TEST], serie.iloc[-TAILLE_TEST:]
log_apprentissage = np.log(apprentissage)
# z_t = (1 - B)(1 - B^12) log(y_t), avec B l'opérateur de retard.
stationnaire = log_apprentissage.diff(PERIODE).diff().dropna()
retards = min(36, len(stationnaire) // 2 - 1)
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
plot_acf(stationnaire, lags=retards, ax=axes[0], zero=False)
plot_pacf(stationnaire, lags=retards, ax=axes[1], zero=False, method="ywm")
axes[0].set_title("ACF après logarithme et différenciations")
axes[1].set_title("PACF après logarithme et différenciations")
sauver("03_acf_pacf.png")


def ajuster(donnees, p, q):
    # ARMA(p, q) sur la série transformée. L'API ARIMA réalise les
    # différenciations et leur inversion pour prévoir l'échelle logarithmique.
    return ARIMA(
        np.log(donnees), order=(p, 1, q), seasonal_order=(0, 1, 0, PERIODE), trend="n"
    ).fit(method_kwargs={"maxiter": 500})


modeles = {}
resultats = []
for p, q in ORDRES:
    modele = ajuster(apprentissage, p, q)
    if not modele.mle_retvals["converged"]:
        print(f"ARMA({p}, {q}) ignoré : optimisation non convergée.")
        continue
    modeles[(p, q)] = modele
    # exp(prévision log) est la médiane sur l'échelle des passagers.
    prediction = np.exp(modele.get_forecast(TAILLE_TEST).predicted_mean)
    erreurs = test - prediction
    resultats.append(
        {
            "p": p,
            "q": q,
            "AIC": modele.aic,
            "BIC": modele.bic,
            "RMSE": np.sqrt(np.mean(erreurs**2)),
            "MAE": np.mean(np.abs(erreurs)),
        }
    )

comparaison = pd.DataFrame(resultats).sort_values("AIC").reset_index(drop=True)
if comparaison.empty:
    raise RuntimeError("Aucun modèle n'a convergé.")
meilleur = comparaison.iloc[0]  # Règle fixée : minimum de l'AIC sur l'apprentissage.
p, q = int(meilleur["p"]), int(meilleur["q"])
prediction_test = np.exp(modeles[(p, q)].get_forecast(TAILLE_TEST).predicted_mean)
fig, ax = plt.subplots(figsize=(10, 4))
serie.iloc[-3 * PERIODE :].plot(ax=ax, label="Observations", ylabel="Milliers")
prediction_test.plot(ax=ax, label=f"Prévision ARMA({p}, {q})", linestyle="--")
ax.axvline(test.index[0], color="grey", linestyle=":", label="Début du test")
ax.set_title("Évaluation sur les derniers mois, sans réajustement")
ax.legend()
sauver("04_evaluation.png")

# --- Partie 3 : diagnostic du modèle ---
# Réajustement de l'ordre sélectionné sur toutes les données disponibles.
modele_final = ajuster(serie, p, q)
if not modele_final.mle_retvals["converged"]:
    raise RuntimeError("Le modèle final n'a pas convergé.")
# Exclure les erreurs d'initialisation des différenciations.
debut_residus = max(PERIODE + 1, modele_final.loglikelihood_burn)
residus = modele_final.resid.iloc[debut_residus:]
fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
residus.plot(ax=axes[0], title="Résidus sur l'échelle logarithmique", ylabel="Résidu")
axes[0].axhline(0, color="black", linewidth=1)
residus.rolling(PERIODE).var().plot(
    ax=axes[1], title="Variance mobile des résidus", ylabel="Variance"
)
sauver("05_residus.png")

ljung_box = acorr_ljungbox(
    residus, lags=[PERIODE, 2 * PERIODE], model_df=p + q, return_df=True
)
fig, ax = plt.subplots(figsize=(10, 4))
plot_acf(residus, lags=min(36, len(residus) - 1), ax=ax, zero=False)
ax.set_title("ACF des résidus")
sauver("06_acf_residus.png")

# --- Partie 4 : prévision ---
prevision_log = modele_final.get_forecast(HORIZON)
prevision = np.exp(prevision_log.predicted_mean)
# L'exponentielle, monotone, transforme aussi les bornes de l'intervalle à 95 %.
intervalles = np.exp(prevision_log.conf_int(alpha=0.05))
table_previsions = pd.DataFrame(
    {
        "Prévision": prevision,
        "Borne basse 95 %": intervalles.iloc[:, 0],
        "Borne haute 95 %": intervalles.iloc[:, 1],
    }
)
fig, ax = plt.subplots(figsize=(10, 4))
serie.plot(ax=ax, label="Observations", ylabel="Milliers")
prevision.plot(ax=ax, label="Prévision (médiane)", marker="o", color="tab:orange")
ax.fill_between(
    prevision.index,
    intervalles.iloc[:, 0],
    intervalles.iloc[:, 1],
    color="tab:orange",
    alpha=0.25,
    label="Intervalle de prévision à 95 %",
)
ax.set_title(f"Prévision des {HORIZON} prochains mois")
ax.legend()
sauver("07_previsions.png")

# Résultats numériques utilisés dans le compte rendu.
print("\nComparaison des modèles (erreurs en milliers de passagers) :")
print(comparaison.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
print(f"\nModèle retenu : ARMA({p}, {q}) sur la série transformée")
print(f"Moyenne des résidus : {residus.mean():.6f}")
print(
    "Variance des résidus, première et seconde moitiés :",
    residus.iloc[: len(residus) // 2].var(),
    residus.iloc[len(residus) // 2 :].var(),
)
print("\nTests de Ljung-Box :\n", ljung_box)
print("\nPrévisions (milliers de passagers) :\n", table_previsions.round(3))

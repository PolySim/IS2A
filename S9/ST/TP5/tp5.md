# TP5

## Partie 1 : Analyse graphique

### Question 1

```python
import matplotlib.pyplot as plt
import numpy as np

def load_data(filename="data.txt"):
    with open(filename, "r") as f:
        data = f.readlines()
        res = np.array([float(line.strip()) for line in data])
        f.close()
        return res


def create_range_date(start, end):
    return np.arange(np.datetime64(start), np.datetime64(end), np.timedelta64(30, "m"))


def show_data(data, dates):
    plt.plot(dates, data, label="Demande d'électricité")
    plt.show()
```

![Série temporelle](figure/ST_basique.png)

La série présente un comportement fortement saisonnier, avec des motifs qui se répètent régulièrement. Aucune tendance générale nette n'est visible sur la période étudiée. L'amplitude des variations saisonnières semble relativement constante au cours du temps et ne dépend pas fortement du niveau de la série. Un modèle additif semble donc plus approprié qu'un modèle multiplicatif.

### Question 2

```python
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
```

![Moyenne mobile](figure/mean_mobile.png)
![Variance mobile](figure/var_mobile.png)

L'observation de la moyenne et de la variance mobiles montre que la série n'est pas stationnaire. La moyenne mobile présente des oscillations régulières et n'est donc pas constante au cours du temps. La variance mobile varie également de manière importante et périodique.  
Aucune tendance croissante ou décroissante nette n'est observée sur l'ensemble de la période. En revanche, la série présente une forte composante saisonnière. Une saisonnalité journalière de période 48 est visible dans la série originale, ainsi qu'une probable saisonnalité hebdomadaire de période 336, mise en évidence par les variations régulières de la moyenne mobile.

### Question 3

```python
from statsmodels.tsa.seasonal import seasonal_decompose

def display_saisonial_trend(dates, data):
    serie = pd.Series(data, index=pd.to_datetime(dates))
    result = seasonal_decompose(serie, model="additive", period=48)
    fig = result.plot()
    fig.set_size_inches(15, 10)
    plt.show()

    return result
```

![Décompose](figure/decompose.png)

La décomposition additive avec une période de 48 observations met clairement en évidence une forte saisonnalité journalière. La composante saisonnière présente un motif très régulier et d'amplitude relativement constante tout au long de la période.
La composante de tendance ne présente cependant pas une évolution lente et monotone : elle contient des oscillations régulières importantes. Celles-ci semblent avoir une période d'environ une semaine, ce qui suggère la présence d'une seconde saisonnalité hebdomadaire de période \(48 \times 7 = 336\).
Les résidus sont globalement centrés autour de zéro mais présentent encore des motifs et des valeurs extrêmes périodiques. Ils ne peuvent donc pas être assimilés totalement à un bruit blanc. La décomposition avec une seule saisonnalité journalière ne suffit pas à expliquer complètement la série.

```python
from statsmodels.tsa.seasonal import MSTL

def display_multi_saisonial(dates, data):
    serie = pd.Series(data, index=pd.to_datetime(dates))
    result = MSTL(serie, periods=(48, 336)).fit()

    result.plot()
    plt.show()
```

![Décompose multi saisonnal](figure/multi_saisonal.png)

La décomposition MSTL permet de distinguer une tendance ainsi que deux composantes saisonnières. La tendance évolue lentement au cours du temps, avec notamment une diminution entre mi-juillet et début août suivie d'une remontée.
Une première saisonnalité de période 48 est très marquée et régulière. Elle correspond à une saisonnalité journalière, les observations étant espacées de 30 minutes.
Une seconde saisonnalité de période 336, soit \(48 \times 7\), apparaît également clairement. Elle met en évidence un comportement hebdomadaire, avec une baisse importante et récurrente à certains moments de chaque semaine.
Enfin, les résidus sont globalement centrés autour de zéro et leur amplitude est nettement plus faible que celle de la série originale. La décomposition explique donc correctement une grande partie de la dynamique de la série. Néanmoins, quelques structures semblent encore présentes dans les résidus et pourraient être étudiées à l'aide de leur fonction d'autocorrélation.

## Partie 2 : Modélisation

### Auto-corrélation

```python
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf

def get_results(dates, data):
    serie = pd.Series(data, index=pd.to_datetime(dates))
    return MSTL(serie, periods=(48, 336)).fit()

residus = result.resid.dropna()

def display_acf_pacf(residus):
    _fig, axes = plt.subplots(2, 1, figsize=(15, 8))
    plot_acf(residus, lags=100, ax=axes[0])
    axes[0].set_title("ACF des résidus")

    plot_pacf(residus, lags=100, ax=axes[1], method="ywm")
    axes[1].set_title("PACF des résidus")

    plt.tight_layout()
    plt.show()
```

![ACF et PACF](figure/acf.png)

L’ACF décroît progressivement sur un grand nombre de retards, tandis que la PACF présente principalement un pic très important au retard 1 puis des valeurs proches de zéro. Ce comportement est caractéristique d’un processus autorégressif d’ordre 1. On peut donc proposer comme première approximation un modèle ARMA(1,0), soit \(p=1\) et \(q=0\).
On observe cependant quelques pics significatifs de la PACF autour des retards 48 et 96, qui correspondent à la périodicité journalière de la série. Cela indique qu’une dépendance saisonnière subsiste et qu’un modèle saisonnier de type SARMA/SARIMA pourrait être plus approprié qu’un simple ARMA.

### Choix des paramètres

```python
from statsmodels.tsa.arima.model import ARIMA

def fit_ARMA(residus, p, q):
    model = ARIMA(residus, order=(p, 0, q))
    model_fit = model.fit()
    return model_fit.summary()


def find_best_params(residus):
    models = [(x, y) for x in range(4) for y in range(4)]

    for p, q in models:
        model = ARIMA(residus, order=(p, 0, q))
        model_fit = model.fit()

        print(f"ARMA({p},{q}) AIC={model_fit.aic:.2f} BIC={model_fit.bic:.2f}")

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
```

Les modèles les plus complexes permettent d'obtenir des erreurs de prédiction légèrement plus faibles. Parmi les modèles testés, ARMA(4,7) obtient notamment un MAE de 231,13 et un RMSE de 299,25. Cependant, l'amélioration du RMSE par rapport au modèle ARMA(1,0), qui obtient un RMSE de 301,78, n'est que d'environ 0,84 %.
Le critère BIC, qui pénalise davantage la complexité des modèles, sélectionne ARMA(1,0) avec un BIC de 38252,51. Ce résultat est également cohérent avec l'étude précédente de l'ACF et de la PACF, qui suggérait principalement une composante autorégressive d'ordre 1.
Ainsi, bien qu'ARMA(4,7) fournisse une erreur de prédiction légèrement plus faible, ARMA(1,0) constitue un modèle plus parcimonieux et conserve des performances proches.

### Partie 3 : Diagnostique du modèle

Les résidus du modèle sont globalement centrés autour de zéro. La moyenne mobile reste proche de zéro au cours du temps et ne présente pas de tendance particulière, ce qui indique que le modèle ne semble pas introduire de biais systématique.
En revanche, la variance mobile n’est pas constante. Elle présente des fluctuations importantes ainsi que plusieurs pics au cours de la période. Les résidus sont donc hétéroscédastiques : leur dispersion varie dans le temps.
Le modèle ARMA décrit donc relativement bien la dynamique moyenne de la série, mais il ne modélise pas complètement l’évolution de sa variance.

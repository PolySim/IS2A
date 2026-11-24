# TD 2 · POS-tagging et shallow parsing

Décompressez l’archive et ouvrez le dossier `TD2_etudiants` dans un terminal. Gardez les fichiers Python à côté du notebook.

## Installation sur CPU avec Python 3.12

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python telecharger_donnees.py
python -m jupyter lab
```

Sous Windows PowerShell, les deux premières commandes deviennent `py -3.12 -m venv .venv` et `.\.venv\Scripts\Activate.ps1`. Sous Linux ou Windows, vous pouvez installer le paquet CPU de PyTorch avant les autres dépendances avec `python -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu`.

Le téléchargement des données représente environ 67 Mo. Le script vérifie et réutilise les fichiers déjà présents dans `data/`.

Dans JupyterLab, ouvrez `TD2_etudiant.ipynb` avec le noyau Python 3. Gardez l’énoncé PDF à portée de main et exécutez les cellules dans l’ordre avec le profil `td`.

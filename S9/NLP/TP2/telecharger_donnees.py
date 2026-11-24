"""Récupération vérifiée des six fichiers de données du TD d'origine."""

from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen


REVISION = "a345090fa2bc0925e3349d1457d7f9accd5d98d4"
BASE_URL = (
    "https://raw.githubusercontent.com/GregIrie/machine-learning-avance/"
    f"{REVISION}/assignment/data/"
)
DATA_DIR = Path(__file__).resolve().parent / "data"
CHECKSUMS = {
    "train.txt": "cd74bc4dd5a0bc45ef16f746720e76c5ad5b60d0833c735bbff2215e1f477c5a",
    "test.txt": "48dbd695da6036e99e1a72ab22cf0a08283be2ce3567cabe18c462b68255c17d",
    "train_chunk.txt": "8c337c9bb362d9c4547fc893f68aaab37dbae2729257f3dc17f7fe2e5f6c5f1b",
    "test_chunk.txt": "5d381dde2224ed77b9575d34b4e10ff0c4ac17b50d40a740982e528eeb956eec",
    "vocab.txt": "df3891b00071a0a22d96d33e9471287f154e36879fc414879226070da46de9bf",
    "wordVectors.txt": "39ec1b08fce5ae8448cdacfbf266604895b5506d122f2dd096e461f1cd9634ff",
}


def sha256_file(path):
    with path.open("rb") as source:
        digest = sha256()
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def ensure_data(directory=DATA_DIR):
    """Réutilise les fichiers locaux valides, sinon télécharge une copie vérifiée."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for name, expected in CHECKSUMS.items():
        path = directory / name
        if path.is_file() and sha256_file(path) == expected:
            continue
        print(f"Téléchargement de {name}…", flush=True)
        with NamedTemporaryFile(dir=directory, delete=False) as temporary:
            temp_path = Path(temporary.name)
        try:
            with urlopen(BASE_URL + name, timeout=60) as source, temp_path.open("wb") as target:
                digest = sha256()
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(block)
                    target.write(block)
            if digest.hexdigest() != expected:
                raise ValueError(f"Empreinte SHA-256 différente pour {name}.")
            temp_path.replace(path)
        finally:
            temp_path.unlink(missing_ok=True)
    return directory


if __name__ == "__main__":
    print(f"Données vérifiées dans {ensure_data()}")

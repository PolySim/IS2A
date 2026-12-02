import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO, TextIOWrapper
from pathlib import Path
from platform import python_version
from time import perf_counter

import numpy as np
import sklearn
from numpy.typing import NDArray
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

from .genetic_search import (
    BUDGET,
    CROSSOVER_PROBABILITY,
    GENERATIONS,
    MAX_CHILD_ATTEMPTS,
    MUTATION_PROBABILITY,
    POPULATION_SIZE,
    SELECTORS,
    SPACES,
    TOURNAMENT_SIZE,
    Chromosome,
    Individual,
    parameters,
    search,
)

DEFAULT_DATA = Path(__file__).resolve().parents[1] / "data" / "data.csv"
DEFAULT_SEEDS = (0, 1, 2)
FEATURE_COUNT = 36
LABELS = ("Dropout", "Enrolled", "Graduate")
TEST_FRACTION = 0.2
FOLD_COUNT = 5
SPLIT_SEED = 42
CV_SEED = 42
FOREST_SEED = 42


def macro_f1(model, x, y) -> float:
    return float(
        f1_score(y, model.predict(x), labels=LABELS, average="macro", zero_division=0)
    )


def load_dataset(data: bytes) -> tuple[NDArray[np.float64], NDArray[np.str_]]:
    rows = []
    targets = []
    with TextIOWrapper(BytesIO(data), encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        header = next(reader, [])
        if len(header) != FEATURE_COUNT + 1 or header[-1] != "Target":
            raise ValueError(
                f"Le CSV doit contenir {FEATURE_COUNT} variables suivies de Target"
            )
        for row in reader:
            if len(row) != len(header) or row[-1] not in LABELS:
                raise ValueError(
                    f"Ligne {reader.line_num} : format ou classe cible invalide"
                )
            try:
                features = [float(value) for value in row[:-1]]
            except ValueError as exc:
                raise ValueError(
                    f"Ligne {reader.line_num} : variable non numérique"
                ) from exc
            rows.append(features)
            targets.append(row[-1])
    if set(targets) != set(LABELS):
        raise ValueError("Le CSV doit contenir les trois classes cibles")
    x = np.asarray(rows, dtype=np.float64)
    if not np.isfinite(x).all():
        raise ValueError("Les variables explicatives doivent être des nombres finis")
    return x, np.asarray(targets)


def random_forest(chromosome: Chromosome) -> RandomForestClassifier:
    return RandomForestClassifier(
        **parameters(chromosome), random_state=FOREST_SEED, n_jobs=1
    )


@dataclass(frozen=True)
class EvaluationProtocol:
    x_train: NDArray[np.float64]
    x_test: NDArray[np.float64]
    y_train: NDArray[np.str_]
    y_test: NDArray[np.str_]
    folds: tuple[tuple[NDArray[np.intp], NDArray[np.intp]], ...]
    cv_jobs: int = 1

    @classmethod
    def from_csv(cls, path: Path, cv_jobs: int = 1) -> "EvaluationProtocol":
        return cls.from_csv_bytes(path.read_bytes(), cv_jobs)

    @classmethod
    def from_csv_bytes(cls, data: bytes, cv_jobs: int = 1) -> "EvaluationProtocol":
        x, y = load_dataset(data)
        x_train, x_test, y_train, y_test = train_test_split(
            x,
            y,
            test_size=TEST_FRACTION,
            stratify=y,
            random_state=SPLIT_SEED,
        )
        labels, counts = np.unique(y_train, return_counts=True)
        if (
            len(labels) != len(LABELS)
            or counts.min() < FOLD_COUNT
            or set(y_test) != set(LABELS)
        ):
            raise ValueError(
                "Chaque classe doit être présente dans le test et les cinq plis"
            )
        cv = StratifiedKFold(n_splits=FOLD_COUNT, shuffle=True, random_state=CV_SEED)
        return cls(
            x_train, x_test, y_train, y_test, tuple(cv.split(x_train, y_train)), cv_jobs
        )

    def score_cv(self, chromosome: Chromosome) -> float:
        scores = cross_val_score(
            random_forest(chromosome),
            self.x_train,
            self.y_train,
            scoring=macro_f1,
            cv=self.folds,
            n_jobs=self.cv_jobs,
            error_score="raise",
        )
        return float(scores.mean())

    def score_test(self, chromosome: Chromosome) -> float:
        model = random_forest(chromosome).fit(self.x_train, self.y_train)
        return macro_f1(model, self.x_test, self.y_test)


def measured(individual: Individual) -> dict:
    return {
        "params": parameters(individual.chromosome),
        "cv_f1_macro": individual.fitness,
    }


def _prepare_search_worker(protocol: EvaluationProtocol) -> None:
    global _worker_protocol
    _worker_protocol = protocol


def _timed_search(protocol: EvaluationProtocol, space: str, seed: int, selection: str):
    start = perf_counter()
    result = search(SPACES[space], selection, seed, protocol.score_cv)
    return space, seed, selection, result, perf_counter() - start


def _search_in_worker(task: tuple[str, int, str]):
    return _timed_search(_worker_protocol, *task)


def run_experiment(
    protocol: EvaluationProtocol,
    spaces: tuple[str, ...],
    seeds: tuple[int, ...],
    parallel_runs: int = 1,
) -> dict:
    tasks = [
        (space, seed, selection)
        for space in spaces
        for seed in seeds
        for selection in SELECTORS
    ]
    if parallel_runs == 1:
        pending = [_timed_search(protocol, *task) for task in tasks]
    else:
        if protocol.cv_jobs != 1:
            raise ValueError(
                "Le parallélisme des exécutions requiert des plis séquentiels"
            )
        with ProcessPoolExecutor(
            max_workers=min(parallel_runs, len(tasks)),
            initializer=_prepare_search_worker,
            initargs=(protocol,),
        ) as pool:
            pending = list(pool.map(_search_in_worker, tasks))

    # Le test n'intervient qu'une fois toutes les recherches terminées, hors chrono.
    runs = []
    for space, seed, selection, result, search_seconds in pending:
        runs.append(
            {
                "space": space,
                "selection": selection,
                "seed": seed,
                "best": {
                    **measured(result.best),
                    "test_f1_macro": protocol.score_test(result.best.chromosome),
                },
                "search_seconds": search_seconds,
                "budget": BUDGET,
                "distinct_evaluations": len(result.evaluations),
                "uniform_fallbacks": result.uniform_fallbacks,
                "history": [
                    {
                        "generation": i,
                        "distinct_evaluations": step.evaluations,
                        **measured(step.best),
                    }
                    for i, step in enumerate(result.history)
                ],
                # Les POPULATION_SIZE premières entrées forment la population initiale.
                "evaluations": [
                    measured(individual) for individual in result.evaluations
                ],
            }
        )

    return {
        "report_version": 1,
        "versions": {
            "python": python_version(),
            "scikit_learn": sklearn.__version__,
            "numpy": np.__version__,
        },
        "protocol": {
            "objective": "mean_cv_f1_macro",
            "n_features": FEATURE_COUNT,
            "train_rows": len(protocol.y_train),
            "test_rows": len(protocol.y_test),
            "test_fraction": TEST_FRACTION,
            "cv_folds": FOLD_COUNT,
            "cv_jobs": protocol.cv_jobs,
            "parallel_runs": parallel_runs,
            "split_seed": SPLIT_SEED,
            "cv_seed": CV_SEED,
            "forest_seed": FOREST_SEED,
            "ga_seeds": list(seeds),
            "population_size": POPULATION_SIZE,
            "generations": GENERATIONS,
            "crossover_probability": CROSSOVER_PROBABILITY,
            "mutation_probability_per_gene": MUTATION_PROBABILITY,
            "tournament_size": TOURNAMENT_SIZE,
            "max_child_attempts": MAX_CHILD_ATTEMPTS,
            "space_sizes": {space: SPACES[space].size for space in spaces},
        },
        "runs": runs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA,
        help="CSV source (défaut : data/data.csv)",
    )
    parser.add_argument(
        "--space",
        choices=("both", *SPACES),
        default="both",
        help="espaces étudiés (défaut : les deux)",
    )
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=DEFAULT_SEEDS,
        help="au moins trois graines AG distinctes et positives ou nulles (défaut : 0 1 2)",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        choices=range(1, FOLD_COUNT + 1),
        default=1,
        help="nombre de plis calculés en parallèle (défaut : 1)",
    )
    parser.add_argument(
        "--parallel-runs",
        type=int,
        default=1,
        help="nombre de recherches simultanées ; laisser --jobs à 1 (défaut : 1)",
    )
    args = parser.parse_args(argv)
    if args.parallel_runs < 1 or (args.parallel_runs > 1 and args.jobs != 1):
        parser.error(
            "--parallel-runs doit être positif et requiert --jobs 1 si supérieur à 1"
        )
    if (
        len(args.seeds) < 3
        or len(set(args.seeds)) != len(args.seeds)
        or min(args.seeds) < 0
    ):
        parser.error(
            "--seeds exige au moins trois entiers distincts et positifs ou nuls"
        )
    try:
        data = args.data.read_bytes()
        data_sha256 = sha256(data).hexdigest()
        protocol = EvaluationProtocol.from_csv_bytes(data, cv_jobs=args.jobs)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    spaces = tuple(SPACES) if args.space == "both" else (args.space,)
    report = run_experiment(protocol, spaces, tuple(args.seeds), args.parallel_runs)
    report["sources"] = {"data_sha256": data_sha256}
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

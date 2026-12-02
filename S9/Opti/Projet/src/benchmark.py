import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from itertools import product
from math import comb
from pathlib import Path
from platform import python_version
from random import Random
from statistics import mean, stdev

import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import cross_val_score

from .experiment import (
    CV_SEED,
    DEFAULT_DATA,
    DEFAULT_SEEDS,
    FEATURE_COUNT,
    FOLD_COUNT,
    FOREST_SEED,
    SPLIT_SEED,
    TEST_FRACTION,
    EvaluationProtocol,
    macro_f1,
    measured,
)
from .genetic_search import (
    BUDGET,
    CROSSOVER_PROBABILITY,
    GENERATIONS,
    MAX_CHILD_ATTEMPTS,
    MUTATION_PROBABILITY,
    PARAMETER_NAMES,
    POPULATION_SIZE,
    SELECTORS,
    SPACES,
    TOURNAMENT_SIZE,
    Chromosome,
    Individual,
    SearchSpace,
)

DEFAULT_PART2 = DEFAULT_DATA.parents[1] / "docs" / "resultatsPartie2.json"
# Le rapport historique Q6 ne contenait pas d'empreinte du CSV.
# Pour ce format uniquement, on autorise la paire archivée exacte.
LEGACY_DATA_SHA256 = "a8167221bf36a608190081d84b52e23e2a49d41ecdf694996531923722472364"
LEGACY_PART2_SHA256 = "b9819d6c22a6e5e343fda72a543b5efd7e929ebbbd5dd90ffddfbc4ba8777870"
OBJECTIVE = "mean_cv_f1_macro"
TOLERANCE = 1e-12
COMMON_BUDGET = 96
LARGE_GRID = ((100, 250, 450), (8, 24), (6, 24), (2, 12), (1, 6), ("gini", "entropy"))
CV_COUNT_KEYS = (
    "requests",
    "part2_cache_hits",
    "shared_new_cv_hits",
    "new_cv_computations",
)


@dataclass(frozen=True)
class Run:
    space: str
    method: str
    seed: int | None
    candidates: tuple[Chromosome, ...]
    part2_test: float | None = None


def _versions() -> dict:
    return {
        "python": python_version(),
        "scikit_learn": sklearn.__version__,
        "numpy": np.__version__,
    }


def _protocol_metadata(protocol: EvaluationProtocol) -> dict:
    return {
        "objective": OBJECTIVE,
        "n_features": protocol.x_train.shape[1],
        "train_rows": len(protocol.y_train),
        "test_rows": len(protocol.y_test),
        "test_fraction": TEST_FRACTION,
        "cv_folds": len(protocol.folds),
        "cv_jobs": protocol.cv_jobs,
        "split_seed": SPLIT_SEED,
        "cv_seed": CV_SEED,
        "forest_seed": FOREST_SEED,
        "ga_seeds": list(DEFAULT_SEEDS),
        "population_size": POPULATION_SIZE,
        "generations": GENERATIONS,
        "crossover_probability": CROSSOVER_PROBABILITY,
        "mutation_probability_per_gene": MUTATION_PROBABILITY,
        "tournament_size": TOURNAMENT_SIZE,
        "max_child_attempts": MAX_CHILD_ATTEMPTS,
        "space_sizes": {space: spec.size for space, spec in SPACES.items()},
    }


def _score(value, context: str) -> float:
    if type(value) not in (int, float) or not 0 <= value <= 1:
        raise ValueError(f"{context} : F1 macro hors de [0, 1]")
    return float(value)


def _trace_individual(record, space: SearchSpace, context: str) -> Individual:
    params = record.get("params") if isinstance(record, dict) else None
    if not isinstance(params, dict) or set(params) != set(PARAMETER_NAMES):
        raise ValueError(f"{context} : paramètres invalides")
    chromosome = tuple(params[name] for name in PARAMETER_NAMES)
    if any(
        type(gene) is not type(domain[0]) or gene not in domain
        for gene, domain in zip(chromosome, space.domains, strict=True)
    ):
        raise ValueError(f"{context} : tuple hors de son espace Q2")
    return Individual(chromosome, _score(record.get("cv_f1_macro"), context))


def prefix_bests(evaluations: tuple[Individual, ...]) -> tuple[Individual, ...]:
    best = None
    result = []
    for individual in evaluations:
        if best is None or individual.fitness > best.fitness:
            best = individual
        result.append(best)
    return tuple(result)


def validate_ga_report(
    report: dict, protocol: EvaluationProtocol
) -> tuple[tuple[Run, ...], dict[Chromosome, float]]:
    """Valide les traces, sans relancer la recherche ni recalculer leur CV."""
    if protocol.cv_jobs != 1 or len(protocol.folds) != FOLD_COUNT:
        raise ValueError("Le benchmark exige cinq plis CV séquentiels")
    if protocol.x_train.shape[1] != FEATURE_COUNT:
        raise ValueError(f"Le benchmark exige {FEATURE_COUNT} variables")
    if (
        not isinstance(report, dict)
        or type(report.get("report_version")) is not int
        or report["report_version"] != 1
    ):
        raise ValueError("Partie 2 : version de rapport attendue 1")
    metadata = report.get("protocol")
    if not isinstance(metadata, dict):
        raise ValueError("Partie 2 : métadonnées du protocole manquantes")
    for key, expected in _protocol_metadata(protocol).items():
        value = metadata.get(key)
        if type(value) is not type(expected) or value != expected:
            raise ValueError(f"Partie 2 : protocole incompatible pour {key}")
    versions = report.get("versions")
    if not isinstance(versions, dict):
        raise ValueError("Partie 2 : versions logicielles manquantes")
    for key, expected in _versions().items():
        value = versions.get(key)
        # Le verrou demande Python 3.12, pas une version corrective précise.
        if key == "python" and isinstance(value, str):
            value, expected = (version.split(".")[:2] for version in (value, expected))
        if value != expected:
            raise ValueError(f"Partie 2 : version incompatible pour {key}")

    expected_runs = [
        (space, seed, selection)
        for space in SPACES
        for seed in DEFAULT_SEEDS
        for selection in SELECTORS
    ]
    raw_runs = report.get("runs")
    if not isinstance(raw_runs, list) or len(raw_runs) != len(expected_runs):
        raise ValueError("Partie 2 : 12 traces AG attendues")
    indexed = {}
    for record in raw_runs:
        if not isinstance(record, dict):
            raise ValueError("Partie 2 : trace AG invalide")
        key = (record.get("space"), record.get("seed"), record.get("selection"))
        if type(key[1]) is not int or key not in expected_runs or key in indexed:
            raise ValueError(f"Partie 2 : trace inattendue ou dupliquée : {key}")
        indexed[key] = record

    runs, cache, initial_populations = [], {}, {}
    for space, seed, selection in expected_runs:
        context = f"Partie 2 ({space}, {selection}, graine {seed})"
        record = indexed[space, seed, selection]
        entries = record.get("evaluations")
        if (
            record.get("budget") != BUDGET
            or record.get("distinct_evaluations") != BUDGET
            or not isinstance(entries, list)
            or len(entries) != BUDGET
        ):
            raise ValueError(f"{context} : budget attendu {BUDGET}")
        evaluations = tuple(
            _trace_individual(e, SPACES[space], context) for e in entries
        )
        candidates = tuple(e.chromosome for e in evaluations)
        if len(set(candidates)) != BUDGET:
            raise ValueError(f"{context} : tuples répétés")
        initial = candidates[:POPULATION_SIZE]
        if initial_populations.setdefault((space, seed), initial) != initial:
            raise ValueError(f"{context} : populations initiales non appariées")
        for ind in evaluations:
            if cache.setdefault(ind.chromosome, ind.fitness) != ind.fitness:
                raise ValueError(
                    f"{context} : scores CV contradictoires pour {ind.chromosome}"
                )

        bests = prefix_bests(evaluations)
        history = record.get("history")
        if not isinstance(history, list) or len(history) != GENERATIONS + 1:
            raise ValueError(f"{context} : historique incomplet")
        for i, step in enumerate(history):
            end = (i + 1) * POPULATION_SIZE
            if (
                _trace_individual(step, SPACES[space], context) != bests[end - 1]
                or step.get("generation") != i
                or step.get("distinct_evaluations") != end
            ):
                raise ValueError(
                    f"{context} : historique incohérent à la génération {i}"
                )
        winner = record.get("best")
        if _trace_individual(winner, SPACES[space], context) != bests[-1]:
            raise ValueError(f"{context} : gagnant différent du premier maximum CV")
        test = _score(winner.get("test_f1_macro"), context)
        runs.append(Run(space, f"ga_{selection}", seed, candidates, test))
    return tuple(runs), cache


def classical_runs() -> tuple[Run, ...]:
    runs = []
    for name, space in SPACES.items():
        for seed in DEFAULT_SEEDS:
            indices = Random(seed).sample(range(space.size), BUDGET)
            runs.append(Run(name, "random", seed, tuple(map(space.decode, indices))))
        # Ordre des domaines de Q2 (ou sous-grille fixée), dernier gène le plus rapide.
        domains = space.domains if name == "small" else LARGE_GRID
        runs.append(Run(name, "grid", None, tuple(product(*domains))))
    return tuple(runs)


def default_forest() -> RandomForestClassifier:
    return RandomForestClassifier(random_state=FOREST_SEED, n_jobs=1)


def _score_cv(protocol: EvaluationProtocol, chromosome: Chromosome | None) -> float:
    if chromosome is not None:
        return protocol.score_cv(chromosome)
    scores = cross_val_score(
        default_forest(),
        protocol.x_train,
        protocol.y_train,
        scoring=macro_f1,
        cv=protocol.folds,
        n_jobs=1,
        error_score="raise",
    )
    return float(scores.mean())


def _init_worker(protocol: EvaluationProtocol) -> None:
    global _worker_protocol
    _worker_protocol = protocol


def _worker_cv(chromosome: Chromosome | None) -> float:
    return _score_cv(_worker_protocol, chromosome)


def evaluate_cv_tasks(
    protocol: EvaluationProtocol, tasks: list[Chromosome | None], jobs: int
) -> list[float]:
    if jobs == 1 or len(tasks) < 2:
        return [_score_cv(protocol, task) for task in tasks]
    with ProcessPoolExecutor(
        max_workers=min(jobs, len(tasks)),
        initializer=_init_worker,
        initargs=(protocol,),
    ) as pool:
        return list(pool.map(_worker_cv, tasks))


def plan_cv(
    runs: tuple[Run, ...], part2_cache: dict[Chromosome, float]
) -> tuple[list[Chromosome | None], list[dict[str, int]]]:
    # None désigne le défaut, évalué séparément, pas un tuple de Q2.
    tasks = [None]
    pending = set()
    counts = []
    for run in runs:
        count = dict.fromkeys(CV_COUNT_KEYS, 0)
        count["requests"] = len(run.candidates)
        for candidate in run.candidates:
            if candidate in part2_cache:
                count["part2_cache_hits"] += 1
            elif candidate in pending:
                count["shared_new_cv_hits"] += 1
            else:
                pending.add(candidate)
                tasks.append(candidate)
                count["new_cv_computations"] += 1
        counts.append(count)
    return tasks, counts


def verify_ga_winners(
    protocol: EvaluationProtocol, runs: tuple[Run, ...], cache: dict[Chromosome, float]
) -> tuple[list[dict], dict[Chromosome, float]]:
    verification, test_cache = [], {}
    for run in runs:
        # max garde la première occurrence. Le test ne départage jamais les ex aequo.
        winner = max(run.candidates, key=cache.__getitem__)
        actual = _score(protocol.score_test(winner), "Test AG")
        if run.part2_test is None or abs(actual - run.part2_test) > TOLERANCE:
            raise ValueError(
                f"Partie 2 ({run.space}, {run.method}, graine {run.seed}) : "
                f"score test non reproduit ({actual} au lieu de {run.part2_test})"
            )
        # Une vérification par trace, même lorsque plusieurs traces ont le même gagnant.
        verification.append(
            {"part2_test_f1_macro": run.part2_test, "test_f1_macro": actual}
        )
        test_cache[winner] = actual
    return verification, test_cache


def _stats(values: list[float]) -> dict:
    return {
        "n": len(values),
        "mean": mean(values),
        "sample_std": stdev(values) if len(values) > 1 else None,
    }


def _performance(records: list[dict]) -> dict:
    return {
        key: _stats([r[key] for r in records])
        for key in ("cv_f1_macro", "test_f1_macro")
    }


def exact_sign_test(differences: list[float]) -> dict:
    positive = sum(diff > TOLERANCE for diff in differences)
    negative = sum(diff < -TOLERANCE for diff in differences)
    n = positive + negative
    p = min(1.0, 2 * sum(comb(n, k) for k in range(min(positive, negative) + 1)) / 2**n)
    return {
        "n_effective": n,
        "positive": positive,
        "negative": negative,
        "ties": len(differences) - n,
        "p_value": p,
    }


def holm(p_values: list[float]) -> list[float]:
    adjusted = [0.0] * len(p_values)
    running_max = 0.0
    for rank, i in enumerate(sorted(range(len(p_values)), key=p_values.__getitem__)):
        running_max = max(running_max, min(1.0, (len(p_values) - rank) * p_values[i]))
        adjusted[i] = running_max
    return adjusted


def _q7(runs: list[dict], default_test: float) -> dict:
    comparisons = []
    for space in SPACES:
        for selection in SELECTORS:
            method = f"ga_{selection}"
            replicates = [
                r for r in runs if r["space"] == space and r["method"] == method
            ]
            differences = [
                r["checkpoints"][str(BUDGET)]["test_f1_macro"] - default_test
                for r in replicates
            ]
            comparisons.append(
                {
                    "space": space,
                    "method": method,
                    "budget": BUDGET,
                    "seeds": [r["seed"] for r in replicates],
                    "test_differences": differences,
                    "mean_test_difference": mean(differences),
                    **exact_sign_test(differences),
                }
            )
    for comparison, p in zip(
        comparisons, holm([c["p_value"] for c in comparisons]), strict=True
    ):
        comparison["p_value_holm"] = p
    return {
        "test": "exact_sign_two_sided",
        "unit": "search_seed",
        "correction": "Holm",
        "tie_tolerance": TOLERANCE,
        "comparisons": comparisons,
        "interpretation": (
            "Comparaisons conditionnelles au jeu de données et au découpage fixes. "
            "Avec au plus trois graines par comparaison, puissance faible : "
            "la plus petite p-valeur brute possible est 0,25 ; "
            "une absence de significativité ne démontre pas une équivalence."
        ),
    }


def run_benchmark(
    protocol: EvaluationProtocol, part2_report: dict, jobs: int = 1
) -> dict:
    if jobs < 1:
        raise ValueError("--jobs doit être strictement positif")
    ga_runs, part2_cache = validate_ga_report(part2_report, protocol)
    plans = ga_runs + classical_runs()
    tasks, counts = plan_cv(plans, part2_cache)
    # Vérification rapide avant les nouveaux CV ; n'agit ni sur les tuples ni sur leur ordre.
    verified, test_cache = verify_ga_winners(protocol, ga_runs, part2_cache)
    scores = evaluate_cv_tasks(protocol, tasks, jobs)
    default_cv, *new_cv = [_score(score, "Calcul CV") for score in scores]
    cv_cache = {**part2_cache, **dict(zip(tasks[1:], new_cv, strict=True))}

    model = default_forest().fit(protocol.x_train, protocol.y_train)
    default_test = macro_f1(model, protocol.x_test, protocol.y_test)
    default = {
        "params": model.get_params(deep=False),
        "cv_f1_macro": default_cv,
        "test_f1_macro": default_test,
        "cv_accounting": dict.fromkeys(CV_COUNT_KEYS, 0)
        | {"requests": 1, "new_cv_computations": 1},
    }
    runs = []
    groups = {space: {} for space in SPACES}
    for i, (run, count) in enumerate(zip(plans, counts, strict=True)):
        evaluations = tuple(Individual(c, cv_cache[c]) for c in run.candidates)
        bests = prefix_bests(evaluations)
        position = {c: index for index, c in enumerate(run.candidates, start=1)}
        budget = len(evaluations)
        checkpoints = {}
        for end in sorted({COMMON_BUDGET, BUDGET, budget}):
            if end > budget:
                continue
            best = bests[end - 1]
            if best.chromosome not in test_cache:
                test_cache[best.chromosome] = _score(
                    protocol.score_test(best.chromosome), "Test"
                )
            checkpoint = {
                "evaluation": position[best.chromosome],
                **measured(best),
                "test_f1_macro": verified[i]["test_f1_macro"]
                if i < len(ga_runs) and end == budget
                else test_cache[best.chromosome],
            }
            checkpoints[str(end)] = checkpoint
            methods = groups[run.space].setdefault(str(end), {})
            methods.setdefault(run.method, []).append(checkpoint)
        result = {
            "space": run.space,
            "method": run.method,
            "seed": run.seed,
            "budget": budget,
            "cv_accounting": count,
            "evaluations": [measured(ev) for ev in evaluations],
            "best_cv_trajectory": [ev.fitness for ev in bests],
            "checkpoints": checkpoints,
        }
        if i < len(ga_runs):
            result["part2_winner_verification"] = verified[i]
        runs.append(result)

    return {
        "report_version": 1,
        "versions": _versions(),
        "protocol": {
            **_protocol_metadata(protocol),
            "jobs": jobs,
            "random_seeds": list(DEFAULT_SEEDS),
            "random_sampling": "Random(seed).sample(range(space.size), 124), then decode",
            "grid_parameter_order": PARAMETER_NAMES,
            "grid_order": "Cartesian product in parameter order, last parameter varies fastest",
            "grid_domains": {
                "small": dict(
                    zip(PARAMETER_NAMES, SPACES["small"].domains, strict=True)
                ),
                "large": dict(zip(PARAMETER_NAMES, LARGE_GRID, strict=True)),
            },
        },
        "cv_accounting": {
            **{
                key: default["cv_accounting"][key] + sum(c[key] for c in counts)
                for key in CV_COUNT_KEYS
            },
            "distinct_tuples_in_part2": len(part2_cache),
        },
        "default": default,
        "runs": runs,
        "summary": {
            "default": _performance([default]),
            **{
                space: {
                    budget: {
                        method: _performance(records)
                        for method, records in methods.items()
                    }
                    for budget, methods in budgets.items()
                }
                for space, budgets in groups.items()
            },
        },
        "q7": _q7(runs, default_test),
    }


def check_trace_source(report: dict, data_digest: str, trace_digest: str) -> None:
    sources = report.get("sources") if isinstance(report, dict) else None
    if isinstance(sources, dict) and sources.get("data_sha256") == data_digest:
        return
    if sources is None and (data_digest, trace_digest) == (
        LEGACY_DATA_SHA256,
        LEGACY_PART2_SHA256,
    ):
        return
    raise ValueError("Partie 2 : l'empreinte du CSV ne correspond pas au rapport")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument(
        "--data", type=Path, default=DEFAULT_DATA, help="CSV source de la Partie 2"
    )
    parser.add_argument(
        "--part2", type=Path, default=DEFAULT_PART2, help="JSON de la Partie 2"
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=1,
        help="processus CV (un tuple par processus à la fois)",
    )
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("--jobs doit être strictement positif")
    try:
        trace = args.part2.read_bytes()
        data = args.data.read_bytes()
        sources = {
            "data_sha256": sha256(data).hexdigest(),
            "part2_sha256": sha256(trace).hexdigest(),
        }
        part2_report = json.loads(trace)
        check_trace_source(
            part2_report, sources["data_sha256"], sources["part2_sha256"]
        )
        protocol = EvaluationProtocol.from_csv_bytes(data)
        report = run_benchmark(protocol, part2_report, args.jobs)
        report["sources"] = sources
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

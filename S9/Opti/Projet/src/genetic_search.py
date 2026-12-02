from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import prod
from random import Random

Gene = int | str
Chromosome = tuple[Gene, ...]
PARAMETER_NAMES = (
    "n_estimators",
    "max_depth",
    "max_features",
    "min_samples_split",
    "min_samples_leaf",
    "criterion",
)
POPULATION_SIZE = 4
GENERATIONS = 30
BUDGET = POPULATION_SIZE * (1 + GENERATIONS)
CROSSOVER_PROBABILITY = 0.8
MUTATION_PROBABILITY = 1 / len(PARAMETER_NAMES)
TOURNAMENT_SIZE = 3
MAX_CHILD_ATTEMPTS = 16


@dataclass(frozen=True)
class SearchSpace:
    domains: tuple[tuple[Gene, ...], ...]

    @property
    def size(self) -> int:
        return prod(map(len, self.domains))

    def decode(self, index: int) -> Chromosome:
        if not 0 <= index < self.size:
            raise ValueError("Indice hors de l'espace de recherche")
        genes = []
        for domain in reversed(self.domains):
            index, digit = divmod(index, len(domain))
            genes.append(domain[digit])
        return tuple(reversed(genes))

    def encode(self, chromosome: Chromosome) -> int:
        index = 0
        for domain, gene in zip(self.domains, chromosome, strict=True):
            index = index * len(domain) + domain.index(gene)
        return index

    def unseen_uniform(self, seen: set[Chromosome], rng: Random) -> Chromosome:
        # Tirer un rang dans le complément, puis sauter les indices exclus.
        # Évite de matérialiser le grand espace, même en cas de collisions.
        index = rng.randrange(self.size - len(seen))
        for excluded in sorted(map(self.encode, seen)):
            if excluded > index:
                break
            index += 1
        return self.decode(index)


SPACES = {
    "small": SearchSpace(
        ((50, 100), (5, 10, 20), (3, 6, 12), (2, 10), (1, 4), ("gini", "entropy"))
    ),
    "large": SearchSpace(
        (
            tuple(range(10, 501, 10)),
            tuple(range(1, 31)),
            tuple(range(1, 37)),
            tuple(range(2, 21)),
            tuple(range(1, 11)),
            ("gini", "entropy"),
        )
    ),
}


def parameters(chromosome: Chromosome) -> dict[str, Gene]:
    return dict(zip(PARAMETER_NAMES, chromosome, strict=True))


@dataclass(frozen=True)
class Individual:
    chromosome: Chromosome
    fitness: float


def roulette(population: Sequence[Individual], rng: Random) -> Individual:
    weights = [individual.fitness for individual in population]
    if not any(weights):
        return rng.choice(population)
    return rng.choices(population, weights=weights, k=1)[0]


def tournament(population: Sequence[Individual], rng: Random) -> Individual:
    # max conserve le premier maximum : entre ex aequo, l'ordre du tirage tranche.
    candidates = rng.sample(population, TOURNAMENT_SIZE)
    return max(candidates, key=lambda individual: individual.fitness)


SELECTORS = {"roulette": roulette, "tournament": tournament}


def child(
    first: Chromosome, second: Chromosome, space: SearchSpace, rng: Random
) -> Chromosome:
    if rng.random() < CROSSOVER_PROBABILITY:
        genes = [
            a if rng.random() < 0.5 else b for a, b in zip(first, second, strict=True)
        ]
    else:
        genes = list(first)
    for i, domain in enumerate(space.domains):
        if rng.random() < MUTATION_PROBABILITY:
            genes[i] = rng.choice([value for value in domain if value != genes[i]])
    return tuple(genes)


def replace(elite: Individual, children: Sequence[Individual]) -> list[Individual]:
    # Le tri stable privilégie l'élite en cas d'égalité, puis l'ordre d'évaluation.
    return sorted([elite, *children], key=lambda ind: ind.fitness, reverse=True)[
        :POPULATION_SIZE
    ]


@dataclass(frozen=True)
class Generation:
    evaluations: int
    best: Individual


@dataclass(frozen=True)
class SearchResult:
    evaluations: tuple[Individual, ...]
    history: tuple[Generation, ...]
    uniform_fallbacks: int

    @property
    def best(self) -> Individual:
        return self.history[-1].best


def search(
    space: SearchSpace,
    selection: str,
    seed: int,
    evaluate: Callable[[Chromosome], float],
) -> SearchResult:
    if space.size < BUDGET:
        raise ValueError(f"L'espace doit contenir au moins {BUDGET} configurations")
    select = SELECTORS[selection]
    rng = Random(seed)
    # Le nombre de tirages propres à une sélection ne décale pas, à lui seul,
    # les tirages d'initialisation, de croisement ou de mutation.
    selection_rng = Random(rng.getrandbits(64))
    seen: set[Chromosome] = set()
    evaluations: list[Individual] = []
    history: list[Generation] = []
    uniform_fallbacks = 0

    def evaluate_new(chromosome: Chromosome) -> Individual:
        fitness = float(evaluate(chromosome))
        if not 0.0 <= fitness <= 1.0:
            raise ValueError("Le F1 macro doit être compris entre 0 et 1")
        individual = Individual(chromosome, fitness)
        seen.add(chromosome)
        evaluations.append(individual)
        return individual

    population = [
        evaluate_new(space.decode(i))
        for i in rng.sample(range(space.size), POPULATION_SIZE)
    ]
    elite = max(population, key=lambda individual: individual.fitness)
    history.append(Generation(len(evaluations), elite))

    for _ in range(GENERATIONS):
        children = []
        for _ in range(POPULATION_SIZE):
            for _ in range(MAX_CHILD_ATTEMPTS):
                first, second = (
                    select(population, selection_rng),
                    select(population, selection_rng),
                )
                candidate = child(first.chromosome, second.chromosome, space, rng)
                if candidate not in seen:
                    break
            else:
                candidate = space.unseen_uniform(seen, rng)
                uniform_fallbacks += 1
            children.append(evaluate_new(candidate))
        population = replace(elite, children)
        elite = population[0]
        history.append(Generation(len(evaluations), elite))

    return SearchResult(tuple(evaluations), tuple(history), uniform_fallbacks)

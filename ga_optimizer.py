from pathlib import Path

import numpy as np
import pandas as pd

POP_SIZE = 100
GENERATIONS = 200
CROSSOVER_RATE = 0.85
MUTATION_RATE = 0.02
CHROM_LEN = 7
GENE_MIN = 0
GENE_MAX = 30
TOURNAMENT_SIZE = 5
ELITE_COUNT = 5
W1 = 0.5
W2 = 0.3
W3 = 0.2
COST_PER_MM = 0.05


def load_data(base_dir):
    """Load the processed weather and Goldilocks data.

    Args:
        base_dir: Project root directory containing the data folder.

    Returns:
        A tuple of (weather dataframe, goldilocks dataframe).
    """
    base_path = Path(base_dir)
    weather_path = base_path / "data" / "processed" / "coffee_weather_merged_cleaned.csv"
    goldilocks_path = base_path / "data" / "processed" / "coffee_goldilocks.csv"
    df_weather = pd.read_csv(weather_path)
    df_goldilocks = pd.read_csv(goldilocks_path)
    return df_weather, df_goldilocks


def extract_targets(df_goldilocks):
    """Extract the coffee target ranges from the Goldilocks dataset.

    Args:
        df_goldilocks: DataFrame containing coffee target statistics.

    Returns:
        A tuple of (rainfall_target, temperature_target, humidity_target).
    """
    rainfall_target = float(df_goldilocks.loc[df_goldilocks.iloc[:, 0] == "Rainfall_mm_coffee", "mean"].iloc[0])
    temp_target = float(df_goldilocks.loc[df_goldilocks.iloc[:, 0] == "Temp_Avg_C_coffee", "mean"].iloc[0])
    humidity_target = float(df_goldilocks.loc[df_goldilocks.iloc[:, 0] == "Humidity_Pct_coffee", "mean"].iloc[0])
    return rainfall_target, temp_target, humidity_target


def extract_weather_window(df_weather, window_size=CHROM_LEN):
    """Select a representative dry-season weather window.

    Args:
        df_weather: Weather dataframe with daily observations.
        window_size: Number of consecutive days to return.

    Returns:
        A weather dataframe slice of length window_size.
    """
    dry = df_weather[df_weather["Season"].str.lower() == "dry"].reset_index(drop=True)
    if len(dry) >= window_size:
        return dry.iloc[:window_size].copy().reset_index(drop=True)
    return df_weather.iloc[:window_size].copy().reset_index(drop=True)


def init_population(pop_size, chrom_len, gene_min, gene_max, rng):
    """Create a random initial GA population.

    Args:
        pop_size: Number of chromosomes in the population.
        chrom_len: Number of genes per chromosome.
        gene_min: Minimum gene value.
        gene_max: Maximum gene value.
        rng: NumPy random number generator.

    Returns:
        A 2D NumPy array of random integer chromosomes.
    """
    return rng.integers(gene_min, gene_max + 1, size=(pop_size, chrom_len))


def compute_yield_score(chromosome, weather_window, rainfall_target):
    """Score a chromosome by closeness to the rainfall target.

    Args:
        chromosome: Irrigation schedule as a NumPy array.
        weather_window: Seven-day weather dataframe.
        rainfall_target: Target weekly rainfall in mm.

    Returns:
        A non-negative yield score.
    """
    weekly_effective_rainfall = float(weather_window["Rainfall_mm_weather"].iloc[:len(chromosome)].sum() + chromosome.sum())
    rainfall_error = abs(weekly_effective_rainfall - rainfall_target)
    scale = max(rainfall_target * 0.25, 1.0)
    rainfall_score = float(np.exp(-((rainfall_error / scale) ** 2)) * 100.0)

    temp_penalty = float(weather_window["Temp_Deviation_C"].abs().mean()) if "Temp_Deviation_C" in weather_window.columns else 0.0
    stress_penalty = float(weather_window["Climate_Stress_Index"].mean()) if "Climate_Stress_Index" in weather_window.columns else 0.0
    penalty = min(15.0, (temp_penalty * 1.5) + (stress_penalty * 5.0))
    return max(0.0, rainfall_score - penalty)


def compute_water_efficiency(chromosome):
    """Compute an efficiency reward for using less water.

    Args:
        chromosome: Irrigation schedule as a NumPy array.

    Returns:
        Water efficiency score in the range (0, 1].
    """
    total_water = float(np.sum(chromosome))
    return 1.0 / (total_water + 1.0)


def compute_cost_penalty(chromosome, cost_per_mm=COST_PER_MM):
    """Compute the pumping cost penalty for a chromosome.

    Args:
        chromosome: Irrigation schedule as a NumPy array.
        cost_per_mm: Cost per mm of pumped water.

    Returns:
        Cost penalty as a positive float.
    """
    total_water = float(np.sum(chromosome))
    return total_water * cost_per_mm


def evaluate_chromosome(chromosome, weather_window, rainfall_target):
    """Evaluate one chromosome against the fitness function.

    Args:
        chromosome: Irrigation schedule as a NumPy array.
        weather_window: Seven-day weather dataframe.
        rainfall_target: Target weekly rainfall in mm.

    Returns:
        A tuple of (yield_score, water_efficiency, cost_penalty, fitness).
    """
    yield_score = compute_yield_score(chromosome, weather_window, rainfall_target)
    water_efficiency = compute_water_efficiency(chromosome)
    cost_penalty = compute_cost_penalty(chromosome)
    fitness = (W1 * yield_score) + (W2 * (water_efficiency * 100.0)) - (W3 * cost_penalty)
    return yield_score, water_efficiency, cost_penalty, fitness


def evaluate_population(population, weather_window, rainfall_target):
    """Evaluate fitness for every chromosome in the population.

    Args:
        population: 2D NumPy array of chromosomes.
        weather_window: Seven-day weather dataframe.
        rainfall_target: Target weekly rainfall in mm.

    Returns:
        A 1D NumPy array of fitness scores.
    """
    scores = np.zeros(len(population), dtype=float)
    for i, chromosome in enumerate(population):
        _, _, _, fitness = evaluate_chromosome(chromosome, weather_window, rainfall_target)
        scores[i] = fitness
    return scores


def tournament_selection(population, scores, tournament_size, rng):
    """Select one parent using tournament selection.

    Args:
        population: 2D NumPy array of chromosomes.
        scores: Fitness scores for the population.
        tournament_size: Number of contenders in each tournament.
        rng: NumPy random number generator.

    Returns:
        The selected chromosome as a 1D NumPy array.
    """
    indices = rng.choice(len(population), size=tournament_size, replace=False)
    best_index = indices[np.argmax(scores[indices])]
    return population[best_index].copy()


def single_point_crossover(parent1, parent2, crossover_rate, rng):
    """Create two offspring using single-point crossover.

    Args:
        parent1: First parent chromosome.
        parent2: Second parent chromosome.
        crossover_rate: Probability of applying crossover.
        rng: NumPy random number generator.

    Returns:
        A tuple containing two child chromosomes.
    """
    if rng.random() > crossover_rate:
        return parent1.copy(), parent2.copy()
    point = rng.integers(1, len(parent1))
    child1 = np.concatenate([parent1[:point], parent2[point:]])
    child2 = np.concatenate([parent2[:point], parent1[point:]])
    return child1, child2


def mutate(chromosome, mutation_rate, gene_min, gene_max, rng):
    """Mutate a chromosome by randomly replacing genes.

    Args:
        chromosome: Input chromosome.
        mutation_rate: Probability of mutating each gene.
        gene_min: Minimum allowed gene value.
        gene_max: Maximum allowed gene value.
        rng: NumPy random number generator.

    Returns:
        A mutated chromosome as a 1D NumPy array.
    """
    mutated = chromosome.copy()
    mutation_mask = rng.random(len(mutated)) < mutation_rate
    if mutation_mask.any():
        mutated[mutation_mask] = rng.integers(gene_min, gene_max + 1, size=int(mutation_mask.sum()))
    return mutated


def run_ga(weather_window, rainfall_target, seed=None, pop_size=POP_SIZE, generations=GENERATIONS):
    """Run the full genetic algorithm optimization loop.

    Args:
        weather_window: Seven-day weather dataframe.
        rainfall_target: Target weekly rainfall in mm.
        seed: Optional random seed for reproducibility.
        pop_size: Population size.
        generations: Number of GA generations.

    Returns:
        A tuple of (best_chromosome, best_fitness_per_generation, final_population, final_scores).
    """
    rng = np.random.default_rng(seed)
    population = init_population(pop_size, CHROM_LEN, GENE_MIN, GENE_MAX, rng)
    best_fitness_per_generation = []

    initial_scores = evaluate_population(population, weather_window, rainfall_target)
    best_idx = int(np.argmax(initial_scores))
    best_chromosome = population[best_idx].copy()
    best_fitness_per_generation.append(float(initial_scores[best_idx]))

    for _ in range(generations):
        scores = evaluate_population(population, weather_window, rainfall_target)
        elite_indices = np.argsort(scores)[-ELITE_COUNT:]
        elites = population[elite_indices].copy()

        current_best_index = int(np.argmax(scores))
        current_best_fitness = float(scores[current_best_index])
        current_best_chromosome = population[current_best_index].copy()
        best_score_so_far = evaluate_chromosome(best_chromosome, weather_window, rainfall_target)[3]
        if current_best_fitness >= best_score_so_far:
            best_chromosome = current_best_chromosome

        offspring = []
        while len(offspring) < (pop_size - ELITE_COUNT):
            parent1 = tournament_selection(population, scores, TOURNAMENT_SIZE, rng)
            parent2 = tournament_selection(population, scores, TOURNAMENT_SIZE, rng)
            child1, child2 = single_point_crossover(parent1, parent2, CROSSOVER_RATE, rng)
            child1 = mutate(child1, MUTATION_RATE, GENE_MIN, GENE_MAX, rng)
            child2 = mutate(child2, MUTATION_RATE, GENE_MIN, GENE_MAX, rng)
            offspring.append(child1)
            if len(offspring) < (pop_size - ELITE_COUNT):
                offspring.append(child2)

        population = np.vstack([np.array(offspring[:pop_size - ELITE_COUNT]), elites])
        current_scores = evaluate_population(population, weather_window, rainfall_target)
        best_fitness_per_generation.append(float(np.max(current_scores)))
        updated_best_index = int(np.argmax(current_scores))
        updated_best_fitness = float(current_scores[updated_best_index])
        best_score_so_far = evaluate_chromosome(best_chromosome, weather_window, rainfall_target)[3]
        if updated_best_fitness >= best_score_so_far:
            best_chromosome = population[updated_best_index].copy()

    final_scores = evaluate_population(population, weather_window, rainfall_target)
    return best_chromosome, best_fitness_per_generation, population, final_scores


def compute_schedule_metrics(chromosome, weather_window, rainfall_target):
    """Compute summary metrics for a chromosome.

    Args:
        chromosome: Irrigation schedule as a NumPy array.
        weather_window: Seven-day weather dataframe.
        rainfall_target: Target weekly rainfall in mm.

    Returns:
        A dictionary containing yield, efficiency, cost, fitness, and irrigation totals.
    """
    yield_score, water_efficiency, cost_penalty, fitness = evaluate_chromosome(chromosome, weather_window, rainfall_target)
    return {
        "Yield Score": yield_score,
        "Water Efficiency Score": water_efficiency,
        "Cost Penalty": cost_penalty,
        "Fitness Score": fitness,
        "Total Irrigation": float(np.sum(chromosome)),
    }

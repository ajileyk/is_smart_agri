from pathlib import Path
import random

import numpy as np
import pandas as pd
from deap import base, creator, tools

POP_SIZE = 100
GENERATIONS = 200
CROSSOVER_RATE = 0.85
MUTATION_RATE = 0.02
CHROM_LEN = 7
GENE_MIN = 0
GENE_MAX = 30
TOURNAMENT_SIZE = 5
W1 = 0.5
W2 = 0.3
W3 = 0.2
COST_PER_MM = 0.05  # Internal cost unit per mm of water (base pump cost)
unit_water_cost_php_per_mm = 2.2  # 2.2 PHP per mm of water (pump cost assumption)
PHP_PER_UNIT = unit_water_cost_php_per_mm / COST_PER_MM  # Convert internal units to PHP
MAX_DAILY_IRRIGATION_MM = 30.0
WEEKLY_PUMP_CAPACITY_MM = 140.0
CAPACITY_PENALTY_PER_MM = 0.15
AQUASTAT_SCARCITY_MULTIPLIER_DEFAULT = 1.0
_SOIL_TARGETS_CACHE = None
_AQUASTAT_DEFAULTS_CACHE = None


def _read_processed_defaults_file(filename):
    """Load a processed defaults CSV from the project data folder if it exists."""
    base_path = Path(__file__).resolve().parent
    candidate = base_path / "data" / "processed" / filename
    if candidate.exists():
        return pd.read_csv(candidate)
    return None


def get_default_soil_targets():
    """Return default soil targets (N, P, K) loaded from processed artifacts if available."""
    global _SOIL_TARGETS_CACHE
    if _SOIL_TARGETS_CACHE is not None:
        return _SOIL_TARGETS_CACHE

    df = _read_processed_defaults_file("coffee_soil_targets.csv")
    if df is None or df.empty:
        _SOIL_TARGETS_CACHE = {}
        return _SOIL_TARGETS_CACHE

    row = df.iloc[0]
    targets = {}
    for nutrient in ["N", "P", "K"]:
        if nutrient in row and pd.notna(row[nutrient]):
            targets[nutrient] = float(row[nutrient])
    _SOIL_TARGETS_CACHE = targets
    return _SOIL_TARGETS_CACHE


def get_default_aquastat_settings():
    """Return default AQUASTAT settings loaded from processed artifacts if available."""
    global _AQUASTAT_DEFAULTS_CACHE
    if _AQUASTAT_DEFAULTS_CACHE is not None:
        return _AQUASTAT_DEFAULTS_CACHE

    defaults = {
        "AQUASTAT_Scarcity_Multiplier": AQUASTAT_SCARCITY_MULTIPLIER_DEFAULT,
        "AQUASTAT_Weekly_Pump_Capacity_mm": WEEKLY_PUMP_CAPACITY_MM,
    }
    df = _read_processed_defaults_file("aquastat_negros_defaults.csv")
    if df is not None and not df.empty:
        row = df.iloc[0]
        if "AQUASTAT_Scarcity_Multiplier" in row and pd.notna(row["AQUASTAT_Scarcity_Multiplier"]):
            defaults["AQUASTAT_Scarcity_Multiplier"] = float(row["AQUASTAT_Scarcity_Multiplier"])
        if "AQUASTAT_Weekly_Pump_Capacity_mm" in row and pd.notna(row["AQUASTAT_Weekly_Pump_Capacity_mm"]):
            defaults["AQUASTAT_Weekly_Pump_Capacity_mm"] = float(row["AQUASTAT_Weekly_Pump_Capacity_mm"])

    _AQUASTAT_DEFAULTS_CACHE = defaults
    return _AQUASTAT_DEFAULTS_CACHE


def _build_deap_toolbox(weather_window, rainfall_target, rainfall_col="Rainfall_mm_weather", soil_targets=None):
    """Create a DEAP toolbox for the irrigation GA."""
    if not hasattr(creator, "FitnessMax"):
        creator.create("FitnessMax", base.Fitness, weights=(1.0,))
    if not hasattr(creator, "Individual"):
        creator.create("Individual", list, fitness=creator.FitnessMax)

    toolbox = base.Toolbox()
    toolbox.register("attr_int", random.randint, GENE_MIN, GENE_MAX)
    toolbox.register("individual", tools.initRepeat, creator.Individual, toolbox.attr_int, n=CHROM_LEN)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)
    toolbox.register("mate", tools.cxOnePoint)
    toolbox.register("mutate", tools.mutUniformInt, low=GENE_MIN, up=GENE_MAX, indpb=MUTATION_RATE)
    toolbox.register("select", tools.selTournament, tournsize=TOURNAMENT_SIZE)
    toolbox.register(
        "evaluate",
        lambda individual: (
            evaluate_chromosome(
                np.asarray(individual),
                weather_window,
                rainfall_target,
                rainfall_col,
                soil_targets=soil_targets,
            )[3],
        ),
    )
    return toolbox


def load_data(base_dir):
    """Load the processed weather and Goldilocks data.

    Args:
        base_dir: Project root directory containing the data folder.

    Returns:
        A tuple of (weather dataframe, goldilocks dataframe).
    """
    base_path = Path(base_dir)
    weather_candidates = [
        base_path / "data" / "processed" / "ga_inputs" / "coffee_weather_for_ga.csv",
        base_path / "data" / "processed" / "coffee_weather_merged_cleaned.csv",
        base_path / "data" / "processed" / "coffee_weather_merged_with_soil.csv",
        base_path / "data" / "processed" / "coffee_weather_merged.csv",
    ]
    goldilocks_path = base_path / "data" / "processed" / "coffee_goldilocks.csv"

    weather_path = next((p for p in weather_candidates if p.exists()), None)
    if weather_path is None:
        raise FileNotFoundError(
            "No GA weather input found. Run preprocessing to generate data/processed/ga_inputs/coffee_weather_for_ga.csv"
        )

    df_weather = pd.read_csv(weather_path)

    # If a label column exists, enforce coffee-only integrity.
    if "label" in df_weather.columns:
        labels = set(df_weather["label"].astype(str).str.strip().str.lower().unique())
        non_coffee = {label for label in labels if label != "coffee"}
        if non_coffee:
            raise ValueError(f"GA input is not coffee-only. Found non-coffee labels: {sorted(non_coffee)}")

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


def extract_target_ranges(df_goldilocks):
    """Return min/mean/max ranges for coffee targets.

    Returns a dict with keys 'rainfall', 'temp', 'humidity' mapping to (min, mean, max).
    """
    def _row(k):
        r = df_goldilocks.loc[df_goldilocks.iloc[:, 0] == k].iloc[0]
        return float(r["min"]), float(r["mean"]), float(r["max"])

    rain = _row("Rainfall_mm_coffee")
    temp = _row("Temp_Avg_C_coffee")
    hum = _row("Humidity_Pct_coffee")
    return {"rainfall": rain, "temp": temp, "humidity": hum}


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


def compute_yield_score(
    chromosome,
    weather_window,
    rainfall_target,
    rainfall_col="Rainfall_mm_weather",
    soil_targets=None,
):
    """Score a chromosome by closeness to the rainfall target.

    Args:
        chromosome: Irrigation schedule as a NumPy array.
        weather_window: Seven-day weather dataframe.
        rainfall_target: Target weekly rainfall in mm.

    Returns:
        A non-negative yield score.
    """
    weekly_effective_rainfall = float(
        weather_window[rainfall_col].iloc[:len(chromosome)].sum() + chromosome.sum()
    )

    # Support either a scalar rainfall_target (mean) or a (min, mean, max) tuple
    if hasattr(rainfall_target, "__len__") and len(rainfall_target) == 3:
        rain_min, rain_opt, rain_max = map(float, rainfall_target)
        sigma = max((rain_max - rain_min) / 4.0, 1.0)
        rainfall_score = float(np.exp(-((weekly_effective_rainfall - rain_opt) / sigma) ** 2) * 100.0)
        # If within the Goldilocks window strongly reward to near-100
        if rain_min <= weekly_effective_rainfall <= rain_max:
            rainfall_score = max(rainfall_score, 90.0)
    else:
        rain_opt = float(rainfall_target)
        scale = max(rain_opt * 0.25, 1.0)
        rainfall_score = float(np.exp(-((weekly_effective_rainfall - rain_opt) / scale) ** 2) * 100.0)

    # Temperature deviation penalty (normalized): assume column Temp_Deviation_C exists
    temp_dev = float(weather_window["Temp_Deviation_C"].abs().mean()) if "Temp_Deviation_C" in weather_window.columns else 0.0
    # Climate_Stress_Index may be in 0-100; normalize to 0-1
    stress_raw = float(weather_window["Climate_Stress_Index"].mean()) if "Climate_Stress_Index" in weather_window.columns else 0.0
    stress_norm = min(max(stress_raw / 100.0, 0.0), 1.0)

    soil_factor = 1.0
    if soil_targets is None:
        soil_targets = get_default_soil_targets()
    if soil_targets is not None and len(soil_targets) > 0:
        target_n = float(soil_targets.get("N", 0.0))
        target_p = float(soil_targets.get("P", 0.0))
        target_k = float(soil_targets.get("K", 0.0))

        available_n = float(weather_window["N"].mean()) if "N" in weather_window.columns else target_n
        available_p = float(weather_window["P"].mean()) if "P" in weather_window.columns else target_p
        available_k = float(weather_window["K"].mean()) if "K" in weather_window.columns else target_k

        npk_distance = np.sqrt(
            ((available_n - target_n) ** 2)
            + ((available_p - target_p) ** 2)
            + ((available_k - target_k) ** 2)
        )
        soil_scale = max(abs(target_n) + abs(target_p) + abs(target_k), 1.0) * 0.15
        soil_factor = float(np.exp(-((npk_distance / soil_scale) ** 2)))

    # Penalty scaled so combined penalty is bounded (0..30)
    penalty = min(30.0, (temp_dev * 2.0) + (stress_norm * 20.0))
    return max(0.0, (rainfall_score - penalty) * soil_factor)


def compute_yield_proxy(
    chromosome,
    weather_window,
    rainfall_target,
    temp_target=None,
    humidity_target=None,
    rainfall_col="Rainfall_mm_weather",
    baseline_yield=2200.0,
    soil_n=None,
    soil_p=None,
    soil_k=None,
    soil_targets=None,
):
    """Estimate a yield proxy in kg/ha for a chromosome.

    The proxy combines rainfall fit, temperature fit, humidity fit, and climate stress
    into a bounded multiplicative factor so the result is interpretable outside the
    normalized fitness scale.
    """

    if rainfall_col not in weather_window.columns:
        rainfall_col = "Rainfall_mm_coffee" if "Rainfall_mm_coffee" in weather_window.columns else rainfall_col

    weekly_effective_rainfall = float(
        weather_window[rainfall_col].iloc[:len(chromosome)].sum() + chromosome.sum()
    ) if rainfall_col in weather_window.columns else float(chromosome.sum())

    if hasattr(rainfall_target, "__len__") and len(rainfall_target) == 3:
        rain_min, rain_opt, rain_max = map(float, rainfall_target)
        rainfall_scale = max((rain_max - rain_min) / 4.0, 1.0)
        rainfall_factor = float(np.exp(-((weekly_effective_rainfall - rain_opt) / rainfall_scale) ** 2))
    else:
        rain_opt = float(rainfall_target)
        rainfall_scale = max(rain_opt * 0.25, 1.0)
        rainfall_factor = float(np.exp(-((weekly_effective_rainfall - rain_opt) / rainfall_scale) ** 2))

    if "Temp_Avg_C_coffee" in weather_window.columns:
        temp_mean = float(weather_window["Temp_Avg_C_coffee"].mean())
    elif "Temp_Avg_C" in weather_window.columns:
        temp_mean = float(weather_window["Temp_Avg_C"].mean())
    else:
        temp_mean = float(temp_target) if temp_target is not None else 25.0

    if "Humidity_Pct_coffee" in weather_window.columns:
        humidity_mean = float(weather_window["Humidity_Pct_coffee"].mean())
    elif "Humidity_Pct" in weather_window.columns:
        humidity_mean = float(weather_window["Humidity_Pct"].mean())
    else:
        humidity_mean = float(humidity_target) if humidity_target is not None else 60.0

    temp_center = float(temp_target) if temp_target is not None else temp_mean
    humidity_center = float(humidity_target) if humidity_target is not None else humidity_mean
    temp_scale = max(abs(temp_center) * 0.12, 2.5)
    humidity_scale = max(abs(humidity_center) * 0.15, 5.0)
    temp_factor = float(np.exp(-((temp_mean - temp_center) / temp_scale) ** 2))
    humidity_factor = float(np.exp(-((humidity_mean - humidity_center) / humidity_scale) ** 2))

    temp_dev = float(weather_window["Temp_Deviation_C"].abs().mean()) if "Temp_Deviation_C" in weather_window.columns else 0.0
    stress_raw = float(weather_window["Climate_Stress_Index"].mean()) if "Climate_Stress_Index" in weather_window.columns else 0.0
    stress_norm = min(max(stress_raw / 100.0, 0.0), 1.0)
    stress_factor = max(0.5, 1.0 - (stress_norm * 0.4) - (temp_dev * 0.03))

    soil_factor = 1.0
    if soil_targets is None:
        soil_targets = get_default_soil_targets()

    if soil_targets is not None and len(soil_targets) > 0:
        target_n = float(soil_targets.get("N", 0.0))
        target_p = float(soil_targets.get("P", 0.0))
        target_k = float(soil_targets.get("K", 0.0))

        available_n = float(soil_n) if soil_n is not None else (
            float(weather_window["N"].mean()) if "N" in weather_window.columns else target_n
        )
        available_p = float(soil_p) if soil_p is not None else (
            float(weather_window["P"].mean()) if "P" in weather_window.columns else target_p
        )
        available_k = float(soil_k) if soil_k is not None else (
            float(weather_window["K"].mean()) if "K" in weather_window.columns else target_k
        )

        # Smoothly penalize deviation from coffee soil nutrient targets.
        npk_distance = np.sqrt(
            ((available_n - target_n) ** 2)
            + ((available_p - target_p) ** 2)
            + ((available_k - target_k) ** 2)
        )
        soil_scale = max(abs(target_n) + abs(target_p) + abs(target_k), 1.0) * 0.15
        soil_factor = float(np.exp(-((npk_distance / soil_scale) ** 2)))

    yield_factor = max(0.0, min(1.0, rainfall_factor * temp_factor * humidity_factor * stress_factor * soil_factor))
    return float(baseline_yield * yield_factor)


def compute_water_efficiency(chromosome):
    """Compute an efficiency reward for using less water.

    Args:
        chromosome: Irrigation schedule as a NumPy array.

    Returns:
        Water efficiency score in the range (0, 1].
    """
    total_water = float(np.sum(chromosome))
    # Efficiency scaled to 0..100 (higher is better). Less water => higher score.
    return (1.0 / (total_water + 1.0)) * 100.0


def get_aquastat_settings(weather_window=None):
    """Return AQUASTAT-based scarcity and capacity settings if available.

    If weather_window includes AQUASTAT columns, those values are used; otherwise defaults apply.
    """
    defaults = get_default_aquastat_settings()
    scarcity_multiplier = float(defaults["AQUASTAT_Scarcity_Multiplier"])
    weekly_capacity = float(defaults["AQUASTAT_Weekly_Pump_Capacity_mm"])

    if weather_window is not None and hasattr(weather_window, "columns"):
        if "AQUASTAT_Scarcity_Multiplier" in weather_window.columns:
            scarcity_multiplier = float(weather_window["AQUASTAT_Scarcity_Multiplier"].iloc[0])
        elif "AQUASTAT_Water_Stress_Index" in weather_window.columns:
            # Map water stress (0..100) to multiplier roughly in [1.0, 2.0].
            stress = float(weather_window["AQUASTAT_Water_Stress_Index"].iloc[0])
            scarcity_multiplier = 1.0 + max(0.0, stress) / 100.0

        if "AQUASTAT_Weekly_Pump_Capacity_mm" in weather_window.columns:
            weekly_capacity = float(weather_window["AQUASTAT_Weekly_Pump_Capacity_mm"].iloc[0])

    scarcity_multiplier = max(0.1, scarcity_multiplier)
    weekly_capacity = max(1.0, weekly_capacity)
    return scarcity_multiplier, weekly_capacity


def enforce_irrigation_constraints(chromosome, max_daily_irrigation=MAX_DAILY_IRRIGATION_MM):
    """Apply hard per-day irrigation caps without changing the GA flow."""
    return np.clip(np.asarray(chromosome, dtype=float), GENE_MIN, max_daily_irrigation)


def compute_capacity_penalty(chromosome, weekly_capacity_mm):
    """Soft penalty for exceeding weekly pump capacity (mm)."""
    total_irrigation = float(np.sum(chromosome))
    excess = max(0.0, total_irrigation - float(weekly_capacity_mm))
    return excess * CAPACITY_PENALTY_PER_MM


def compute_water_cost(chromosome, cost_per_mm=COST_PER_MM, scarcity_multiplier=1.0):
    """Compute pumping costs breakdown for a chromosome.

    Returns a tuple: (base_cost, daily_heavy_penalty, total_cost)
    - base_cost: proportional to total volume pumped
    - daily_heavy_penalty: additional penalty for heavy daily pumping (e.g., peak electricity)
    - total_cost: sum of base_cost and daily_heavy_penalty
    """
    effective_cost_per_mm = float(cost_per_mm) * float(scarcity_multiplier)
    total_water = float(np.sum(chromosome))
    base_cost = total_water * effective_cost_per_mm
    daily_heavy_penalty = float(np.sum(np.square(chromosome))) * (effective_cost_per_mm * 0.02)
    total_cost = base_cost + daily_heavy_penalty
    return base_cost, daily_heavy_penalty, total_cost


def convert_cost_to_php(amount, php_per_unit=PHP_PER_UNIT):
    """Convert a cost expressed in project units to Philippine Peso (PHP).

    By default this is an identity mapping; pass `php_per_unit` to set the
    conversion multiplier (PHP per cost-unit).
    """
    return float(amount * php_per_unit)


def compute_cost_penalty(chromosome, cost_per_mm=COST_PER_MM, weather_window=None):
    """Compute the pumping cost penalty for a chromosome.

    This function now delegates to `compute_water_cost` and returns the total cost value
    (keeps compatibility with earlier evaluate_chromosome callers expecting a scalar cost).
    """
    scarcity_multiplier, weekly_capacity = get_aquastat_settings(weather_window)
    _, _, total_cost = compute_water_cost(
        chromosome,
        cost_per_mm=cost_per_mm,
        scarcity_multiplier=scarcity_multiplier,
    )
    capacity_penalty = compute_capacity_penalty(chromosome, weekly_capacity)
    return total_cost + capacity_penalty


def evaluate_chromosome(
    chromosome,
    weather_window,
    rainfall_target,
    rainfall_col="Rainfall_mm_weather",
    soil_targets=None,
):
    """Evaluate one chromosome against the fitness function.

    Args:
        chromosome: Irrigation schedule as a NumPy array.
        weather_window: Seven-day weather dataframe.
        rainfall_target: Target weekly rainfall in mm.

    Returns:
        A tuple of (yield_score, water_efficiency, cost_penalty, fitness).
    """
    constrained_chromosome = enforce_irrigation_constraints(chromosome)
    yield_score = compute_yield_score(
        constrained_chromosome,
        weather_window,
        rainfall_target,
        rainfall_col,
        soil_targets=soil_targets,
    )
    water_efficiency = compute_water_efficiency(constrained_chromosome)
    cost_penalty = compute_cost_penalty(constrained_chromosome, weather_window=weather_window)

    # All components: yield_score(0..100), water_efficiency(0..100), cost_penalty(~0..n)
    fitness = (W1 * yield_score) + (W2 * water_efficiency) - (W3 * cost_penalty)
    return yield_score, water_efficiency, cost_penalty, fitness


def run_ga(
    weather_window,
    rainfall_target,
    seed=None,
    pop_size=POP_SIZE,
    generations=GENERATIONS,
    rainfall_col="Rainfall_mm_weather",
    soil_targets=None,
):
    """Run the full genetic algorithm optimization loop with DEAP.

    Args:
        weather_window: Seven-day weather dataframe.
        rainfall_target: Target weekly rainfall in mm.
        seed: Optional random seed for reproducibility.
        pop_size: Population size.
        generations: Number of GA generations.

    Returns:
        A tuple of (best_chromosome, best_fitness_per_generation, final_population, final_scores).
    """
    random.seed(seed)
    np.random.seed(seed)

    toolbox = _build_deap_toolbox(
        weather_window,
        rainfall_target,
        rainfall_col=rainfall_col,
        soil_targets=soil_targets,
    )
    population = toolbox.population(n=pop_size)
    hall_of_fame = tools.HallOfFame(1)

    for individual in population:
        individual.fitness.values = toolbox.evaluate(individual)

    best_fitness_per_generation = [float(max(individual.fitness.values[0] for individual in population))]
    hall_of_fame.update(population)

    for _ in range(generations):
        parents = toolbox.select(population, len(population))
        offspring = list(map(toolbox.clone, parents))

        for left_index in range(1, len(offspring), 2):
            if random.random() < CROSSOVER_RATE:
                toolbox.mate(offspring[left_index - 1], offspring[left_index])
                del offspring[left_index - 1].fitness.values
                del offspring[left_index].fitness.values

        for mutant in offspring:
            toolbox.mutate(mutant)
            del mutant.fitness.values

        invalid_individuals = [individual for individual in offspring if not individual.fitness.valid]
        for individual in invalid_individuals:
            individual.fitness.values = toolbox.evaluate(individual)

        population[:] = offspring
        hall_of_fame.update(population)
        best_fitness_per_generation.append(
            float(max(individual.fitness.values[0] for individual in population))
        )

    best_chromosome = np.asarray(hall_of_fame[0], dtype=int)
    final_population = np.asarray(population, dtype=int)
    final_scores = np.asarray([individual.fitness.values[0] for individual in population], dtype=float)
    return best_chromosome, best_fitness_per_generation, final_population, final_scores


def compute_schedule_metrics(
    chromosome,
    weather_window,
    rainfall_target,
    rainfall_col="Rainfall_mm_weather",
    temp_target=None,
    humidity_target=None,
    soil_targets=None,
):
    """Compute summary metrics for a chromosome.

    Args:
        chromosome: Irrigation schedule as a NumPy array.
        weather_window: Seven-day weather dataframe.
        rainfall_target: Target weekly rainfall in mm.

    Returns:
        A dictionary containing yield, efficiency, cost, fitness, and irrigation totals.
    """
    constrained_chromosome = enforce_irrigation_constraints(chromosome)
    yield_score, water_efficiency, cost_penalty, fitness = evaluate_chromosome(
        constrained_chromosome,
        weather_window,
        rainfall_target,
        rainfall_col,
        soil_targets=soil_targets,
    )
    yield_proxy = compute_yield_proxy(
        constrained_chromosome,
        weather_window,
        rainfall_target,
        temp_target=temp_target,
        humidity_target=humidity_target,
        rainfall_col=rainfall_col,
        soil_targets=soil_targets,
    )
    scarcity_multiplier, weekly_capacity = get_aquastat_settings(weather_window)
    base_cost, daily_heavy_penalty, total_cost = compute_water_cost(
        constrained_chromosome,
        scarcity_multiplier=scarcity_multiplier,
    )
    capacity_penalty = compute_capacity_penalty(constrained_chromosome, weekly_capacity)
    total_cost_with_capacity = total_cost + capacity_penalty
    total_cost_php = convert_cost_to_php(total_cost_with_capacity)

    return {
        "Yield Score": yield_score,
        "Yield Proxy (kg/ha)": yield_proxy,
        "Water Efficiency Score": water_efficiency,
        "Cost Penalty": cost_penalty,
        "Water Cost": base_cost,
        "Pump Penalty": daily_heavy_penalty,
        "Capacity Penalty": capacity_penalty,
        "AQUASTAT Scarcity Multiplier": scarcity_multiplier,
        "Weekly Pump Capacity (mm)": weekly_capacity,
        "Total Cost": total_cost_with_capacity,
        "Total Cost (PHP)": total_cost_php,
        "Fitness Score": fitness,
        "Total Irrigation": float(np.sum(constrained_chromosome)),
    }


# ------------------------
# Phase 3: Evolutionary Process (explicit operators)
# ------------------------


def init_population(pop_size, chrom_len=CHROM_LEN, gene_min=GENE_MIN, gene_max=GENE_MAX):
    """Create an initial population of integer chromosomes.

    Returns an ndarray of shape (pop_size, chrom_len) with dtype int.
    """
    return np.random.randint(gene_min, gene_max + 1, size=(pop_size, chrom_len), dtype=int)


def tournament_selection(population, fitness_scores, tournsize=TOURNAMENT_SIZE):
    """Select one individual using tournament selection and return a copy."""
    idxs = np.random.choice(len(population), size=tournsize, replace=False)
    best_idx = idxs[np.argmax(fitness_scores[idxs])]
    return population[best_idx].copy()


def single_point_crossover(parent1, parent2):
    """Single-point crossover between two 1-D integer arrays."""
    if len(parent1) != len(parent2):
        raise ValueError("Parents must have same length")
    if len(parent1) < 2:
        return parent1.copy(), parent2.copy()
    point = np.random.randint(1, len(parent1))
    child1 = np.concatenate([parent1[:point], parent2[point:]]).astype(int)
    child2 = np.concatenate([parent2[:point], parent1[point:]]).astype(int)
    # Clip to gene bounds
    child1 = np.clip(child1, GENE_MIN, GENE_MAX)
    child2 = np.clip(child2, GENE_MIN, GENE_MAX)
    child1 = enforce_irrigation_constraints(child1).astype(int)
    child2 = enforce_irrigation_constraints(child2).astype(int)
    return child1, child2


def mutate_chromosome(chromosome, mutation_rate=MUTATION_RATE, gene_min=GENE_MIN, gene_max=GENE_MAX):
    """Per-gene uniform integer mutation."""
    mutated = chromosome.copy()
    for i in range(len(mutated)):
        if np.random.random() < mutation_rate:
            mutated[i] = np.random.randint(gene_min, gene_max + 1)
    return enforce_irrigation_constraints(mutated).astype(int)


def run_evolutionary_loop(
    weather_window,
    rainfall_target,
    seed=None,
    pop_size=POP_SIZE,
    generations=GENERATIONS,
    crossover_rate=CROSSOVER_RATE,
    mutation_rate=MUTATION_RATE,
    elite_count=5,
    tournament_size=TOURNAMENT_SIZE,
    rainfall_col="Rainfall_mm_weather",
):
    """A plain-NumPy GA implementation (no DEAP) that follows Phase 3 steps.

    Returns (best_chromosome, best_fitness_per_generation, final_population, final_scores)
    """
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)

    population = init_population(pop_size)
    fitness_scores = np.zeros(pop_size, dtype=float)

    # initial evaluation
    for i in range(pop_size):
        fitness_scores[i] = evaluate_chromosome(population[i], weather_window, rainfall_target, rainfall_col)[3]

    best_fitness_per_generation = [float(fitness_scores.max())]

    for gen in range(generations):
        # elitism: preserve top individuals
        elite_idxs = np.argsort(fitness_scores)[-elite_count:][::-1]
        elites = population[elite_idxs].copy()

        offspring = []
        while len(offspring) < (pop_size - elite_count):
            # selection
            p1 = tournament_selection(population, fitness_scores, tournsize=tournament_size)
            p2 = tournament_selection(population, fitness_scores, tournsize=tournament_size)

            # crossover
            if np.random.random() < crossover_rate:
                c1, c2 = single_point_crossover(p1, p2)
            else:
                c1, c2 = p1.copy(), p2.copy()

            # mutation
            c1 = mutate_chromosome(c1, mutation_rate)
            c2 = mutate_chromosome(c2, mutation_rate)

            offspring.append(c1)
            if len(offspring) < (pop_size - elite_count):
                offspring.append(c2)

        population = np.vstack([np.array(offspring[: pop_size - elite_count]), elites])

        # evaluate new population
        for i in range(len(population)):
            fitness_scores[i] = evaluate_chromosome(population[i], weather_window, rainfall_target, rainfall_col)[3]

        best_fitness_per_generation.append(float(fitness_scores.max()))

    best_idx = int(np.argmax(fitness_scores))
    best_chromosome = population[best_idx].copy()
    final_scores = fitness_scores.copy()
    return best_chromosome, best_fitness_per_generation, population, final_scores

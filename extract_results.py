#!/usr/bin/env python
"""Extract current results from GA for documentation."""
import sys
sys.path.insert(0, '.')
import pandas as pd
import numpy as np
from pathlib import Path
import ga_optimizer

# Load data
weather_df, goldilocks_df = ga_optimizer.load_data(Path.cwd())
rainfall_target, temp_target, humidity_target = ga_optimizer.extract_targets(goldilocks_df)
soil_targets = ga_optimizer.get_default_soil_targets()
weather_window = ga_optimizer.extract_weather_window(weather_df, window_size=7)
rainfall_column = 'Rainfall_mm_weather'

print("=" * 70)
print("GA OPTIMIZATION RESULTS")
print("=" * 70)

# Run GA with seed 42
best_chromosome, best_fitness_per_generation, final_population, final_scores = ga_optimizer.run_ga(
    weather_window,
    rainfall_target,
    seed=42,
    rainfall_col=rainfall_column,
    soil_targets=soil_targets,
)

best_fitness = max(best_fitness_per_generation)
print(f"\nSingle Run (Seed 42):")
print(f"  Best Fitness: {best_fitness:.2f}")
print(f"  Best Chromosome: {best_chromosome}")
print(f"  Total Irrigation: {best_chromosome.sum():.2f} mm")

# Compute metrics
main_metrics = ga_optimizer.compute_schedule_metrics(
    best_chromosome,
    weather_window,
    rainfall_target,
    rainfall_col=rainfall_column,
    temp_target=temp_target,
    humidity_target=humidity_target,
    soil_targets=soil_targets,
)

print(f"\nMain Metrics (Seed 42):")
print(f"  Fitness Score: {main_metrics.get('Fitness Score', 0):.2f}")
yield_key = 'Yield Proxy (kg/ha)'
print(f"  Yield Proxy: {main_metrics.get(yield_key, 0):.1f} kg/ha")
print(f"  Total Cost: {main_metrics.get('Total Cost', 0):.2f} units")
cost_php_key = 'Total Cost (PHP)'
if cost_php_key in main_metrics:
    print(f"  Total Cost (PHP): {main_metrics.get(cost_php_key, 0):.2f}")

# Multi-run stability
print("\n" + "=" * 70)
print("MULTI-RUN STABILITY ANALYSIS (5 runs)")
print("=" * 70)

run_seeds = (7, 21, 42, 84, 168)
fitness_values = []
yield_values = []
cost_values = []

for i, seed in enumerate(run_seeds, 1):
    run_best_chrom, run_fitness_hist, _, _ = ga_optimizer.run_ga(
        weather_window,
        rainfall_target,
        seed=seed,
        rainfall_col=rainfall_column,
        soil_targets=soil_targets,
    )
    run_metrics = ga_optimizer.compute_schedule_metrics(
        run_best_chrom,
        weather_window,
        rainfall_target,
        rainfall_col=rainfall_column,
        temp_target=temp_target,
        humidity_target=humidity_target,
        soil_targets=soil_targets,
    )
    run_fitness = run_metrics.get('Fitness Score', 0)
    run_yield = run_metrics.get(yield_key, 0)
    run_cost = run_metrics.get('Total Cost', 0)
    
    fitness_values.append(run_fitness)
    yield_values.append(run_yield)
    cost_values.append(run_cost)
    
    print(f"\nRun {i} (Seed {seed}):")
    print(f"  Fitness: {run_fitness:.2f}")
    print(f"  Yield: {run_yield:.1f} kg/ha")
    print(f"  Cost: {run_cost:.2f}")

print(f"\n" + "=" * 70)
print(f"SUMMARY STATISTICS:")
print(f"Mean Fitness: {np.mean(fitness_values):.2f}")
print(f"Std Dev Fitness: {np.std(fitness_values):.4f}")
print(f"Min Fitness: {np.min(fitness_values):.2f}")
print(f"Max Fitness: {np.max(fitness_values):.2f}")
print("=" * 70)

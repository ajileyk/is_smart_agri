import numpy as np
import pandas as pd

from ga_optimizer import (
    compute_yield_score,
    compute_water_efficiency,
    compute_cost_penalty,
    evaluate_chromosome,
    extract_target_ranges,
)


def make_goldilocks_df():
    # Match the CSV layout where the first column holds keys
    return pd.DataFrame(
        {
            "": [
                "Rainfall_mm_coffee",
                "Temp_Avg_C_coffee",
                "Humidity_Pct_coffee",
            ],
            "min": [100.0, 23.0, 50.0],
            "mean": [150.0, 25.0, 60.0],
            "max": [200.0, 27.0, 70.0],
        }
    )


def make_weather(rainfalls, temp_dev=None, stress=None, col_name="Rainfall_mm_weather"):
    n = len(rainfalls)
    return pd.DataFrame(
        {
            col_name: list(rainfalls),
            "Temp_Deviation_C": [0.0] * n if temp_dev is None else list(temp_dev),
            "Climate_Stress_Index": [0.0] * n if stress is None else list(stress),
        }
    )


def test_yield_within_range_high_score():
    gr = extract_target_ranges(make_goldilocks_df())
    rain_range = gr["rainfall"]
    # weekly sum = 140 which is inside 100..200
    weather = make_weather([20] * 7)
    chrom = np.zeros(7, dtype=int)
    ys = compute_yield_score(chrom, weather, rain_range, rainfall_col="Rainfall_mm_weather")
    assert ys >= 90.0, f"Expected high yield score inside Goldilocks, got {ys}"


def test_yield_outside_range_decreases():
    gr = extract_target_ranges(make_goldilocks_df())
    rain_range = gr["rainfall"]
    weather_low = make_weather([0] * 7)
    chrom_zero = np.zeros(7, dtype=int)
    ys_low = compute_yield_score(chrom_zero, weather_low, rain_range, rainfall_col="Rainfall_mm_weather")

    weather_ok = make_weather([20] * 7)
    ys_ok = compute_yield_score(chrom_zero, weather_ok, rain_range, rainfall_col="Rainfall_mm_weather")
    assert ys_ok > ys_low, "Yield score should be higher when weekly rainfall moves toward the Goldilocks range"


def test_efficiency_and_cost_behavior():
    # efficiency: less total water -> higher score
    chrom_small = np.zeros(7, dtype=int)
    chrom_large = np.full(7, 5, dtype=int)  # total 35
    eff_small = compute_water_efficiency(chrom_small)
    eff_large = compute_water_efficiency(chrom_large)
    assert eff_small > eff_large, "Efficiency should be higher for smaller total irrigation"

    # cost: same total but concentrated days should cost more due to squared penalty
    chrom_conc = np.array([10, 0, 0, 0, 0, 0, 0])
    chrom_spread = np.array([2, 2, 2, 2, 2, 0, 0])  # same total = 10
    cost_conc = compute_cost_penalty(chrom_conc)
    cost_spread = compute_cost_penalty(chrom_spread)
    assert cost_conc > cost_spread, "Concentrated pumping should yield higher cost penalty than spread pumping with same total"


def test_evaluate_fitness_improves_when_within_range():
    gr = extract_target_ranges(make_goldilocks_df())
    rain_range = gr["rainfall"]
    weather = make_weather([0] * 7)

    # chromosome that brings weekly total close to optimal
    chrom_good = np.full(7, int(rain_range[1] // 7), dtype=int)
    chrom_bad = np.zeros(7, dtype=int)

    fit_good = evaluate_chromosome(chrom_good, weather, rain_range, rainfall_col="Rainfall_mm_weather")[3]
    fit_bad = evaluate_chromosome(chrom_bad, weather, rain_range, rainfall_col="Rainfall_mm_weather")[3]
    assert fit_good > fit_bad, "Chromosome that reaches Goldilocks weekly rainfall should have higher fitness"

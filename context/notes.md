# Project Notes: Smart Coffee Irrigation in Negros Highlands

## 1. Crop & Location Selection
* **Crop:** Coffee (Arabica/Robusta)
* **Location:** Negros Highlands (e.g., Mt. Kanlaon, Murcia, Minoyan)
* **Why this choice?**
  * **Local Relevance:** Negros has a massive local initiative to rejuvenate its highland coffee industry.
  * **Biological Fit for AI:** Coffee has highly complex watering needs. It requires a *dry stress phase* to trigger uniform blossoming, followed immediately by *consistent watering* for cherry development. Traditional fixed-schedule timers fail at this; our Genetic Algorithm (GA) will excel at finding this balance.

## 2. Why Genetic Algorithms (GA) instead of Machine Learning (ML)?
* **The ML Problem:** Standard Machine Learning models (like Neural Networks or Random Forests) are *predictive*. They require massive datasets of historical weather mapped to literal final yield amounts (e.g., "500kg") to learn. Agricultural daily weather data often has near-zero linear correlation with final yields, making ML training a headache.
* **The GA Solution:** Genetic Algorithms are *prescriptive* optimization tools. They don't learn from historical yield data. Instead, they test thousands of random schedules, score them based on biological rules, and "evolve" the mathematically best 7-day schedule.

## 3. The "Yield" Proxy (How we avoid the missing Yield column)
* **The Setup:** Since we are using a GA, we do not need a literal "Yield" column in our dataset. We substitute it with a **Yield Score**.
* **The Execution:**
  * **Data Lead (Person A):** Looks at the **UCI Crop Recommendation Dataset**, filters for `coffee`, and extracts the biological "Goldilocks Zone" (e.g., ideal weekly rainfall, ideal temperature range).
  * **Programmer (Person B):** Writes a Python scoring function. If the GA's scheduled water + natural NASA rainfall hits the exact biological target found by Person A, the schedule gets 100 points (a perfect `yield_score`). If it over-waters or under-waters, points are deducted.

## 4. Data Selection: What to Keep and What to Ignore
When looking at the UCI Dataset and NASA API, here is how we treat the data variables:

* **Dynamic Weather (KEEP):** `Rainfall_mm`, `Temp_Avg_C`, `Humidity_Pct`
  * *Reason:* These change daily. The GA needs these to evaluate its 7-day schedule (e.g., "It's going to rain 20mm tomorrow, so I will pump 0mm today").
* **Static Soil Data (IGNORE):** `N` (Nitrogen), `P` (Phosphorus), `K` (Potassium), `pH`
  * *Reason:* This is an *irrigation* optimizer, not a fertilizer optimizer. Soil nutrients take months to change, not days. *Assumption to state in paper:* The farmer maintains baseline optimal soil conditions.
* **Calculated Metrics (COMPUTE ON THE FLY):**
  * `water_efficiency_score`: Points awarded inversely to the volume of water the GA decides to pump.
  * `cost_penalty`: Points subtracted based on the volume of water pumped, simulating the electricity costs of running the physical water pumps.
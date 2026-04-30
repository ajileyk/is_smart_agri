Project Proposal: Smart Agriculture in Negros Island Region

Title: Optimizing 7-Day Irrigation Schedules for Highland Coffee Cultivation in Negros Occidental Using Genetic Algorithms

1. Problem Definition
The highland municipalities of Negros Occidental—particularly the volcanic slopes of Mount Kanlaon, Murcia, La Castellana, and Minoyan—possess the ideal altitude and soil profile for high-grade coffee production. Currently, the local government and farming communities are actively working to rejuvenate the region's coffee industry to boost local yields and compete nationally. However, maximizing coffee yield requires highly precise water management. Biologically, coffee plants require a distinct period of water stress (a dry phase) to induce uniform blossoming, followed immediately by consistent, careful watering to properly develop the coffee cherries.

Traditional fixed-schedule irrigation fails to adapt to these strict biological phases or the unpredictable tropical weather shifts exacerbated by climate change and El Niño. Overwatering during the dry phase ruins the blossom, while underwatering during cherry development drastically reduces the metric ton yield. There is a critical need for an intelligent system that dynamically adjusts watering schedules to complement natural rainfall, ensuring the precise environmental conditions required to maximize the Negros highland coffee harvest while conserving water.


2. Project Objectives
The primary objective of this project is to develop an automated Artificial Intelligence system that generates the most efficient 7-day irrigation schedule specifically for highland coffee crops. Specifically, it aims to:

    Maximize the coffee suitability score while simultaneously minimizing total water consumption and pumping costs.

    Compare the Genetic Algorithm (GA) generated schedule against standard, fixed-schedule irrigation baselines used in the province to mathematically demonstrate improvements in water efficiency and crop suitability.

3. Artificial Intelligence Method
Following the project requirements, this system will utilize a Genetic Algorithm (GA), an evolutionary computation model, to solve this multi-objective optimization problem.

    Representation: A chromosome will represent a 7-day irrigation schedule (7 genes), where each gene determines the daily water application in millimeters (mm).

    Evaluation: The fitness function will evaluate each schedule based on a weighted formula.

    Evolution: The algorithm will initialize a random population of schedules and evolve them over 200 generations using tournament selection, single-point crossover, and mutation to find the optimal water distribution.

4. Datasets & Sources
To accurately simulate the micro-climate of the Negros highlands, the system will integrate the following datasets:

    NASA POWER Agro-Climate (API): Will fetch historical daily temperature, precipitation, and solar radiation data specifically mapped to the geographical coordinates of the Negros Highlands in Negros Occidental.

    UCI Crop Recommendation Dataset (Kaggle): Will be used to define the target parameters for the GA. By filtering this dataset specifically for coffee, the project will establish the exact biological "Goldilocks Zones" (optimal rainfall, temperature, and humidity limits) required to accurately calculate the yield score for the fitness function.

    FAO AQUASTAT: Will serve as a benchmark for regional agricultural water usage to help calculate realistic water efficiency and cost penalty metrics.

5. Expected Outcome
The final deliverable will be a fully functional Python-based GA optimizer that outputs an optimal 7-day watering schedule. This schedule is expected to perfectly adapt to the simulated Negros highland climate—intelligently withholding water when natural rainfall from the NASA API already meets the biological target, and applying water precisely to hit the parameters dictated by the UCI dataset. Ultimately, this system will outperform baseline fixed schedules, offering a data-driven tool to support the rejuvenation of the Negros coffee industry.

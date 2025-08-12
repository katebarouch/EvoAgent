"""
Basic optimization example using EvoAgent
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from evoagent import EvoAgent, sphere_function, rastrigin_function, rosenbrock_function


def main():
    print("EvoAgent Basic Optimization Examples")
    print("=" * 50)
    
    # Example 1: Sphere function optimization
    print("\n1. Optimizing Sphere Function")
    print("-" * 30)
    
    agent1 = EvoAgent(
        population_size=30,
        genome_length=3,
        mutation_rate=0.15,
        crossover_rate=0.7,
        selection_method="tournament"
    )
    
    agent1.run_evolution(
        fitness_function=sphere_function,
        generations=50,
        verbose=True
    )
    
    best1 = agent1.get_best_solution()
    print(f"Best solution: {[f'{x:.4f}' for x in best1['genome']]}")
    print(f"Best fitness: {best1['fitness']:.6f}")
    
    # Example 2: Rastrigin function optimization
    print("\n\n2. Optimizing Rastrigin Function")
    print("-" * 30)
    
    agent2 = EvoAgent(
        population_size=50,
        genome_length=4,
        mutation_rate=0.2,
        crossover_rate=0.8,
        selection_method="tournament"
    )
    
    agent2.run_evolution(
        fitness_function=rastrigin_function,
        generations=100,
        verbose=True
    )
    
    best2 = agent2.get_best_solution()
    print(f"Best solution: {[f'{x:.4f}' for x in best2['genome']]}")
    print(f"Best fitness: {best2['fitness']:.6f}")
    
    # Example 3: Custom fitness function
    print("\n\n3. Custom Fitness Function")
    print("-" * 30)
    
    def custom_target_function(genome):
        """Find values close to [1, 2, 3, 4, 5]"""
        target = [1, 2, 3, 4, 5]
        error = sum((genome[i] - target[i])**2 for i in range(len(genome)))
        return -error  # Negative because we want to minimize error
    
    agent3 = EvoAgent(
        population_size=40,
        genome_length=5,
        mutation_rate=0.1,
        crossover_rate=0.9
    )
    
    agent3.run_evolution(
        fitness_function=custom_target_function,
        generations=75,
        target_fitness=-0.01,  # Stop when very close to target
        verbose=True
    )
    
    best3 = agent3.get_best_solution()
    print(f"Target: [1, 2, 3, 4, 5]")
    print(f"Found:  {[f'{x:.4f}' for x in best3['genome']]}")
    print(f"Fitness: {best3['fitness']:.6f}")


if __name__ == "__main__":
    main()

import json
import os
from datetime import datetime, timezone # timezone imported

class ProfitSimulator:
    def __init__(self, config_file="/home/node/.openclaw/workspace/sub_agents_config.json"):
        # Corrected: Initialize based on config file
        try:
            with open(config_file, 'r') as f:
                self.config = json.load(f)
        except FileNotFoundError:
            print(f"Error: Config file not found at {config_file}")
            self.config = {"sub_agents": []} # Fallback to empty config
        except json.JSONDecodeError:
            print(f"Error: Could not parse JSON from {config_file}")
            self.config = {"sub_agents": []} # Fallback to empty config


    def simulate_phase1(self, months=3, variance=0.0):
        """
        Simulate Phase 1 revenue across all sub-agents.
        variance: 0.0 (base) to ±0.5 (stress test)
        """
        results = {}
        for month in range(1, months + 1):
            monthly_revenue = 0
            # Use .get for safe access to potentially missing keys/structure
            for agent in self.config.get('sub_agents', []): 
                target = agent.get('charter', {}).get('kpis', {}).get('revenue_target', 0)
                # Simulate growth: month 1 at 50%, month 2 at 100%, month 3 at 150% growth
                growth_factor = 0.5 + (month - 1) * 0.5
                simulated = target * growth_factor * (1 + variance)
                monthly_revenue += simulated
            results[f'month_{month}'] = round(monthly_revenue, 2)
        
        total = sum([v for k, v in results.items() if k.startswith('month_')])
        
        return {
            'simulation_date': datetime.now(timezone.utc).isoformat(), # Use UTC
            'months': results,
            'total_3_month_revenue': round(total, 2),
            'average_margin': 0.65, # Assuming a flat average for simplicity in this part
            'phase_1_goal': 10000,
            'on_track': total >= 3000, # Check against a milestone
            'variance_applied': variance
        }

    def stress_test(self):
        """Run conservative, base, and optimistic scenarios."""
        # Ensure simulate_phase1 is called correctly
        conservative = self.simulate_phase1(variance=-0.3)
        base = self.simulate_phase1(variance=0.0)
        optimistic = self.simulate_phase1(variance=0.3)
        return {
            'conservative': conservative,
            'base': base,
            'optimistic': optimistic
        }
    
    def check_soft_veto(self, agent_id, actual_kpi, simulated_kpi, threshold=0.7):
        """
        Check if actual KPI variance triggers a soft veto.
        If actual < threshold * simulated, return soft veto flag.
        """
        ratio = actual_kpi / simulated_kpi if simulated_kpi > 0 else 0
        if ratio < threshold:
            return {
                'soft_veto': True,
                'agent_id': agent_id,
                'variance': round(ratio, 2),
                'recommendation': f'Actual KPI at {ratio*100:.0f}% of target. Consider pivoting or reallocating capital.'
            }
        return {'soft_veto': False, 'variance': round(ratio, 2)}

if __name__ == "__main__":
    # Corrected instantiation and method calls
    sim = ProfitSimulator()
    print("=== Phase 1 Revenue Simulation ===")
    base_sim = sim.simulate_phase1()
    print(json.dumps(base_sim, indent=2))
    
    print("\n=== Stress Test (Conservative/Base/Optimistic) ===")
    stress = sim.stress_test()
    print(json.dumps(stress, indent=2))

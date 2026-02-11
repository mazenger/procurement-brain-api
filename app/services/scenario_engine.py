"""Scenario Simulation Engine - Generates BUY, WAIT, RE-SOURCE scenarios."""
import json
from typing import Optional, List, Dict
from dataclasses import dataclass


@dataclass
class ScenarioOutput:
    scenario: str
    expected_cost: Optional[float]
    stockout_probability: float
    cash_impact: Optional[float]
    risk_score: float


def simulate_buy_scenario(
    part_data: dict,
    inventory_data: dict,
    user_context: dict,
    risk_scores: dict
) -> ScenarioOutput:
    """Simulate the BUY NOW scenario.
    
    Considers current pricing, lead times, and immediate cash impact.
    """
    budget = user_context.get('budget_limit', 0)
    risk_tolerance = user_context.get('risk_tolerance', 'medium')
    
    # Base cost estimate (simplified - would use actual pricing data)
    base_cost = budget if budget else 100000  # Default assumption
    
    # Lead time affects stockout probability
    lead_weeks = part_data.get('lead_time_weeks', 8)
    inventory_pct = inventory_data.get('inventory_percent', 50)
    
    # Lower inventory + longer lead time = higher stockout if we don't buy
    # But if we BUY, stockout probability is low
    stockout_prob = 0.05 if inventory_pct >= 30 else 0.15
    
    # Cash impact is immediate
    cash_impact = -base_cost
    
    # Risk score for buying now
    lifecycle_risk = risk_scores.get('lifecycle', 0.5)
    if lifecycle_risk > 0.7:  # EOL parts - buying now reduces risk
        risk_score = 0.2
    else:
        risk_score = 0.3
    
    return ScenarioOutput(
        scenario='BUY',
        expected_cost=base_cost,
        stockout_probability=stockout_prob,
        cash_impact=cash_impact,
        risk_score=risk_score
    )


def simulate_wait_scenario(
    part_data: dict,
    inventory_data: dict,
    user_context: dict,
    risk_scores: dict
) -> ScenarioOutput:
    """Simulate the WAIT scenario.
    
    Considers price trends, inventory burn rate, and potential stockout.
    """
    budget = user_context.get('budget_limit', 0)
    time_horizon = user_context.get('time_horizon_weeks', 4)
    
    price_trend = part_data.get('price_trend', 'stable')
    inventory_pct = inventory_data.get('inventory_percent', 50)
    coverage_months = inventory_data.get('inventory_coverage_months', 2)
    forecast_change = inventory_data.get('forecast_change_pct', 0)
    
    # Price adjustment based on trend
    price_multiplier = 1.0
    if price_trend == 'rising':
        price_multiplier = 1.1  # 10% increase expected
    elif price_trend == 'falling':
        price_multiplier = 0.9  # 10% decrease expected
    
    base_cost = (budget if budget else 100000) * price_multiplier
    
    # Stockout probability increases with wait
    # Lower inventory + longer wait + rising demand = higher stockout
    stockout_base = 0.1
    if inventory_pct < 30:
        stockout_base += 0.3
    if coverage_months < 1:
        stockout_base += 0.2
    if forecast_change > 10:
        stockout_base += 0.15
    
    stockout_prob = min(0.95, stockout_base)
    
    # Cash impact is deferred
    cash_impact = 0  # No immediate impact
    
    # Risk score for waiting
    risk_score = risk_scores.get('composite', 0.5)
    if inventory_pct < 30 or coverage_months < 1:
        risk_score = min(1.0, risk_score + 0.3)
    
    return ScenarioOutput(
        scenario='WAIT',
        expected_cost=base_cost,
        stockout_probability=stockout_prob,
        cash_impact=cash_impact,
        risk_score=risk_score
    )


def simulate_resource_scenario(
    part_data: dict,
    inventory_data: dict,
    user_context: dict,
    risk_scores: dict
) -> ScenarioOutput:
    """Simulate the RE-SOURCE (alternative supplier) scenario.
    
    Considers qualification time, potential cost premium, and supply diversification.
    """
    alt_ok = user_context.get('alt_supplier_ok', True)
    budget = user_context.get('budget_limit', 0)
    
    if not alt_ok:
        # User doesn't want alternatives - high risk scenario
        return ScenarioOutput(
            scenario='RE_SOURCE',
            expected_cost=None,
            stockout_probability=1.0,
            cash_impact=None,
            risk_score=1.0
        )
    
    # Alternative suppliers typically have 10-20% cost premium
    base_cost = (budget if budget else 100000) * 1.15
    
    # Qualification time adds delay but diversifies supply
    # Stockout probability is moderate during transition
    stockout_prob = 0.25
    
    # Cash impact includes qualification costs
    qualification_cost = base_cost * 0.05  # 5% qualification overhead
    cash_impact = -(base_cost + qualification_cost)
    
    # Risk score - re-sourcing reduces long-term risk but has transition risk
    lifecycle_risk = risk_scores.get('lifecycle', 0.5)
    if lifecycle_risk > 0.7:  # EOL - re-sourcing is good
        risk_score = 0.35
    else:
        risk_score = 0.45
    
    return ScenarioOutput(
        scenario='RE_SOURCE',
        expected_cost=base_cost + qualification_cost,
        stockout_probability=stockout_prob,
        cash_impact=cash_impact,
        risk_score=risk_score
    )


def run_scenario_simulation(
    part_data: dict,
    inventory_data: dict,
    user_context: dict,
    risk_scores: dict
) -> List[ScenarioOutput]:
    """Run all three scenarios and return results."""
    scenarios = [
        simulate_buy_scenario(part_data, inventory_data, user_context, risk_scores),
        simulate_wait_scenario(part_data, inventory_data, user_context, risk_scores),
        simulate_resource_scenario(part_data, inventory_data, user_context, risk_scores),
    ]
    return scenarios


def select_best_scenario(
    scenarios: List[ScenarioOutput],
    user_context: dict
) -> ScenarioOutput:
    """Select the best scenario based on user preferences and risk scores."""
    risk_tolerance = user_context.get('risk_tolerance', 'medium')
    budget = user_context.get('budget_limit')
    
    # Weight factors based on risk tolerance
    if risk_tolerance == 'low':
        # Prioritize low stockout and low risk
        def score(s):
            return s.stockout_probability * 0.5 + s.risk_score * 0.5
    elif risk_tolerance == 'high':
        # Prioritize cost savings
        def score(s):
            cost = s.expected_cost if s.expected_cost else float('inf')
            return (cost / 1000000) * 0.6 + s.risk_score * 0.4
    else:  # medium
        def score(s):
            cost = s.expected_cost if s.expected_cost else float('inf')
            return s.stockout_probability * 0.3 + s.risk_score * 0.4 + (cost / 1000000) * 0.3
    
    # Filter out scenarios that exceed budget
    valid_scenarios = scenarios
    if budget:
        valid_scenarios = [s for s in scenarios if s.expected_cost is None or s.expected_cost <= budget * 1.2]
        if not valid_scenarios:
            valid_scenarios = scenarios  # Fall back if all exceed budget
    
    return min(valid_scenarios, key=score)

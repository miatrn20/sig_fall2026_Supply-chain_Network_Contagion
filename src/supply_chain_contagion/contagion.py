"""Small, auditable contagion baselines for comparison with empirical models."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import networkx as nx


@dataclass(frozen=True)
class NodeState:
    step: int
    node: str
    score: float
    active: bool


def linear_threshold_cascade(
    graph: nx.DiGraph,
    initial_shocks: Mapping[str, float],
    *,
    threshold: float = 0.5,
    max_steps: int = 10,
) -> list[NodeState]:
    """Run a synchronous directed cascade using incoming weighted active neighbors.

    This is a transparent benchmark, not the project's causal model. Edge direction is
    supplier to customer; each active predecessor contributes its edge weight once.
    """
    if not threshold >= 0:
        raise ValueError("threshold must be non-negative")
    unknown = set(initial_shocks) - set(graph.nodes)
    if unknown:
        raise ValueError(f"Initial shocks reference unknown nodes: {', '.join(sorted(unknown))}")

    scores = {str(node): float(initial_shocks.get(node, 0.0)) for node in graph.nodes}
    active = {node for node, score in scores.items() if score >= threshold}
    history = [NodeState(0, node, scores[node], node in active) for node in sorted(scores)]

    for step in range(1, max_steps + 1):
        next_scores = scores.copy()
        for node in graph.nodes:
            incoming = sum(
                float(graph.edges[predecessor, node].get("weight", 1.0))
                for predecessor in graph.predecessors(node)
                if predecessor in active
            )
            next_scores[str(node)] = float(initial_shocks.get(node, 0.0)) + incoming
        next_active = {node for node, score in next_scores.items() if score >= threshold}
        history.extend(
            NodeState(step, node, next_scores[node], node in next_active)
            for node in sorted(next_scores)
        )
        scores = next_scores
        if next_active == active:
            break
        active = next_active
    return history

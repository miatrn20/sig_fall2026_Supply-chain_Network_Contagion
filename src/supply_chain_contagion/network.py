"""Supply-chain network construction from a documented edge list."""

from __future__ import annotations

from pathlib import Path

import networkx as nx
import pandas as pd

REQUIRED_EDGE_COLUMNS = {"source", "target", "weight"}


def load_edge_list(path: str | Path) -> pd.DataFrame:
    """Load directed supplier-to-customer edges from CSV."""
    edges = pd.read_csv(path)
    missing = REQUIRED_EDGE_COLUMNS - set(edges.columns)
    if missing:
        raise ValueError(f"Edge list is missing columns: {', '.join(sorted(missing))}")
    return edges


def build_supply_chain_graph(edges: pd.DataFrame) -> nx.DiGraph:
    """Build a directed graph after validating edge direction and weights."""
    missing = REQUIRED_EDGE_COLUMNS - set(edges.columns)
    if missing:
        raise ValueError(f"Edge list is missing columns: {', '.join(sorted(missing))}")
    if edges[["source", "target"]].isna().any().any():
        raise ValueError("Edge endpoints cannot be missing.")
    weights = pd.to_numeric(edges["weight"], errors="coerce")
    if weights.isna().any() or weights.lt(0).any() or weights.gt(1).any():
        raise ValueError("Edge weights must be numeric values between 0 and 1.")

    validated = edges.copy()
    validated["weight"] = weights
    graph = nx.DiGraph()
    for record in validated.to_dict(orient="records"):
        attributes = {str(key): value for key, value in record.items()}
        source = str(attributes.pop("source"))
        target = str(attributes.pop("target"))
        attributes["weight"] = float(attributes["weight"])
        graph.add_edge(source, target, **attributes)
    return graph

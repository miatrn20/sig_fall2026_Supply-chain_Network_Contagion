import networkx as nx
import pandas as pd
import pytest

from supply_chain_contagion.contagion import linear_threshold_cascade
from supply_chain_contagion.network import build_supply_chain_graph


def test_graph_preserves_supplier_to_customer_direction() -> None:
    edges = pd.DataFrame({"source": ["A"], "target": ["B"], "weight": [0.7]})
    graph = build_supply_chain_graph(edges)
    assert graph.has_edge("A", "B")
    assert not graph.has_edge("B", "A")


def test_linear_threshold_cascade_propagates_downstream() -> None:
    graph = nx.DiGraph([("A", "B", {"weight": 0.7}), ("B", "C", {"weight": 0.7})])
    history = linear_threshold_cascade(graph, {"A": 1.0}, threshold=0.5)
    final = {state.node: state for state in history if state.step == max(x.step for x in history)}
    assert final["A"].active
    assert final["B"].active
    assert final["C"].active


def test_invalid_weight_is_rejected() -> None:
    edges = pd.DataFrame({"source": ["A"], "target": ["B"], "weight": [1.2]})
    with pytest.raises(ValueError, match="between 0 and 1"):
        build_supply_chain_graph(edges)

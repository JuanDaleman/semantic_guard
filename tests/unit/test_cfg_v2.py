import json
from pathlib import Path

import pytest

from src.contracts.cfg_models import ControlFlowGraph, ControlFlowGraphV2, LoopBound

MOCKS = Path(__file__).resolve().parents[1] / "mocks"
LOOPS = MOCKS / "loops"


@pytest.mark.parametrize("path", sorted(MOCKS.glob("pair*.json")), ids=lambda p: p.stem)
def test_legacy_public_reader_retains_exact_wire_shape(path):
    payload = path.read_text()
    cfg = ControlFlowGraph.from_json(payload)
    assert type(cfg) is ControlFlowGraph
    assert json.loads(cfg.to_json()) == json.loads(payload)
    assert "loops" not in cfg.to_dict()


@pytest.mark.parametrize("name", ["count1", "count2", "early_return", "forever", "zero",
                                  "guard_exception", "nested"])
def test_public_v2_round_trip(name):
    payload = json.loads((LOOPS / f"{name}.json").read_text())
    graph = ControlFlowGraph.from_dict(payload)
    assert isinstance(graph, ControlFlowGraphV2)
    assert graph.to_dict() == payload
    assert ControlFlowGraph.from_json(graph.to_json()) == graph


def test_unknown_schema_version():
    data = json.loads((LOOPS / "zero.json").read_text())
    data["schema_version"] = 3
    with pytest.raises(ValueError, match="schema version"):
        ControlFlowGraph.from_dict(data)


def test_invalid_fixture_has_unmarked_cycle():
    with pytest.raises(ValueError, match="Cycle"):
        ControlFlowGraph.from_json((LOOPS / "invalid/undeclared_cycle.json").read_text())


@pytest.mark.parametrize("mutation", ["parent", "header", "side_entry", "side_exit",
                                      "false_inside", "duplicate", "sink_with_return"])
def test_rejects_invalid_region(mutation):
    data = json.loads((LOOPS / "nested.json").read_text())
    outer, inner = data["loops"]
    if mutation == "parent":
        inner["parent_loop_id"] = None
    elif mutation == "header":
        outer["header_id"] = "I"
    elif mutation == "side_entry":
        data["edges"][0]["target_block_id"] = "B"
    elif mutation == "side_exit":
        data["edges"][-2]["target_block_id"] = "U"
    elif mutation == "false_inside":
        data["edges"][5]["target_block_id"] = "B"
    elif mutation == "duplicate":
        inner["loop_id"] = outer["loop_id"]
    else:
        data["unreachable_block_ids"] = ["F"]
    with pytest.raises(ValueError):
        ControlFlowGraph.from_dict(data)


@pytest.mark.parametrize("k", [None, 0, 1, 2, 100])
def test_bound_round_trip(k):
    bound = LoopBound(k)
    assert LoopBound.from_json(bound.to_json()) == bound


@pytest.mark.parametrize("k", [-1, True, 1.5, "2"])
def test_invalid_bound(k):
    with pytest.raises(ValueError):
        LoopBound(k)

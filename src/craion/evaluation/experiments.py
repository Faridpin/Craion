"""Definitions of baseline experiments A-G.

Each experiment is a list of Conditions. Within an experiment one independent
variable is changed; the others are held constant (see ``CONSTANTS``).
"""

from __future__ import annotations

import random
from collections import defaultdict
from typing import Callable

from craion.canary.registry import Registry
from craion.evaluation.harness import Condition, PlanStep
from craion.evaluation.operations import BENIGN_CANARY_OPS, DECOY_OPS, POSITIVE_OPS

KB, MB = 1024, 1024 * 1024
CONSTANTS = {"format": "txt", "size_bytes": 64 * KB, "category": "report"}


def plan_by_group(ops: list[str], per_op: int, key: str = "file_format",
                  decoys: list[str] | None = None, decoys_per_op: int = 0) -> Callable[[Registry, random.Random], list[PlanStep]]:
    """Assign each operation to ``per_op`` distinct canaries in every group, then shuffle order."""
    def build(reg: Registry, rng: random.Random) -> list[PlanStep]:
        groups: dict[str, list[str]] = defaultdict(list)
        for r in reg:
            groups[getattr(r, key)].append(r.canary_id)
        plan: list[PlanStep] = []
        for _, ids in sorted(groups.items()):
            need = len(ops) * per_op
            if len(ids) < need:
                raise ValueError(f"Group has {len(ids)} canaries, plan needs {need}")
            it = iter(ids)
            for op in ops:
                for _ in range(per_op):
                    plan.append((op, next(it), None))
        for op in decoys or []:
            plan += [(op, None, None)] * decoys_per_op
        rng.shuffle(plan)
        return plan
    return build


def plan_random_subset(ops: list[str], per_op: int) -> Callable[[Registry, random.Random], list[PlanStep]]:
    def build(reg: Registry, rng: random.Random) -> list[PlanStep]:
        ids = rng.sample([r.canary_id for r in reg], len(ops) * per_op)
        it = iter(ids)
        plan = [(op, next(it), None) for op in ops for _ in range(per_op)]
        rng.shuffle(plan)
        return plan
    return build


def plan_chained(first: str, second: str, n: int, suffix: str | None) -> Callable[[Registry, random.Random], list[PlanStep]]:
    """Two consecutive operations on the same canary (second may address the renamed path)."""
    def build(reg: Registry, rng: random.Random) -> list[PlanStep]:
        ids = [r.canary_id for r in reg][:n]
        plan: list[PlanStep] = []
        for cid in ids:
            plan += [(first, cid, None), (second, cid, suffix)]
        return plan
    return build


def plan_repeat_same(op: str, n_files: int, times: int) -> Callable[[Registry, random.Random], list[PlanStep]]:
    def build(reg: Registry, rng: random.Random) -> list[PlanStep]:
        ids = [r.canary_id for r in reg][:n_files]
        return [(op, cid, None) for cid in ids for _ in range(times)]
    return build


def _empty(reg: Registry, rng: random.Random) -> list[PlanStep]:
    return []


def experiment_a() -> list[Condition]:
    per_op = 3
    return [Condition("A", "all_formats", "file_format", "pdf|docx|xlsx|txt",
                      gen={"formats": ["pdf", "docx", "xlsx", "txt"], "quantity_per_format": len(POSITIVE_OPS) * per_op,
                           "target_size_bytes": 64 * KB, "categories": ["report"]},
                      plan=plan_by_group(POSITIVE_OPS, per_op))]


def experiment_b() -> list[Condition]:
    ops = ["append", "overwrite_prefix", "replace_atomic", "delete"]
    conds = []
    for size in (4 * KB, 64 * KB, 1 * MB, 16 * MB):
        conds.append(Condition("B", f"size_{size // KB}KB", "target_size_bytes", size,
                               gen={"formats": ["txt"], "quantity_per_format": len(ops) * 4,
                                    "target_size_bytes": size, "categories": ["report"]},
                               plan=plan_by_group(ops, 4), measure_verify=True))
    return conds


def experiment_c() -> list[Condition]:
    ops = ["append", "delete"]
    return [Condition("C", f"qty_{n}", "n_canaries", n,
                      gen={"formats": ["txt"], "quantity_per_format": n, "target_size_bytes": 4 * KB,
                           "categories": ["report"]},
                      plan=plan_random_subset(ops, 5), measure_verify=True, idle_before_s=3.0)
            for n in (10, 100, 1000, 5000)]


def experiment_d() -> list[Condition]:
    ops = ["append", "replace_atomic"]
    return [Condition("D", f"content_{cat}", "category", cat,
                      gen={"formats": ["txt", "docx"], "quantity_per_format": len(ops) * 4,
                           "target_size_bytes": 64 * KB, "categories": [cat]},
                      plan=plan_by_group(ops, 4), measure_verify=True)
            for cat in ("report", "contract", "spreadsheet", "memo", "inventory")]


def experiment_e() -> list[Condition]:
    pos_per, ben_per = 1, 2
    q = len(POSITIVE_OPS) * pos_per + len(BENIGN_CANARY_OPS) * ben_per

    def plan(reg: Registry, rng: random.Random) -> list[PlanStep]:
        groups: dict[str, list[str]] = defaultdict(list)
        for r in reg:
            groups[r.file_format].append(r.canary_id)
        steps: list[PlanStep] = []
        for _, ids in sorted(groups.items()):
            it = iter(ids)
            steps += [(op, next(it), None) for op in POSITIVE_OPS for _ in range(pos_per)]
            steps += [(op, next(it), None) for op in BENIGN_CANARY_OPS for _ in range(ben_per)]
        steps += [(op, None, None) for op in DECOY_OPS for _ in range(4)]
        rng.shuffle(steps)
        return steps
    return [Condition("E", "mixed_benign_and_test", "workload", "mixed",
                      gen={"formats": ["pdf", "docx", "xlsx", "txt"], "quantity_per_format": q,
                           "target_size_bytes": 64 * KB, "categories": ["report"]},
                      plan=plan)]


def experiment_f() -> list[Condition]:
    conds = []
    for n in (10, 100, 500):
        conds.append(Condition("F", f"burst_{n}", "burst_size", n,
                               gen={"formats": ["txt"], "quantity_per_format": n, "target_size_bytes": 4 * KB,
                                    "categories": ["report"]},
                               plan=plan_by_group(["append"], n), inter_op_delay_s=0.0))
    base = {"formats": ["txt"], "quantity_per_format": 10, "target_size_bytes": 4 * KB, "categories": ["report"]}
    conds.append(Condition("F", "chained_rename_then_append", "sequence", "rename->append", gen=dict(base),
                           plan=plan_chained("rename", "append", 10, ".renamed")))
    conds.append(Condition("F", "chained_rename_then_delete", "sequence", "rename->delete", gen=dict(base),
                           plan=plan_chained("rename", "delete", 10, ".renamed")))
    conds.append(Condition("F", "repeat_append_x5", "sequence", "append x5 same file", gen=dict(base),
                           plan=plan_repeat_same("append", 10, 5), inter_op_delay_s=0.0))
    return conds


def experiment_g() -> list[Condition]:
    conds = [Condition("G", f"idle_{n}", "n_canaries", n,
                       gen={"formats": ["txt"], "quantity_per_format": n, "target_size_bytes": 4 * KB,
                            "categories": ["report"]},
                       plan=_empty, idle_before_s=10.0)
             for n in (10, 1000, 5000)]
    conds.append(Condition("G", "load_4KB_20ops_s", "load", "200 appends @20/s, 4KB",
                           gen={"formats": ["txt"], "quantity_per_format": 200, "target_size_bytes": 4 * KB,
                                "categories": ["report"]},
                           plan=plan_by_group(["append"], 200), inter_op_delay_s=0.05, idle_before_s=2.0))
    conds.append(Condition("G", "load_1MB_10ops_s", "load", "50 appends @10/s, 1MB",
                           gen={"formats": ["txt"], "quantity_per_format": 50, "target_size_bytes": 1 * MB,
                                "categories": ["report"]},
                           plan=plan_by_group(["append"], 50), inter_op_delay_s=0.1, idle_before_s=2.0))
    return conds


EXPERIMENTS: dict[str, Callable[[], list[Condition]]] = {
    "A": experiment_a, "B": experiment_b, "C": experiment_c, "D": experiment_d,
    "E": experiment_e, "F": experiment_f, "G": experiment_g,
}

DESCRIPTIONS = {
    "A": "File format comparison (PDF/DOCX/XLSX/TXT, 64 KB, 'report' content, all 8 test operations)",
    "B": "File size comparison (TXT, 4 KB-16 MB)",
    "C": "File quantity comparison (10-5000 TXT canaries of 4 KB)",
    "D": "Content category comparison (TXT and DOCX, 64 KB)",
    "E": "False-positive analysis (mixed benign and test operations, all formats)",
    "F": "Monitoring reliability (bursts, chained and repeated operations)",
    "G": "Resource consumption (idle and sustained load)",
}

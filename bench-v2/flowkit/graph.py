"""DAG construction, cycle detection, and topological utilities."""

from __future__ import annotations

from collections import deque

from flowkit.errors import CycleError, ValidationError
from flowkit.models import NodeSpec, PipelineSpec


class DAG:
    """Directed Acyclic Graph built from a PipelineSpec."""

    def __init__(self, spec: PipelineSpec):
        self.spec = spec
        self.nodes: dict[str, NodeSpec] = {n.node_id: n for n in spec.nodes}
        self._children: dict[str, list[str]] = {n.node_id: [] for n in spec.nodes}
        self._parents: dict[str, list[str]] = {n.node_id: [] for n in spec.nodes}

        for node in spec.nodes:
            for dep in node.depends_on:
                if dep not in self.nodes:
                    raise ValidationError(
                        f"Node '{node.node_id}' references unknown dependency '{dep}'"
                    )
                if dep == node.node_id:
                    raise CycleError(
                        f"Self-dependency detected on node '{node.node_id}'",
                        cycle=[node.node_id, node.node_id],
                    )
                self._parents[node.node_id].append(dep)
                self._children[dep].append(node.node_id)

        self._order = self._compute_topological_order()

    def _compute_topological_order(self) -> list[str]:
        in_degree = {nid: len(parents) for nid, parents in self._parents.items()}
        ready = deque(sorted(nid for nid, deg in in_degree.items() if deg == 0))
        order: list[str] = []

        while ready:
            current = ready.popleft()
            order.append(current)
            newly_ready: list[str] = []
            for child in self._children[current]:
                in_degree[child] -= 1
                if in_degree[child] == 0:
                    newly_ready.append(child)
            for nid in sorted(newly_ready):
                ready.append(nid)

        if len(order) != len(self.nodes):
            cycle = self._find_cycle()
            raise CycleError(
                f"Cycle detected in pipeline '{self.spec.name}': {' -> '.join(cycle)}",
                cycle=cycle,
            )
        return order

    def _find_cycle(self) -> list[str]:
        state: dict[str, int] = {}
        stack: list[str] = []

        def dfs(nid: str) -> list[str] | None:
            state[nid] = 1
            stack.append(nid)
            for child in self._children[nid]:
                st = state.get(child, 0)
                if st == 1:
                    idx = stack.index(child)
                    return stack[idx:] + [child]
                if st == 0:
                    found = dfs(child)
                    if found:
                        return found
            stack.pop()
            state[nid] = 2
            return None

        for nid in sorted(self.nodes):
            if state.get(nid, 0) == 0:
                found = dfs(nid)
                if found:
                    return found
        return []

    def topological_order(self) -> list[str]:
        return list(self._order)

    def parents(self, node_id: str) -> list[str]:
        return list(self._parents[node_id])

    def children(self, node_id: str) -> list[str]:
        return list(self._children[node_id])

    def ancestors(self, node_id: str) -> set[str]:
        if node_id not in self.nodes:
            raise ValidationError(f"Unknown node: '{node_id}'")
        visited: set[str] = set()
        queue = deque(self._parents[node_id])
        while queue:
            cur = queue.popleft()
            if cur not in visited:
                visited.add(cur)
                queue.extend(self._parents[cur])
        return visited

    def descendants(self, node_id: str) -> set[str]:
        if node_id not in self.nodes:
            raise ValidationError(f"Unknown node: '{node_id}'")
        visited: set[str] = set()
        queue = deque(self._children[node_id])
        while queue:
            cur = queue.popleft()
            if cur not in visited:
                visited.add(cur)
                queue.extend(self._children[cur])
        return visited

    def subgraph_for_targets(self, targets: list[str]) -> list[str]:
        """Return topological order containing only targets and their ancestors."""
        required: set[str] = set()
        for target in targets:
            if target not in self.nodes:
                raise ValidationError(f"Unknown target node: '{target}'")
            required.add(target)
            required.update(self.ancestors(target))
        return [nid for nid in self._order if nid in required]

"""Pure Roadmap Dependency Ordering Engine. Zero Django imports."""
import heapq


def order_skills(skills: dict, depends_on: dict) -> list:
    """Prerequisites always come first; among ready skills highest priority_score goes first."""
    skill_set = set(skills.keys())
    indeg = {s: 0 for s in skills}
    children = {s: [] for s in skills}

    for s, reqs in depends_on.items():
        if s not in skill_set:
            continue
        for r in reqs:
            if r in skill_set and r != s:
                indeg[s] += 1
                children[r].append(s)

    heap = [(-float(skills[s]), s) for s, d in indeg.items() if d == 0]
    heapq.heapify(heap)
    order = []

    while heap:
        _, s = heapq.heappop(heap)
        order.append(s)
        for ch in children[s]:
            indeg[ch] -= 1
            if indeg[ch] == 0:
                heapq.heappush(heap, (-float(skills[ch]), ch))

    if len(order) != len(skills):
        raise ValueError("Circular dependency detected in skills")
    return order


def has_cycle(edges: list) -> bool:
    nodes = set()
    deps = {}
    for skill, prereq in edges:
        nodes.add(skill)
        nodes.add(prereq)
        deps.setdefault(skill, []).append(prereq)
    try:
        order_skills({n: 1 for n in nodes}, deps)
        return False
    except ValueError:
        return True

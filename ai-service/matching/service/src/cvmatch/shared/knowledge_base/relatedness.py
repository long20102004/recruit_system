"""He so lien quan giua ky nang `rel(a, b)` (thiet ke 02 muc 7) va ma tran nhom vai tro `M` (07 muc 5.6).

rel: cung ky nang 1,0 · cha/con 0,7 · anh em (chung cha, hoac chung Category sibling_ok) 0,4 · khac 0.
Gia tri lay tu config `rerank.rel` (UL). Anh em SUY RA luc truy van, khong luu (02 muc 2.5).
"""

from __future__ import annotations

from cvmatch.shared.knowledge_base.snapshot import KBSnapshot


class SkillRelations:
    def __init__(self, snapshot: KBSnapshot, *, same: float = 1.0, parent_child: float = 0.7,
                 sibling: float = 0.4):
        self.same, self.parent_child, self.sibling = same, parent_child, sibling
        self.parents = {sid: set(s.parents) for sid, s in snapshot.skills.items()}
        self.cats = {sid: set(s.categories_sibling_ok) for sid, s in snapshot.skills.items()}
        self.types = {sid: s.type for sid, s in snapshot.skills.items()}   # technology | concept

    @classmethod
    def from_config(cls, snapshot: KBSnapshot, rel_cfg) -> "SkillRelations":
        return cls(snapshot, same=rel_cfg.same, parent_child=rel_cfg.parent_child, sibling=rel_cfg.sibling)

    def relation(self, a: str, b: str) -> str | None:
        """'same' | 'parent' (a la cha cua b) | 'child' (a la con cua b) | 'sibling' | None."""
        if a == b:
            return "same"
        pa, pb = self.parents.get(a, set()), self.parents.get(b, set())
        if a in pb:
            return "parent"
        if b in pa:
            return "child"
        if (pa & pb) or (self.cats.get(a, set()) & self.cats.get(b, set())):
            return "sibling"
        return None

    def rel(self, a: str, b: str) -> float:
        r = self.relation(a, b)
        return {"same": self.same, "parent": self.parent_child, "child": self.parent_child,
                "sibling": self.sibling}.get(r, 0.0)


class RoleDistance:
    """M[g, g'] doi xung; cung nhom = 1; cap khong co = 0. `method`: hypothesis (mac dinh) | computed."""

    def __init__(self, snapshot: KBSnapshot, method: str = "hypothesis"):
        self.m: dict[frozenset, float] = {}
        for (a, b, meth), v in snapshot.role_distance.items():
            if meth == method:
                self.m[frozenset((a, b))] = v

    def __call__(self, g1: str | None, g2: str | None) -> float | None:
        if g1 is None or g2 is None:
            return None
        if g1 == g2:
            return 1.0
        return self.m.get(frozenset((g1, g2)), 0.0)


class RoleRelV2:
    """rel(g*, g) cua matching v2 (thiet ke retrieval muc 6.1): 1,0 cung nhom · `adjacent` (0,6) khi hai nhom ke truc
    tiep trong KB · 0 con lai. "Ke truc tiep" = role_distance.m >= `adjacent_min_m` (plan Q-2: 0,5)."""

    def __init__(self, snapshot: KBSnapshot, *, same: float = 1.0, adjacent: float = 0.6,
                 adjacent_min_m: float = 0.5, method: str = "hypothesis"):
        self.same, self.adjacent = same, adjacent
        self.groups = sorted(snapshot.role_groups())
        dist = RoleDistance(snapshot, method)
        self.adj: dict[str, set[str]] = {g: set() for g in self.groups}
        for pair, m in dist.m.items():
            if m >= adjacent_min_m and len(pair) == 2:
                a, b = sorted(pair)
                self.adj.setdefault(a, set()).add(b)
                self.adj.setdefault(b, set()).add(a)

    @classmethod
    def from_config(cls, snapshot: KBSnapshot, role_cfg) -> "RoleRelV2":
        """`role_cfg`: `retrieve.role`."""
        return cls(snapshot, same=role_cfg.rel.same, adjacent=role_cfg.rel.adjacent,
                   adjacent_min_m=role_cfg.adjacent_min_m)

    def __call__(self, target: str | None, group: str | None) -> float:
        if not target or not group:
            return 0.0
        if target == group:
            return self.same
        return self.adjacent if group in self.adj.get(target, ()) else 0.0

    def related(self, group: str) -> list[str]:
        """Moi nhom dich g* co rel(g*, group) > 0 (gom chinh no)."""
        return sorted({group, *self.adj.get(group, ())})

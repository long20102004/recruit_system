"""Hai kỹ năng / hai nhóm nghề "gần nhau" đến mức nào, đọc từ knowledge base.

Kỹ năng (`SkillRelations`):
    cùng kỹ năng 1,0 · cha / con 0,7 (vd Spring và Spring Boot) · anh em 0,4 (cùng cha, vd React và Vue) · khác 0.
    Quan hệ anh em không lưu sẵn trong KB mà suy ra lúc tra.

Nhóm nghề (`RoleGroupRelatedness`):
    cùng nhóm 1,0 · nhóm kề cận 0,6 (vd Backend và Fullstack) · khác 0.
"""

from __future__ import annotations

from cvmatch.shared.knowledge_base.snapshot import KBSnapshot


class SkillRelations:
    def __init__(self, snapshot: KBSnapshot, *, same: float = 1.0, parent_child: float = 0.7,
                 sibling: float = 0.4):
        self.same, self.parent_child, self.sibling = same, parent_child, sibling
        self.parents = {skill_id: set(s.parents) for skill_id, s in snapshot.skills.items()}
        self.cats = {skill_id: set(s.categories_sibling_ok) for skill_id, s in snapshot.skills.items()}
        self.types = {skill_id: s.type for skill_id, s in snapshot.skills.items()}   # technology | concept

    @classmethod
    def from_config(cls, snapshot: KBSnapshot, rel_cfg) -> "SkillRelations":
        return cls(snapshot, same=rel_cfg.same, parent_child=rel_cfg.parent_child, sibling=rel_cfg.sibling)

    def relation(self, a: str, b: str) -> str | None:
        """'same' | 'parent' (a là cha của b) | 'child' (a là con của b) | 'sibling' | None."""
        if a == b:
            return "same"
        parents_a, parents_b = self.parents.get(a, set()), self.parents.get(b, set())
        if a in parents_b:
            return "parent"
        if b in parents_a:
            return "child"
        if (parents_a & parents_b) or (self.cats.get(a, set()) & self.cats.get(b, set())):
            return "sibling"
        return None

    def rel(self, a: str, b: str) -> float:
        """Mức gần nhau 0..1 của hai kỹ năng."""
        relation = self.relation(a, b)
        return {"same": self.same, "parent": self.parent_child, "child": self.parent_child,
                "sibling": self.sibling}.get(relation, 0.0)


class RoleDistance:
    """Độ gần giữa hai nhóm nghề do KB ghi sẵn (đối xứng); cùng nhóm = 1, cặp không ghi = 0.

    `method`: "hypothesis" (do người soạn KB đặt, mặc định) hoặc "computed" (tính từ dữ liệu).
    """

    def __init__(self, snapshot: KBSnapshot, method: str = "hypothesis"):
        self.m: dict[frozenset, float] = {}
        for (group_a, group_b, source), value in snapshot.role_distance.items():
            if source == method:
                self.m[frozenset((group_a, group_b))] = value

    def __call__(self, group_1: str | None, group_2: str | None) -> float | None:
        if group_1 is None or group_2 is None:
            return None
        if group_1 == group_2:
            return 1.0
        return self.m.get(frozenset((group_1, group_2)), 0.0)


class RoleGroupRelatedness:
    """Mức phù hợp giữa nhóm nghề JD cần và nhóm nghề của một việc trong CV.

    1,0 cùng nhóm · `adjacent` (0,6) khi hai nhóm kề cận trực tiếp · 0 còn lại.
    "Kề cận trực tiếp" = độ gần trong KB >= `adjacent_min_m` (0,5).
    """

    def __init__(self, snapshot: KBSnapshot, *, same: float = 1.0, adjacent: float = 0.6,
                 adjacent_min_m: float = 0.5, method: str = "hypothesis"):
        self.same, self.adjacent = same, adjacent
        self.groups = sorted(snapshot.role_groups())
        distances = RoleDistance(snapshot, method)
        # nhóm -> các nhóm kề cận
        self.adj: dict[str, set[str]] = {group: set() for group in self.groups}
        for pair, value in distances.m.items():
            if value >= adjacent_min_m and len(pair) == 2:
                a, b = sorted(pair)
                self.adj.setdefault(a, set()).add(b)
                self.adj.setdefault(b, set()).add(a)

    @classmethod
    def from_config(cls, snapshot: KBSnapshot, role_cfg) -> "RoleGroupRelatedness":
        """`role_cfg`: khối `retrieve.role` trong cấu hình."""
        return cls(snapshot, same=role_cfg.rel.same, adjacent=role_cfg.rel.adjacent,
                   adjacent_min_m=role_cfg.adjacent_min_m)

    def __call__(self, target: str | None, group: str | None) -> float:
        if not target or not group:
            return 0.0
        if target == group:
            return self.same
        return self.adjacent if group in self.adj.get(target, ()) else 0.0

    def related(self, group: str) -> list[str]:
        """Mọi nhóm có mức phù hợp > 0 với `group` (gồm chính nó)."""
        return sorted({group, *self.adj.get(group, ())})

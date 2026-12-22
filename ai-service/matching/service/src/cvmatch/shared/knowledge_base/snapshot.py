"""Bản chụp knowledge base (KB): từ điển kỹ năng, chức danh, cấp bậc, ngành học dùng cho mọi bước.

Knowledge base được dựng sẵn bởi công cụ `kb-builder` và xuất ra một thư mục gồm các file JSONL.
`cvmatch kb import` nạp thư mục này vào PostgreSQL; lúc chạy, module đọc bản chụp từ database.

Các file trong thư mục bản chụp:

    <thu muc>/manifest.json            {"ontology_version", "created_at", "include_candidate", "files": {...}}
    <thu muc>/skill_ontology.jsonl     {skill_id, name, aliases[], type, parents[], categories_sibling_ok[], status}
    <thu muc>/role_title_map.jsonl     {kind: "title", alias, role_group} | {kind: "level", alias, level_rank}
    <thu muc>/role_distance.jsonl      {group_a, group_b, m, method}
    <thu muc>/major_group.jsonl        {major_alias, group}
    <thu muc>/ambiguous_aliases.jsonl  {alias, candidates[]}

Mỗi tên gọi (alias) được chuẩn hoá LẠI bằng `text_tools.normalize` khi nạp, để chắc chắn dùng cùng một hàm
chuẩn hoá với CV / JD (nếu không, "Node.JS" trong KB và "nodejs" trong CV có thể không khớp).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from cvmatch.shared.text_tools.normalize import normalize

SNAPSHOT_FILES = ("skill_ontology", "role_title_map", "role_distance", "major_group", "ambiguous_aliases")


@dataclass(frozen=True)
class Skill:
    skill_id: str
    name: str
    aliases: tuple[str, ...]
    type: Literal["technology", "concept"]
    parents: tuple[str, ...] = ()
    categories_sibling_ok: tuple[str, ...] = ()
    status: str = "accepted"


@dataclass
class KBSnapshot:
    ontology_version: str
    skills: dict[str, Skill]
    title_map: dict[str, str]                     # tên chức danh -> nhóm nghề, vd "java developer" -> "Backend"
    level_map: dict[str, int]                     # từ cấp bậc -> số cấp, vd "senior" -> 3
    role_distance: dict[tuple[str, str, str], float]  # (nhóm A, nhóm B, cách đo) -> độ gần 0..1
    major_map: dict[str, str]                     # tên ngành học -> it | related | other
    ambiguous: dict[str, tuple[str, ...]]         # tên gọi dễ nhầm (vd "go") -> các kỹ năng có thể
    manifest: dict = field(default_factory=dict)

    # ----------------------------------------------------------------- tiện ích

    def alias_map(self) -> dict[str, str]:
        """Tên gọi (đã chuẩn hoá) -> mã kỹ năng. Tên chuẩn cũng là một tên gọi.

        Mỗi tên gọi chỉ được thuộc đúng một kỹ năng; vi phạm -> ValueError (KB lỗi, không được dùng).
        """
        alias_to_skill: dict[str, str] = {}
        for skill in self.skills.values():
            for alias in {normalize(skill.name), *skill.aliases}:
                if not alias:
                    continue
                existing = alias_to_skill.get(alias)
                if existing is not None and existing != skill.skill_id:
                    raise ValueError(f"tên gọi '{alias}' trỏ tới hai kỹ năng: {existing}, {skill.skill_id}")
                alias_to_skill[alias] = skill.skill_id
        return alias_to_skill

    def role_groups(self) -> set[str]:
        return set(self.title_map.values())

    # ----------------------------------------------------------------- nạp

    @classmethod
    def from_dir(cls, path: str | Path) -> "KBSnapshot":
        folder = Path(path)
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        rows = {name: _read_jsonl(folder / f"{name}.jsonl") for name in SNAPSHOT_FILES}
        return cls.from_rows(manifest, rows)

    @classmethod
    def from_rows(cls, manifest: dict, rows: dict[str, list[dict]]) -> "KBSnapshot":
        skills: dict[str, Skill] = {}
        for row in rows["skill_ontology"]:
            skills[row["skill_id"]] = Skill(
                skill_id=row["skill_id"],
                name=row["name"],
                aliases=tuple(dict.fromkeys(normalize(a) for a in row.get("aliases", []) if a)),
                type=row["type"],
                parents=tuple(row.get("parents") or ()),
                categories_sibling_ok=tuple(row.get("categories_sibling_ok") or ()),
                status=row.get("status", "accepted"),
            )
        title_map: dict[str, str] = {}
        level_map: dict[str, int] = {}
        for row in rows["role_title_map"]:
            if row["kind"] == "title":
                title_map[normalize(row["alias"])] = row["role_group"]
            else:
                level_map[normalize(row["alias"])] = int(row["level_rank"])
        distances = {(row["group_a"], row["group_b"], row["method"]): float(row["m"]) for row in rows["role_distance"]}
        majors = {normalize(row["major_alias"]): row["group"] for row in rows["major_group"]}
        ambiguous = {normalize(row["alias"]): tuple(row.get("candidates") or ()) for row in rows["ambiguous_aliases"]}
        kb_snapshot = cls(
            ontology_version=manifest["ontology_version"],
            skills=skills,
            title_map=title_map,
            level_map=level_map,
            role_distance=distances,
            major_map=majors,
            ambiguous=ambiguous,
            manifest=manifest,
        )
        kb_snapshot.alias_map()  # kiểm tên gọi trùng ngay khi nạp: KB lỗi thì dừng, không dùng
        return kb_snapshot


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

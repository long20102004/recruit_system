"""Dựng hai tài nguyên cho bộ xếp nhóm nghề (shared/knowledge_base/role_classifier.py) từ dữ liệu có nhãn.

    python -m cvmatch.evaluation.build_role_resources --gold gold.jsonl [--jd-manifest manifest.json]

Đầu vào:
- `--gold`: mỗi dòng một mục kinh nghiệm thật đã gắn nhóm nghề: {title, bullets, group, generic, split}. CHỈ dùng các
  dòng split = "dev"; phần "test" để đo, không được học.
- `--jd-manifest` (tuỳ chọn): danh sách JD thật {title, text_file}; nhóm nghề của JD lấy từ bảng chức danh, kỹ năng
  lấy trong toàn văn JD -> thêm dữ liệu cho bảng phiếu kỹ năng.

Đầu ra:
- `config/patterns/role_titles.yaml`: chức danh bổ sung (cách viết thật mà bảng KB chưa có) + chức danh chung chung.
- `config/models/role-skill-votes-1.0.json`: mỗi kỹ năng nghiêng về nhóm nào (tỉ lệ, đã làm trơn).
- (`--centroids`, cần model bge-m3) `config/models/role-centroids-2.0.npz`: "tâm" mỗi nhóm = trung bình vector
  (chức danh + mô tả) của các mục dev cùng nhóm, có cả nhóm Other (ngoài CNTT). Chỉ lưu vector trung bình, không lưu
  chữ của CV.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from cvmatch.shared.knowledge_base.role_classifier import clean_title
from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics

# Chức danh chung chung luôn có (dữ liệu thêm vào những cái khác): chỉ nhìn chức danh thì không biết nghề
BASE_GENERIC = [
    "developer", "software developer", "software engineer", "engineer", "programmer", "it", "it staff", "staff",
    "intern", "fresher", "leader", "team leader", "team lead", "tech lead", "technical lead",
    "lập trình viên", "nhân viên lập trình", "chuyên viên lập trình", "kỹ sư phần mềm", "kỹ sư phát triển phần mềm",
    "kỹ sư", "nhân viên", "chuyên viên", "thực tập sinh", "trưởng nhóm", "nhân viên it", "nhân viên công nghệ thông tin",
]
MIN_TITLE_COUNT = 2          # chức danh bổ sung: xuất hiện ít nhất ngần này lần, trừ chức danh ngắn (<= 3 từ) và rõ
SHORT_TITLE_WORDS = 3        # nghề. Chức danh dài chỉ gặp một lần thường dính tên dự án / công ty, không dùng lại được
MIN_TITLE_SHARE = 0.75       # ... và nhóm đứng đầu chiếm ít nhất tỉ lệ này
# Đã rà tay: chức danh không dùng lại được (viết tắt mơ hồ, tên dự án) hoặc nhãn không đại diện cho chức danh
DROP_TITLES = {"sa", "it stay", "interns", "fresher academy", "cpaymentsystem project", "technology solutions",
               "bbs ap it", "project management", "tech digital lead"}
MIN_GENERIC_COUNT = 2        # chức danh chung chung từ dữ liệu: ít nhất 2 lần, đa số được gắn generic
MIN_SKILL_COUNT = 3          # kỹ năng xuất hiện ít hơn chừng này lần: không đủ dữ liệu để bỏ phiếu
MIN_GROUP_SHARE = 0.1        # bỏ phần phiếu nhỏ hơn tỉ lệ này
SMOOTH = 1.0                 # làm trơn: cộng thêm vào mẫu số khi tính tỉ lệ


def build(gold_path: Path, jd_manifest: Path | None, settings, context) -> tuple[dict, dict]:
    rows = [json.loads(line) for line in gold_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    dev = [r for r in rows if r.get("split") == "dev"]

    # ---- chức danh bổ sung + chức danh chung chung
    by_title: dict[str, Counter] = defaultdict(Counter)
    generic_votes: dict[str, list[bool]] = defaultdict(list)
    seen: set[tuple[str, str, str]] = set()
    for r in dev:
        title = clean_title(r.get("title"))
        if not title:
            continue
        generic_votes[strip_diacritics(title)].append(bool(r.get("generic")))
        # đếm theo CV: một CV lặp cùng chức danh ở nhiều mục chỉ tính một lần
        key = (r["item_id"].split("#")[0], title, r["group"])
        if not r.get("generic") and key not in seen:
            seen.add(key)
            by_title[title][r["group"]] += 1
    generic = set(BASE_GENERIC)
    for title, votes in generic_votes.items():
        if len(votes) >= MIN_GENERIC_COUNT and sum(votes) * 2 > len(votes):
            generic.add(title)
    folded_generic = {strip_diacritics(clean_title(t)) for t in generic}
    titles: dict[str, list[str]] = defaultdict(list)
    for title, counts in sorted(by_title.items()):
        group, n = counts.most_common(1)[0]
        if strip_diacritics(title) in folded_generic or title in DROP_TITLES:
            continue
        base = clean_title(context.lookup.split_title(title)[1])
        short_and_clear = (len(title.split()) <= SHORT_TITLE_WORDS and base
                           and strip_diacritics(base) not in folded_generic)
        if (n >= MIN_TITLE_COUNT or short_and_clear) and n / sum(counts.values()) >= MIN_TITLE_SHARE \
                and context.lookup.role_group_of(title) != group:
            titles[group].append(title)

    # ---- phiếu kỹ năng -> nhóm nghề
    counts: dict[str, Counter] = defaultdict(Counter)
    for r in dev:
        skills = {c for b in r.get("bullets") or [] for c in context.matcher.find_ids(normalize(b))}
        for skill in skills:
            counts[skill][r["group"]] += 1
    n_jd = 0
    if jd_manifest is not None:
        for item in json.loads(jd_manifest.read_text(encoding="utf-8")):
            text_file = jd_manifest.parent / (item.get("text_file") or "")
            group = context.roles.by_title(item.get("title")).group
            if not group or not text_file.is_file():
                continue
            n_jd += 1
            for skill in set(context.matcher.find_ids(normalize(text_file.read_text(encoding="utf-8")))):
                counts[skill][group] += 1
    votes = {}
    for skill, groups in sorted(counts.items()):
        total = sum(groups.values())
        if total < MIN_SKILL_COUNT:
            continue
        shares = {g: round(n / (total + SMOOTH), 3) for g, n in groups.items() if n / total >= MIN_GROUP_SHARE}
        if shares:
            votes[skill] = dict(sorted(shares.items(), key=lambda x: -x[1]))
    titles_doc = {"titles": {g: sorted(ts) for g, ts in sorted(titles.items())}, "generic": sorted(generic)}
    votes_doc = {"votes": votes, "built_from": {"cv_items_dev": len(dev), "jds": n_jd}}
    return titles_doc, votes_doc


def main(argv: list[str] | None = None) -> None:
    from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
    from cvmatch.shared.settings import load_settings
    from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext

    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--gold", required=True, type=Path)
    p.add_argument("--jd-manifest", type=Path)
    p.add_argument("--kb-dir", type=Path, help="KB snapshot (mặc định theo ontology_version)")
    p.add_argument("--centroids", action="store_true", help="dựng lại file tâm nhóm (cần model bge-m3)")
    a = p.parse_args(argv)
    settings = load_settings()
    kb_dir = a.kb_dir or (settings.config_dir.parent.parent / "kb-builder" / "out" / "snapshot"
                          / settings.ontology_version)
    context = CvContext.create(settings, KBSnapshot.from_dir(kb_dir),
                               hmac_key=os.environ.get("CVMATCH_HMAC_KEY") or "build-role-resources")
    titles_doc, votes_doc = build(a.gold, a.jd_manifest, settings, context)
    cfg = settings.retrieve.role.classifier
    titles_path = settings.config_dir / (cfg.titles_file or "patterns/role_titles.yaml")
    votes_path = settings.config_dir / "models" / (cfg.skill_votes or "role-skill-votes-1.0.json")
    header = ("# Sinh bởi cvmatch.evaluation.build_role_resources từ mục kinh nghiệm CV thật đã gắn nhãn (phần dev).\n"
              "# titles: chức danh -> nhóm nghề, bổ sung cho bảng KB. generic: chức danh không tự nói nghề.\n")
    titles_path.write_text(header + yaml.safe_dump(titles_doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    votes_path.write_text(json.dumps(votes_doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    n_titles = sum(len(v) for v in titles_doc["titles"].values())
    print(f"{n_titles} chức danh bổ sung, {len(titles_doc['generic'])} chức danh chung chung -> {titles_path}")
    print(f"{len(votes_doc['votes'])} kỹ năng có phiếu ({votes_doc['built_from']}) -> {votes_path}")
    if a.centroids:
        build_centroids(a.gold, settings)


def build_centroids(gold_path: Path, settings) -> None:
    import numpy as np

    from cvmatch.shared.ai_models import get_encoder
    from cvmatch.shared.knowledge_base.role_group_by_embedding import experience_text, save_centroids

    rows = [json.loads(line) for line in gold_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    dev = [r for r in rows if r.get("split") == "dev" and (r.get("title") or r.get("bullets"))]
    encoder = get_encoder(settings, fake=False)
    dense = np.asarray(encoder.encode([experience_text(r.get("title"), r.get("bullets") or []) for r in dev],
                                      max_tokens=512).dense, dtype=np.float32)
    dense /= np.maximum(np.linalg.norm(dense, axis=1, keepdims=True), 1e-12)
    groups = sorted({r["group"] for r in dev})
    matrix = np.stack([dense[[i for i, r in enumerate(dev) if r["group"] == g]].mean(axis=0) for g in groups])
    name = settings.retrieve.role.embed_fallback.centroids or "role-centroids-2.0.npz"
    save_centroids(settings.config_dir / "models" / name, groups, matrix, encoder.key(),
                   n_train=len(dev), source="cv thật đã gắn nhãn (dev), chức danh + mô tả")
    print(f"tâm {len(groups)} nhóm từ {len(dev)} mục -> {name}")


if __name__ == "__main__":
    main()

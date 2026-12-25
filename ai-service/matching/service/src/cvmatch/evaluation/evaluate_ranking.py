"""Đánh giá bước 3 (xếp hạng) trên các danh sách ứng viên đã khoá của tập kiểm tra.

Chạy các phương án so sánh, tính nDCG@10 / Recall@N, khoảng tin cậy bootstrap, kiểm bất biến, rồi ghi báo cáo.
Công cụ offline cho thí nghiệm, không chạy khi phục vụ API.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from cvmatch.evaluation.metrics import ndcg_at_k, recall_at_k
from cvmatch.evaluation.evaluate_retrieval import TRAIN_DB, documents, jsonl, test_jds

STATUSES = ("met", "partial", "not_met", "unknown")
VARIANTS = {
    "R0": "Thứ tự RRF của retrieval v2",
    "R1": "Tổng 12 feature, đảo chiều months_since_relevant, null = 0",
    "R2": "Model L",
    "R5": "Model F",
    "R6": "BERTScore XLM-R large lớp 17, huấn luyện lại",
    "R7": "BERTScore F1 thay Recall, huấn luyện lại",
    "R8": "BAAI/bge-reranker-v2-m3 zero-shot",
}


def groups(rows):
    result = defaultdict(list)
    for row in rows:
        result[row["jd_id"]].append(row)
    return result


def pair_credit(preferred, other):
    return float(preferred > other) if preferred != other else 0.5


def ranked_metrics(rows, scores, *, rrf_order=None):
    """Use one labelled pool per JD and deterministic ties for ranking metrics."""
    output = {}
    for jd, items in groups(rows).items():
        labels = {row["cv_id"]: row["grade"] for row in items}
        if rrf_order is None:
            ranked = sorted(labels, key=lambda cv: (-scores[jd, cv], cv))
        else:
            ranked = sorted(labels, key=lambda cv: rrf_order[jd, cv])
        output[jd] = (ndcg_at_k(ranked, labels), recall_at_k(ranked, labels, 5, min_grade=2))
    return output


def bootstrap(values, n_boot, statistic=None):
    """Resample JDs, aggregating sufficient statistics before taking ratios."""
    if not values:
        return None
    rows = np.asarray(list(values.values()), dtype=float)
    samples = np.random.default_rng(42).integers(len(rows), size=(n_boot, len(rows)))
    aggregate = statistic or (lambda x: x)
    mean = float(aggregate(rows.mean(axis=0)))
    lower, upper = np.quantile(aggregate(rows[samples].mean(axis=1)), [0.025, 0.975])
    return mean, float(lower), float(upper)


def status_f1(confusion):
    hits = np.diagonal(confusion, axis1=-2, axis2=-1)
    counts = confusion.sum(axis=-1) + confusion.sum(axis=-2)
    return np.divide(2 * hits, counts, out=np.zeros_like(hits, dtype=float), where=counts > 0).mean(axis=-1)


def evidence_metrics(rows, n_boot):
    confusion = defaultdict(lambda: np.zeros((4, 4)))
    hits = defaultdict(lambda: np.zeros(2))
    for row in rows:
        jd = row["jd_id"]
        confusion[jd][STATUSES.index(row["status"]), STATUSES.index(row["predicted"])] += 1
        hits[jd] += (row["j_star"] in row["span_ids"], bool(row["span_ids"]))
    eligible = {jd: count for jd, count in hits.items() if count[1]}
    precision = bootstrap(eligible, n_boot, lambda x: x[..., 0] / x[..., 1])
    return precision, bootstrap(confusion, n_boot, status_f1), sum(confusion.values()).astype(int).tolist()


def load_sets(db_connection, data, edit_map):
    split = json.loads((data / "split.json").read_text(encoding="utf-8"))
    test_jds(split)
    cvs = {r["source"]: r["cv_id"] for r in db_connection.execute(
        "SELECT raw_json->>'source_id' AS source, cv_id::text FROM cv WHERE is_latest AND status='active'")}
    jds = {r["source"]: r["jd_id"] for r in db_connection.execute(
        "SELECT coalesce(raw_json->>'source_id', jd_id) AS source, jd_id FROM jd WHERE is_latest")}

    def pair(row):
        jd, cv = row["jd_id"], row["cv_id"]
        if "::edit" in cv:
            raise ValueError(f"Edited CV outside test-edit: {cv}")
        return {**row, "source_jd": jd, "source_cv": cv, "jd_id": jds[jd], "cv_id": cvs[cv]}

    bulk = {pid: pair(row) for pid, row in split["pairs"].items()}
    rank = [row for row in bulk.values() if row["split"] == "test" and row["grade"] is not None]
    hard_dir = data / "synthetic-dev-01"
    hard_rows = [row for row in jsonl(hard_dir / "pairs.jsonl") if row["role"] in ("positive", "hard_negative")]
    qrels = {(jd, cv): int(grade) for jd, _, cv, grade in
             csv.reader((hard_dir / "qrels.tsv").read_text(encoding="utf-8").splitlines(), delimiter="\t")}
    if {(r["jd_id"], r["cv_id"]): r["grade"] for r in hard_rows} != qrels:
        raise ValueError("test-hard pairs and qrels disagree")
    manifest = json.loads((hard_dir / "manifest.json").read_text(encoding="utf-8"))
    if len(groups(hard_rows)) != manifest["jds"]:
        raise ValueError("test-hard JD count differs from manifest")
    hard = []
    for jd, rows in groups(hard_rows).items():
        if len(rows) != 2 or len({r["grade"] for r in rows}) != 2:
            raise ValueError(f"Invalid test-hard pair: {jd}")
        positive, negative = sorted(rows, key=lambda r: -r["grade"])
        hard.append((pair({**positive, "split": "test"}), pair({**negative, "split": "test"})))
    edits = []
    mapped = {row["pair_id"]: row for row in jsonl(edit_map)}
    edit_labels = jsonl(data / "labels-v2/T-edit.jsonl")
    if mapped.keys() != {row["pair_id"] for row in edit_labels}:
        raise ValueError("T-edit labels and mapping disagree")
    for row in edit_labels:
        pid = row["pair_id"]
        original, mapping = bulk[pid], mapped[pid]
        edited = original["source_cv"] + "::edit"
        if (original["split"] != "test" or mapping["source_id"] != original["source_cv"]
                or mapping["jd_source_id"] != original["source_jd"] or mapping["cv_id"] != original["cv_id"]
                or mapping["edited_source_id"] != edited or mapping["edited_cv_id"] != cvs[edited]
                or row["preference"] != "original_over_edited"):
            raise ValueError(f"Invalid T-edit mapping: {pid}")
        edits.append((original, {**original, "source_cv": edited, "cv_id": cvs[edited], "grade": None}))
    evidence = []
    for label in jsonl(data / "labels-v2/E-test.jsonl"):
        row = bulk[label["pair_id"]]
        if row["split"] != "test" or (row["source_jd"], row["source_cv"]) != (label["jd_id"], label["cv_id"]):
            raise ValueError(f"E-test label outside its locked pair: {label['pair_id']}")
        evidence.append({**row, "criteria": label["criteria"]})
    return bulk, rank, hard, edits, evidence


def evidence_predictions(db_connection, settings, rows):
    from cvmatch.evaluation.export_features import stored_scores
    from cvmatch.stage3_score_and_rank.criteria import load_criteria
    from cvmatch.stage3_score_and_rank.step3_responsibility_status import load_span_meta, responsibility_status
    from cvmatch.stage3_score_and_rank.rank_candidates import latest_jds

    grouped = groups(rows)
    for jd_id, jd in latest_jds(db_connection, list(grouped)).items():
        batch = grouped[jd_id]
        cv_ids = [row["cv_id"] for row in batch]
        criteria = load_criteria(db_connection, jd_id, jd["version"])
        scores = stored_scores(db_connection, settings, jd_id, jd, criteria, cv_ids)
        spans = load_span_meta(db_connection, cv_ids)
        for row in batch:
            cv = row["cv_id"]
            score = scores.get(cv)
            status = responsibility_status(criteria, score, spans.get(cv, {}), settings=settings)
            # M12 D-1: JD co `skills` them trach nhiem tu dong ky nang, danh so sau cac tieu chi da gan nhan
            if not {label["criterion_id"] for label in row["criteria"]} <= status.keys():
                raise ValueError(f"E-test criteria disagree for {jd_id}/{cv}")
            for label in row["criteria"]:
                cid = label["criterion_id"]
                yield {**label, "jd_id": jd_id, "cv_id": cv, "source_jd": row["source_jd"],
                       "source_cv": row["source_cv"], "predicted": status[cid].status,
                       "j_star": score.best.get(cid, {}).get("span_id") if score else None}


def retrieval_scores(db_connection, settings, snapshot, rows):
    from cvmatch.stage2_find_candidates.find_candidates import retrieve_jd_to_cvs

    scores, order = {}, {}
    for jd, batch in groups(rows).items():
        ids = {row["cv_id"] for row in batch}
        result = retrieve_jd_to_cvs(db_connection, settings, snapshot, jd, include_cv_ids=ids, K=len(ids), persist=False)
        if {row["item_id"] for row in result.candidates} != ids:
            raise ValueError(f"RRF did not return the full labelled shortlist for {jd}")
        for row in result.candidates:
            key = jd, row["item_id"]
            scores[key], order[key] = row["rrf"] or 0.0, row["final_rank"]
    return scores, order


def title_group(db_connection, settings, rank, jds, cvs):
    """Identify the group with the same rule as the M11 retrieval report."""
    from cvmatch.stage2_find_candidates.step1_eligibility_filter import VERSION_KEYS, eligible_cv
    from cvmatch.stage3_score_and_rank.rank_candidates import latest_jds

    def words(document):
        return set(re.findall(r"\w+", document["sections"].get("title", "").casefold())) - {
            "senior", "junior", "lead", "intern", "mid", "staff"}

    grouped = groups(rank)
    selected = set()
    role_rel = RoleGroupRelatedness.from_config(snapshot, settings.retrieve.role)
    skill_rel = SkillRelations(snapshot)
    for jd, record in latest_jds(db_connection, list(grouped)).items():
        targets = {r["cv_id"] for r in grouped[jd] if r["grade"] >= 2}
        if not targets:
            continue
        scope, params = eligible_cv(tuple(record[k] for k in VERSION_KEYS), "sourcing", targets, (), {}, False)
        signals = db_connection.execute(scope + """
            SELECT DISTINCT e.item_id::text AS cv FROM eligible e JOIN cv_role_fit r ON r.cv_id=e.item_id
            CROSS JOIN jd_query j
            CROSS JOIN LATERAL jsonb_to_recordset(j.target_groups) AS g("group" text, conf real)
            WHERE (j.jd_id,j.version)=(%s,%s) AND g.conf >= %s AND g."group"=r.target_group
              AND r.relevant_months > 0
        """, (*params, jd, record["version"], settings.retrieve.role.min_group_confidence))
        matched = {r["cv"] for r in signals}
        for row in grouped[jd]:
            a, b = words(jds[row["source_jd"]]), words(cvs[row["source_cv"]])
            if row["cv_id"] in matched and a and b and not a & b:
                selected.add((jd, row["cv_id"]))
    return selected



def unique_pairs(rows):
    return list({(row["jd_id"], row["cv_id"]): row for row in rows}.values())


def equal_sum(row, features, cap):
    values = {name: float(row[name]) for name in features if row[name] not in (None, "")}
    if "months_since_relevant" in values:
        values["months_since_relevant"] = 1 - min(values["months_since_relevant"], cap) / cap
    return sum(values.values())


def predict(booster, rows):
    from cvmatch.evaluation.train_ranker import matrix

    raw = booster.predict(matrix(rows, booster.feature_name()), raw_score=True, num_threads=1)
    return dict(zip(((r["jd_id"], r["cv_id"]) for r in rows), map(float, raw)))


def train_variant(code, rows, cache, rounds):
    import lightgbm as lgb

    from cvmatch.evaluation.train_ranker import (
        PARAMS, dataset, matrix, partition,
    )
    from cvmatch.stage3_score_and_rank.feature_list import FEATURES_F, MONOTONE

    directory = cache / "models" / code
    directory.mkdir(parents=True, exist_ok=True)
    columns = FEATURES_F
    signs = MONOTONE["F"]
    parts, _ = partition(rows)
    train, dev = parts["train"], parts["dev"]
    training = dataset(train, columns, matrix(train, columns))
    validation = dataset(dev, columns, matrix(dev, columns), training)
    booster = lgb.train({**PARAMS, "monotone_constraints": signs}, training,
                        num_boost_round=rounds, valid_sets=[validation], valid_names=["dev"])
    booster.save_model(str(directory / "lgbm-F.txt"))
    return booster


def compare_pairs(pairs, scores):
    output = defaultdict(list)
    for preferred, other in pairs:
        jd = preferred["jd_id"]
        output[jd].append(pair_credit(scores[jd, preferred["cv_id"]], scores[jd, other["cv_id"]]))
    return weighted_mean(output)


def weighted_mean(groups):
    return {jd: (sum(items), len(items)) for jd, items in groups.items()}


def ratio(values):
    return values[..., 0] / values[..., 1]


def metric_column(metrics, index):
    return {jd: values[index] for jd, values in metrics.items() if values[index] is not None}


def delta(a, b, n_boot, *, ratio_inputs=False):
    common = sorted(a.keys() & b.keys())
    if ratio_inputs:
        values = {jd: (*a[jd], *b[jd]) for jd in common}
        return bootstrap(values, n_boot, lambda x: ratio(x[..., :2]) - ratio(x[..., 2:]))
    return bootstrap({jd: a[jd] - b[jd] for jd in common}, n_boot)


def cell(interval):
    return "—" if interval is None else f"{interval[0]:.3f} [{interval[1]:.3f}, {interval[2]:.3f}]"


def report(rank, hard, edits, evidence, predictions, rrf_order, title_matches, jds, cvs,
           invariance, skipped, n_boot, settings, reference_month, *, pair_rrf, audit_count):
    by_model, win_hard, win_edit = {}, {}, {}
    for code, scores in predictions.items():
        by_model[code] = ranked_metrics(rank, scores, rrf_order=rrf_order if code == "R0" else None)
        pair_scores = pair_rrf if code == "R0" else scores
        win_hard[code], win_edit[code] = compare_pairs(hard, pair_scores), compare_pairs(edits, pair_scores)
    f, l = (metric_column(by_model[code], 0) for code in ("R5", "R2"))
    title_jds = {jd for jd, _ in title_matches}
    title_delta = delta({jd: f[jd] for jd in title_jds}, {jd: l[jd] for jd in title_jds}, n_boot)
    precision, macro_f1, confusion = evidence_metrics(evidence, n_boot)
    edit_l = bootstrap(win_edit["R2"], n_boot, ratio)
    thresholds = [
        ("E-test P@1 bằng chứng", precision, "≥ 0,80", precision[0] >= .80),
        ("E-test macro-F1 trạng thái", macro_f1, "≥ 0,70", macro_f1[0] >= .70),
        ("Test-edit F", bootstrap(win_edit["R5"], n_boot, ratio), "≥ 0,90",
         ratio(np.mean(list(win_edit["R5"].values()), axis=0)) >= .90),
        ("Test-edit L", edit_l, "≈ 0,50 (CI chứa 0,50)", edit_l[1] <= .50 <= edit_l[2]),
        ("Test-rank nDCG@10 F − RRF", delta(f, metric_column(by_model["R0"], 0), n_boot), "≥ +0,05", None),
        ("Test-rank nDCG@10 F − L", delta(f, l, n_boot), "≥ +0,03", None),
        ("Test-hard F", bootstrap(win_hard["R5"], n_boot, ratio), "≥ 0,80", None),
        ("Test-hard F − L", delta(win_hard["R5"], win_hard["R2"], n_boot, ratio_inputs=True), "≥ +0,05", None),
        (f"Khác chức danh, đúng công việc F − L ({len(title_matches)} cặp, {len(title_jds)} JD)",
         title_delta, "≥ 0", None),
    ]
    numeric = {4: .05, 5: .03, 6: .80, 7: .05, 8: 0}
    lines = [
        "# M11 · Nghiệm thu rerank matching v2", "",
        f"Test-rank gồm {len(rank)} cặp có grade từ {len(groups(rank))} JD khoá. "
        f"Test-hard gồm {len(hard)} JD và test-edit gồm {len(edits)} cặp. "
        f"E-test gồm {len(evidence)} tiêu chí từ {len(groups(evidence))} JD.", "",
        "Grade bulk-03 là nhãn của các giám khảo LLM theo rubric, giữ nguồn gốc của từng cặp. "
        "E-test và T-edit dùng openai/codex. X-judge dùng openai/codex và deepseek/deepseek-v4.1-flash. "
        "Kappa X-judge có trọng số bậc hai là **0,861** trên 148 cặp đủ nhãn trong 200 cặp chấm lại. "
        "Test-hard lấy thứ tự từ kịch bản dựng cặp.", "",
        "Nguồn grade test-rank: " + ", ".join(f"`{key}` ({count})" for key, count in
                                             sorted(Counter(r["label_source"] for r in rank).items())) + ".", "",
        f"CI 95% percentile từ {n_boot:,} lần lấy mẫu lại theo JD, seed 42. "
        "Chênh lệch dùng cùng mẫu JD cho hai model. Các phép đo xếp hạng dùng điểm thô, "
        "hoà theo CV ID, riêng R0 giữ thứ tự retrieve.v2. Cặp hard/edit hoà tính 0,5. "
        "nDCG dùng gain 0/1/3/7, bỏ JD có IDCG bằng 0. Recall@5 dùng grade ≥ 2, bỏ JD không có positive. "
        "P@1 tính j* trước ngưỡng trên các tiêu chí có span nhãn. Macro-F1 tính đủ bốn trạng thái "
        "và gán F1 bằng 0 khi mẫu số bằng 0.", "",
        f"Tháng tham chiếu {reference_month}. Config hash `{settings.config_hash()}`. "
        f"τ_hi = {settings.rerank.bertscore.thresholds.tau_hi:.6f}, τ_lo = {settings.rerank.bertscore.thresholds.tau_lo:.6f}.", "",
        "## Ngưỡng nghiệm thu", "",
        "| Phép đo | Kết quả [CI 95%] | Ngưỡng | Kết luận |",
        "|---|---:|---:|---|",
    ]
    for i, (name, result, target, passed) in enumerate(thresholds):
        if i in numeric and result is not None:
            passed = result[0] >= numeric[i]
        verdict = "Chưa đo" if result is None else "Đạt" if passed else "Không đạt"
        lines.append(f"| {name} | {cell(result)} | {target} | {verdict} |")
    for label, values in invariance.items():
        result = bootstrap(values, n_boot)
        passed = result[0] == 1
        lines.append(f"| Bất biến, {label} ({len(values)} JD) | {cell(result)} | Điểm từng cặp không đổi | "
                     f"{'Đạt' if passed else 'Không đạt'} |")
    evidence_count = sum(bool(r["span_ids"]) for r in evidence)
    evidence_hits = sum(r["j_star"] in r["span_ids"] for r in evidence)
    lines.extend([
        "", f"P@1 khớp {evidence_hits}/{evidence_count} tiêu chí có span nhãn. "
        "Ma trận trạng thái có hàng là nhãn, cột là dự đoán.", "",
        "| | met | partial | not_met | unknown |", "|---|---:|---:|---:|---:|",
        *(f"| {status} | " + " | ".join(map(str, counts)) + " |"
          for status, counts in zip(STATUSES, confusion)),
        "", "Nhóm khác chức danh dùng JD có ít nhất một CV grade ≥ 2, chung vai trò chuẩn hoá "
        "với số tháng liên quan dương và hai chức danh không có token chung sau khi bỏ cấp bậc. "
        f"Đo trên toàn shortlist của các JD thuộc nhóm. F {cell(bootstrap({jd: f[jd] for jd in title_jds}, n_boot))}, "
        f"L {cell(bootstrap({jd: l[jd] for jd in title_jds}, n_boot))}.",
        "", "## Ablations R0–R8", "",
        "| Mã | Cấu hình | nDCG@10 | Recall@5 | Test-hard acc | Test-edit acc |",
        "|---|---|---:|---:|---:|---:|",
    ])
    for code, definition in VARIANTS.items():
        if code in skipped:
            lines.append(f"| {code} | {definition} | — | — | — | — |")
            continue
        intervals = [bootstrap(metric_column(by_model[code], i), n_boot) for i in range(2)]
        intervals.extend(bootstrap(wins[code], n_boot, ratio) for wins in (win_hard, win_edit))
        lines.append(f"| {code} | {definition} | " + " | ".join(map(cell, intervals)) + " |")
    lines.extend([
        "", "R0 chạy ba nhánh retrieval với phạm vi đúng shortlist, dùng K bằng số ứng viên. "
        "Mỗi phép so sánh hard/edit có shortlist hai CV. "
        "R1 đổi months_since_relevant thành 1 − min(months_since_relevant, 120)/120 trước khi cộng. "
        "R6 dùng XLM-R large với hidden state lớp 17. "
        "R7 đổi hàm chọn span và điểm trách nhiệm sang F1 với τ cố định. "
        "R8 dùng logit zero-shot trên cặp văn bản chuẩn hoá, tối đa 1.024 token.",
        "",
        f"R6 và R7 dùng cùng train/dev và số vòng cố định của Model F {settings.rerank.ranker.model_rev}.",
        "", "## Phân tầng theo họ nghề và cặp ngôn ngữ", "",
        "nDCG@10 và Recall@5 của mỗi tầng dùng các ứng viên có nhãn thuộc tầng đó. "
        "Cặp ngôn ngữ của test-hard lấy theo JD và CV dương, test-edit theo bản gốc. "
        "CI một JD phản ánh đúng một cụm quan sát.", "",
    ])
    lines.extend(breakdowns(rank, hard, edits, evidence, predictions, jds, cvs, rr_order=rrf_order, n_boot=n_boot, pair_rrf=pair_rrf))
    lines.extend([
        "", "## Không đạt → nguyên nhân / việc sửa", "",
        "- Test-edit. Chẩn đoán model 2.0 ghi nhận 37/93 cặp có gạch sửa khác j* ở cả hai bản. "
        "document_similarity có đóng góp SHAP thay đổi lớn nhất trong 15/24 cặp xếp ngược ở lần chẩn đoán đó. "
        "T-edit v2 sửa đúng j*. Model 2.1 đã bổ sung 399 cặp tương phản từ train. "
        "Việc thử số vòng đã xem cả hai tập edit, vì vậy nên dùng holdout mới để xác nhận. "
        "[Chẩn đoán M11](../m11/diag_test_edit.md) · [T-edit v2](../test_edit_eval_v2.md)",
        "- Bằng chứng và trạng thái. Trên E-dev chỉ 31/171 lỗi j* có chênh lệch Recall ≤ 0,005. "
        f"Rà lại tách tiêu chí và các cặp evidence nhầm trước khi hiệu chỉnh τ trên E-dev. "
        f"E-test có {sum(confusion[2])} nhãn thật `not_met`.",
        "- Xếp hạng. document_similarity có gain cao nhất trong model card M08. "
        "Dùng kết quả ablation và theo họ nghề để chọn thêm mẫu train có cùng stack và khác mức sở hữu. "
        "[Model card](../../../../ai-service/matching/service/config/models/model_card.md)",
        "", "## Phạm vi chạy", "",
        "- Golden, fixture, phép sửa kiểm soát và độ trễ là các hàng §17 ngoài phép đo locked-set và ablation M11.2–3.",
        f"- Rà soát tác giả. Có {audit_count} cặp trong audit.",
    ])
    for code, reason in skipped.items():
        lines.append(f"- {code} chưa đo. {reason}")
    return "\n".join(lines) + "\n"


def breakdowns(rank, hard, edits, evidence, scores, jds, cvs, *, rr_order, n_boot, pair_rrf):
    def family(row):
        jd = jds[row["source_jd"]]
        return jd.get("family") or jd["scenario_family"]

    def language(row):
        return f'{jds[row["source_jd"]]["language"]} → {cvs[row["source_cv"]]["language"]}'

    for title, classify in (("Họ nghề", family), ("Ngôn ngữ JD → CV", language)):
        subsets = defaultdict(list)
        for row in rank:
            subsets[classify(row)].append(row)
        yield f"### {title}"
        yield ""
        yield "| Tầng | Mã | JD rank | nDCG@10 | Recall@5 | Test-hard acc | Test-edit acc |"
        yield "|---|---|---:|---:|---:|---:|---:|"
        for name in sorted(set(subsets) | {classify(a) for a, _ in hard + edits}):
            subset = subsets[name]
            hard_set = [pair for pair in hard if classify(pair[0]) == name]
            edit_set = [pair for pair in edits if classify(pair[0]) == name]
            ndcg = {}
            for code in VARIANTS:
                if code not in scores:
                    continue
                rank_values = ranked_metrics(subset, scores[code], rrf_order=rr_order if code == "R0" else None)
                ndcg[code] = metric_column(rank_values, 0)
                pair_scores = pair_rrf if code == "R0" else scores[code]
                results = (bootstrap(ndcg[code], n_boot), bootstrap(metric_column(rank_values, 1), n_boot),
                           bootstrap(compare_pairs(hard_set, pair_scores), n_boot, ratio),
                           bootstrap(compare_pairs(edit_set, pair_scores), n_boot, ratio))
                yield f"| {name} | {code} | {len(rank_values)} | " + " | ".join(map(cell, results)) + " |"
            yield f"| {name} | F − L | {len(ndcg['R5'])} | {cell(delta(ndcg['R5'], ndcg['R2'], n_boot))} | — | " + (
                f"{cell(delta(compare_pairs(hard_set, scores['R5']), compare_pairs(hard_set, scores['R2']), n_boot, ratio_inputs=True))} | "
                f"{cell(delta(compare_pairs(edit_set, scores['R5']), compare_pairs(edit_set, scores['R2']), n_boot, ratio_inputs=True))} |")
        yield ""
        yield "| Tầng | JD E-test | Tiêu chí | P@1 bằng chứng | Macro-F1 trạng thái |"
        yield "|---|---:|---:|---:|---:|"
        stratified = defaultdict(list)
        for row in evidence:
            stratified[classify(row)].append(row)
        for name, subset in sorted(stratified.items()):
            p1, f1, _ = evidence_metrics(subset, n_boot)
            yield f"| {name} | {len(groups(subset))} | {len(subset)} | {cell(p1)} | {cell(f1)} |"
        yield ""


def use_f1(scores, crit_ids, *, selected=None):
    """Replace the responsibility matching statistic; title_match already uses F1."""
    for score in scores.values():
        for i, cid in enumerate(crit_ids):
            if cid not in score.best or (selected is not None and cid not in selected):
                continue
            r, p = score.R[i], score.P[i]
            harmonic = np.divide(2 * r * p, r + p, out=np.zeros_like(r), where=(r + p) > 0)
            j = max(range(len(r)), key=lambda j: (harmonic[j], p[j]))
            score.best[cid] = {"span_id": score.span_ids[j], "R": float(harmonic[j]),
                               "P": float(p[j]), "F1": float(harmonic[j])}
    return scores


def replacement_features(db_connection, settings, snapshot, rows, token_loader, *, variants, reference_month):
    from cvmatch.stage3_score_and_rank.criteria import load_criteria
    from cvmatch.shared.knowledge_base.relatedness import RoleGroupRelatedness, SkillRelations
    from cvmatch.stage3_score_and_rank.step2_bertscore import score_top_k, scored_ids, title_level_words
    from cvmatch.stage3_score_and_rank.step1_load_cv_facts import load_cv_facts
    from cvmatch.stage3_score_and_rank.step4_features import compute_features
    from cvmatch.stage3_score_and_rank.feature_list import BERT_FEATURES
    from cvmatch.stage3_score_and_rank.rank_candidates import latest_jds

    grouped = groups(rows)
    output = {code: [] for code in variants}
    role_rel = RoleGroupRelatedness.from_config(snapshot, settings.retrieve.role)
    skill_rel = SkillRelations(snapshot)
    for jd, record in latest_jds(db_connection, list(grouped)).items():
        batch = grouped[jd]
        cv_ids = [row["cv_id"] for row in batch]
        criteria = load_criteria(db_connection, jd, record["version"])
        facts = load_cv_facts(db_connection, cv_ids, settings=settings)
        crit_ids = scored_ids(criteria)
        responsibility_ids = {c.criterion_id for c in criteria if c.type == "responsibility"}
        jt, ct = token_loader(jd, record, cv_ids)
        limit = settings.rerank.timeline.title_last_n
        for code in variants:
            scores = score_top_k(jt, crit_ids, ct, title_last_n=limit, align=False,
                                  level_words=title_level_words(settings))
            if code == "R7":
                scores = use_f1(scores, crit_ids, selected=responsibility_ids)
            for row in batch:
                cv = row["cv_id"]
                values = dict(row)
                missing = json.loads(values["missing_reason"])

                variant = compute_features(criteria, facts[cv], scores.get(cv), {}, reference_month, settings=settings,
                                  role_rel=role_rel, skill_rel=skill_rel)
                for key in BERT_FEATURES:
                    values[key] = variant.values[key]
                    if key in variant.missing_reason:
                        missing[key] = variant.missing_reason[key]
                    else:
                        missing.pop(key, None)
                values["missing_reason"] = json.dumps(missing, sort_keys=True, separators=(",", ":"))
                output[code].append(values)
    return output


def invariance_check(db_connection, settings, snapshot, rank, reference_month, model, base_scores):
    from cvmatch.evaluation.export_features import feature_rows
    from cvmatch.stage1_prepare_documents.cv.step09_embed import span_texts
    from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
    from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext

    context = CvContext.create(settings, snapshot, hmac_key="m11-eval", ingest_ym=reference_month)

    def format_text(value):
        if isinstance(value, str):
            return value.replace(" ", "\u00a0").replace("\n", "\r\n")
        if isinstance(value, list):
            return [format_text(item) for item in value]
        return value

    def signature(raw):
        record = build_cv_record(raw, context)
        return (record.model_dump(exclude={"cv_id", "candidate_key", "content_hash", "raw_json", "anon_raw"}),
                span_texts(record, settings))

    ids = {row["cv_id"] for row in rank}
    unchanged = {"tên CV": {}, "khoảng trắng / xuống dòng CV": {}}
    for item in db_connection.execute("SELECT cv_id::text, raw_json FROM cv WHERE cv_id=ANY(%s::uuid[])", (list(ids),)):
        raw = item["raw_json"]
        base = signature(raw)
        named = {**raw, "full_name": "Nguyễn An"} if raw.get("full_name") != "Nguyễn An" else {
            **raw, "full_name": "Trần Bình"}
        formatted = {**raw, "summary": format_text(raw.get("summary"))}
        for section in ("experiences", "projects"):
            formatted[section] = [{**part, "description": format_text(part.get("description"))}
                                  for part in raw.get(section) or []]
        for label, altered in zip(unchanged, (named, formatted)):
            unchanged[label][item["cv_id"]] = base == signature(altered)
    reverse = predict(model, list(feature_rows(db_connection, settings, snapshot, reversed(rank), reference_month)))
    result = {label: {jd: float(all(matches[r["cv_id"]] for r in batch))
                      for jd, batch in groups(rank).items()} for label, matches in unchanged.items()}
    result["đảo thứ tự shortlist"] = {
        jd: float(all(base_scores[jd, r["cv_id"]] == reverse[jd, r["cv_id"]] for r in batch))
        for jd, batch in groups(rank).items()}
    return result


def cmd_rerank(args):
    import lightgbm as lgb

    from cvmatch.shared.settings import load_settings
    from cvmatch.shared.database import DEFAULT_DB_URL, connect
    from cvmatch.shared.knowledge_base.database_store import load_snapshot_db
    from cvmatch.evaluation.export_features import METADATA, feature_rows, write_features
    from cvmatch.evaluation.train_ranker import read_features
    from cvmatch.stage3_score_and_rank import step2_bertscore
    from cvmatch.stage3_score_and_rank.rank_candidates import token_version_for
    from cvmatch.stage3_score_and_rank.feature_list import FEATURES_F

    if args.bootstrap < 1:
        raise ValueError("--bootstrap must be positive")
    data, cache, out = map(Path, (args.data_dir, args.cache_dir, args.out))
    cache.mkdir(parents=True, exist_ok=True)
    settings = load_settings(args.config_dir)
    model_dir = settings.config_dir / settings.rerank.ranker.model_dir
    rev = settings.rerank.ranker.model_rev
    models = {code: lgb.Booster(model_str=(model_dir / f"lgbm-{name}-{rev}.txt").read_text(encoding="utf-8"))
              for code, name in (("R2", "L"), ("R5", "F"))}
    with connect(args.kb_url or DEFAULT_DB_URL) as db_connection:
        snapshot = load_snapshot_db(db_connection, settings.ontology_version)
    jds, cvs = documents(data)
    jds.update((row["id"], row) for row in jsonl(data / "synthetic-dev-01/jds.jsonl"))

    with connect(args.url) as db_connection, db_connection.transaction():
        db_connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        bulk, rank, hard, edits, evidence = load_sets(db_connection, data, args.edit_map)
        eval_pairs = unique_pairs([*rank, *(row for pair in hard + edits for row in pair)])
        # A pair can be in both rank and edit. R0 has different scopes for those tasks.
        rank_rrf, rrf_order = retrieval_scores(db_connection, settings, snapshot, rank)
        pair_rrf = {}
        for pair in hard + edits:
            pair_rrf.update(retrieval_scores(db_connection, settings, snapshot, pair)[0])
        titles = title_group(db_connection, settings, rank, jds, cvs)
        evidence_rows = list(evidence_predictions(db_connection, settings, evidence))
        (cache / "evidence.jsonl").write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in evidence_rows), encoding="utf-8")
        print(f"Locked sets: {len(rank)} rank pairs, {len(hard)} hard, {len(edits)} edit, "
              f"{len(evidence_rows)} evidence criteria", flush=True)
        train_dev = read_features(args.train_features)
        splits = {row["jd_id"]: row["split"] for row in bulk.values()}
        if any(row["split"] not in ("train", "dev") or splits.get(row["jd_id"]) != row["split"]
               for row in train_dev):
            raise ValueError("Training features must use the locked train/dev JD split")
        inputs = [{key: row[key] for key in METADATA} for row in eval_pairs]
        base = [*train_dev, *feature_rows(db_connection, settings, snapshot, inputs, args.reference_month)]
        write_features(cache / "features-base.csv", base)
        print(f"Exported {len(base)} base feature rows", flush=True)
        evaluation_keys = {(r["jd_id"], r["cv_id"]) for r in eval_pairs}

        def evaluation(rows):
            return [r for r in rows if (r["jd_id"], r["cv_id"]) in evaluation_keys]

        def fit(code, rows):
            train = [r for r in rows if r["split"] in ("train", "dev")]
            return predict(train_variant(code, train, cache, models["R5"].current_iteration()), evaluation(rows))

        def stored(jd, record, cv_ids):
            token_rev = token_version_for(settings, record["embed_model"])
            return (step2_bertscore.load_jd_tokens(db_connection, jd, record["version"], token_rev),
                    step2_bertscore.load_cv_tokens(db_connection, cv_ids, token_rev))

        cap = settings.rerank.timeline.never_relevant_months
        predictions = {"R0": rank_rrf, "R1": {(r["jd_id"], r["cv_id"]): equal_sum(r, FEATURES_F, cap)
                                                for r in evaluation(base)}}
        predictions.update((code, predict(model, evaluation(base))) for code, model in models.items())
        for code, features in replacement_features(db_connection, settings, snapshot, base, stored, variants=("R7",), reference_month=args.reference_month).items():
            write_features(cache / f"features-{code}.csv", features)
            predictions[code] = fit(code, features)
            print(f"Finished {code}", flush=True)
        invariance = invariance_check(db_connection, settings, snapshot, rank, args.reference_month, models["R5"], predictions["R5"])
        skipped = run_gpu(args, db_connection, settings, snapshot, base, eval_pairs, fit, predictions)
    score_rows = [{"variant": code, "jd_id": jd, "cv_id": cv, "score": score}
                  for code, scores in predictions.items() for (jd, cv), score in sorted(scores.items())]
    score_rows.extend({"variant": "R0", "set": "hard/edit", "jd_id": jd, "cv_id": cv, "score": score}
                      for (jd, cv), score in sorted(pair_rrf.items()))
    (cache / "scores.jsonl").write_text("".join(json.dumps(row) + "\n" for row in score_rows), encoding="utf-8")
    audit = data / "labels-v2/author-audit.jsonl"
    md = report(rank, hard, edits, evidence_rows, predictions, rrf_order, titles, jds, cvs, invariance,
                skipped, args.bootstrap, settings, args.reference_month, pair_rrf=pair_rrf, audit_count=len(jsonl(audit)) if audit.exists() else 0)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(out)
    return 0


def register_rerank(parser):
    parser.add_argument("--data-dir", required=True, help="Locked reranking-dataset directory")
    parser.add_argument("--edit-map", required=True, help="M08 test-edit ID mapping JSONL")
    parser.add_argument("--train-features", required=True, help="Exact train/dev features used by deployed F/L")
    parser.add_argument("--cache-dir", required=True, help="Feature and ablation model output directory")
    parser.add_argument("--out", required=True, help="Markdown report")
    parser.add_argument("--url", default=TRAIN_DB)
    parser.add_argument("--kb-url")
    parser.add_argument("--config-dir")
    parser.add_argument("--ref-ym", dest="reference_month", default="2026-12", help="Reference month used by M08 training")
    parser.add_argument("--bootstrap", type=int, default=10000)
    parser.add_argument("--xlmr", default="FacebookAI/xlm-roberta-large", help="Local R6 checkpoint or cached HF repo")
    parser.add_argument("--cross-encoder", default="BAAI/bge-reranker-v2-m3",
                        help="Local R8 checkpoint or cached HF repo")
    parser.set_defaults(func=cmd_rerank)


def local_checkpoint(model):
    from huggingface_hub import snapshot_download

    path = Path(model)
    if path.is_dir():
        return path
    return Path(snapshot_download(model, local_files_only=True))


def xlmr_tokens(db_connection, settings, snapshot, rows, checkpoint):
    """Encode each unique prepared criterion/span once using XLM-R layer 17."""
    import torch
    from transformers import AutoConfig, AutoModel, AutoTokenizer

    from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
    from cvmatch.shared.ai_models.bge_m3 import BgeM3
    from cvmatch.shared.bertscore.stored_tokens import SENTENCE_SPLIT
    from cvmatch.shared.bertscore.prepare_text import prepare_for_bertscore
    from cvmatch.stage3_score_and_rank.step2_bertscore import SCORED_TYPES, _merge

    class Layer17(BgeM3):
        def __init__(self):
            self.torch, self.device, self.batch_size = torch, "cuda", 12
            self.tokenizer = AutoTokenizer.from_pretrained(checkpoint, local_files_only=True)
            config = AutoConfig.from_pretrained(checkpoint, local_files_only=True)
            config.num_hidden_layers = 17
            self.model = AutoModel.from_pretrained(checkpoint, config=config, dtype=torch.float16,
                                                   local_files_only=True).to("cuda").eval()
            self._special_ids = set(self.tokenizer.all_special_ids)

    jd_ids = sorted({row["jd_id"] for row in rows})
    cv_ids = sorted({row["cv_id"] for row in rows})
    jd_text = defaultdict(dict)
    cv_text = defaultdict(dict)
    for row in db_connection.execute("""SELECT c.jd_id, c.criterion_id, c.text_raw FROM jd_criterion c
        JOIN jd j USING (jd_id, version) WHERE j.is_latest AND c.jd_id=ANY(%s)
        AND c.type=ANY(%s)""", (jd_ids, [*SCORED_TYPES, "title_level"])):
        jd_text[row["jd_id"]][row["criterion_id"]] = row["text_raw"]
    for row in db_connection.execute("""SELECT cv_id::text, span_id, text_raw FROM cv_bullet
        WHERE cv_id=ANY(%s::uuid[]) AND section=ANY(%s) AND span_id IS NOT NULL""",
                            (cv_ids, list(settings.rerank.bertscore.span_scope))):
        cv_text[row["cv_id"]][row["span_id"]] = row["text_raw"]
    for row in db_connection.execute("""SELECT cv_id::text, idx, title_raw FROM cv_experience
        WHERE cv_id=ANY(%s::uuid[]) AND kind IN ('job', 'intern')
          AND nullif(btrim(title_raw),'') IS NOT NULL""", (cv_ids,)):
        cv_text[row["cv_id"]][f"title:E{row['idx']}"] = row["title_raw"]

    matcher = SkillMatcher(snapshot)
    distinct = {text for doc in (*jd_text.values(), *cv_text.values()) for text in doc.values()}
    prepared = {text: prepare_for_bertscore(text, matcher, canonicalize_aliases=settings.bertscore.canonicalize_aliases,
                              mask_numbers=settings.bertscore.mask_numbers).text for text in sorted(distinct)}
    encoder = Layer17()
    limit = min(settings.rerank.bertscore.max_tokens, encoder.tokenizer.model_max_length, 512)
    segments = {}
    for text in sorted(set(prepared.values())):
        n_tokens = len(encoder.tokenizer(text, add_special_tokens=True, verbose=False)["input_ids"])
        segments[text] = SENTENCE_SPLIT.split(text) if n_tokens > limit else [text]
    texts = sorted({part for parts in segments.values() for part in parts})
    embeddings = {}
    for start in range(0, len(texts), 256):
        batch = texts[start:start + 256]
        embeddings.update(zip(batch, encoder.token_embeddings(batch, layer=17, max_len=limit)))
        if start % 2048 == 0:
            print(f"R6 encoded {len(embeddings)}/{len(texts)} unique segments", flush=True)

    def blocks(documents):
        return {doc: {key: _merge(list(enumerate(embeddings[p] for p in segments[prepared[text]])), key)
                      for key, text in values.items()} for doc, values in documents.items()}

    return blocks(jd_text), blocks(cv_text)


def cross_encoder_scores(db_connection, settings, snapshot, rows, reference_month, checkpoint):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
    from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext

    context = CvContext.create(settings, snapshot, hmac_key="m11-eval", ingest_ym=reference_month)
    jd_text = {r["jd_id"]: r["query_text"] for r in db_connection.execute(
        "SELECT j.jd_id, q.query_text FROM jd j JOIN jd_query q USING (jd_id, version) "
        "WHERE j.is_latest AND j.jd_id=ANY(%s)", (sorted({r["jd_id"] for r in rows}),))}
    cv_text = {r["cv_id"]: build_cv_record(r["raw_json"], context).embed_text for r in db_connection.execute(
        "SELECT cv_id::text, raw_json FROM cv WHERE cv_id=ANY(%s::uuid[])",
        (sorted({r["cv_id"] for r in rows}),))}
    tokenizer = AutoTokenizer.from_pretrained(checkpoint, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(checkpoint, dtype=torch.float16,
                                                               local_files_only=True).to("cuda").eval()
    keys = [(row["jd_id"], row["cv_id"]) for row in rows]
    result = {}
    with torch.inference_mode():
        for start in range(0, len(keys), 4):
            batch = keys[start:start + 4]
            encoded = tokenizer([jd_text[jd] or "" for jd, _ in batch],
                                [cv_text[cv] or "" for _, cv in batch], padding=True,
                                truncation=True, max_length=1024, return_tensors="pt").to("cuda")
            logits = model(**encoded).logits[:, 0].float().cpu().tolist()
            result.update(zip(batch, logits))
    return result


def run_gpu(args, db_connection, settings, snapshot, base, evaluation, fit, predictions):
    import torch
    from huggingface_hub.errors import LocalEntryNotFoundError

    from cvmatch.evaluation.export_features import write_features

    skipped = {}
    for code, model in (("R6", args.xlmr), ("R8", args.cross_encoder)):
        if not torch.cuda.is_available():
            skipped[code] = "CUDA không khả dụng."
            continue
        try:
            checkpoint = local_checkpoint(model)
        except (LocalEntryNotFoundError, ValueError):
            skipped[code] = f"Thiếu checkpoint {model} trong bộ nhớ đệm cục bộ."
            continue
        try:
            if code == "R6":
                jd_tokens, cv_tokens = xlmr_tokens(db_connection, settings, snapshot, base, checkpoint)
                features = replacement_features(
                    db_connection, settings, snapshot, base,
                    lambda jd, record, cv_ids: (jd_tokens.get(jd, {}), {cv: cv_tokens.get(cv, {}) for cv in cv_ids}),
                    variants=("R6",), reference_month=args.reference_month)["R6"]
                write_features(Path(args.cache_dir) / "features-R6.csv", features)
                predictions[code] = fit(code, features)
                del jd_tokens, cv_tokens
            else:
                predictions[code] = cross_encoder_scores(db_connection, settings, snapshot, evaluation, args.reference_month, checkpoint)
        except (OSError, torch.cuda.OutOfMemoryError) as exc:
            skipped[code] = f"{type(exc).__name__} khi chạy checkpoint {model}: {exc}"
        finally:
            torch.cuda.empty_cache()
    return skipped

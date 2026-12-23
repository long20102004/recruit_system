"""Đánh giá bước 2 (tìm ứng viên) trên tập JD kiểm tra tổng hợp đã khoá: Recall@K của từng nhánh và
của kết quả gộp. Công cụ offline cho thí nghiệm.
"""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from cvmatch.shared.settings import load_settings
from cvmatch.shared.database import DEFAULT_DB_URL, connect
from cvmatch.shared.knowledge_base.database_store import load_snapshot_db
from cvmatch.shared.text_tools.word_lists import Lexicons
from cvmatch.evaluation.confidence_interval import paired_bootstrap
from cvmatch.stage2_find_candidates.find_candidates import retrieve_jd_to_cvs
from cvmatch.stage2_find_candidates import step2_branch_role as branch_role
from cvmatch.stage2_find_candidates import step2_branch_semantic as branch_semantic
from cvmatch.stage2_find_candidates import step2_branch_skills as branch_skill
from cvmatch.stage2_find_candidates.step1_eligibility_filter import VERSION_KEYS, eligible_cv
from cvmatch.stage2_find_candidates.step3_merge_branches import BRANCHES

TRAIN_DB = DEFAULT_DB_URL + '_v2_train'
POOL_DEPTH = 30
ANN_DEPTH = 200
CUTS = (20, 50)
METHODS = (*BRANCHES, 'union', 'rrf')


def jsonl(path):
    with Path(path).open(encoding='utf-8-sig') as handle:
        return [json.loads(line) for line in handle if line.strip()]


def documents(data):
    bulk = data / 'synthetic-bulk-03'
    jds = {row['id']: row for row in jsonl(bulk / 'jds.jsonl')}
    cvs = {row['id']: row for folder in (bulk, data / 'synthetic-dev-01')
           for row in jsonl(folder / 'cvs.jsonl')}
    return jds, cvs


def test_jds(split):
    if not split['test_locked']:
        raise ValueError('Expected a locked test split')
    test = {
        'niches': sorted((row['family'], row['niche']) for row in split['niches'] if row['split'] == 'test'),
        **{field: sorted(key for key, value in split[field].items() if value == 'test')
           for field in ('jds', 'cvs')},
        'pairs': sorted(key for key, value in split['pairs'].items() if value['split'] == 'test'),
    }
    if digest(test) != split['test_sha256']:
        raise ValueError('Test lock checksum mismatch')
    return test['jds']


def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(',', ':')).encode('utf-8')).hexdigest()


def ranks_at(rankings, method, k):
    if method == 'union':
        return set().union(*(rankings[b][:k] for b in BRANCHES))
    return set(rankings[method][:k])


def pool_pairs(rankings):
    return {(jd, cv) for jd, ranks in rankings.items()
            for cv in ranks_at(ranks, 'union', POOL_DEPTH) | ranks_at(ranks, 'rrf', POOL_DEPTH)}


def _has_hnsw(plan):
    return (plan.get('Index Name') == 'cv_vector_dense_hnsw'
            or any(_has_hnsw(node) for node in plan.get('Plans', ())))


class _SemanticPlan:
    """Verify the access path on the actual query issued by the semantic branch."""

    def __init__(self, cursor, ann):
        self.cursor = cursor
        self.connection = cursor.connection
        self.ann = ann
        self.verified = False

    def execute(self, query, params=None):
        if isinstance(query, str) and query.startswith('WITH eligible'):
            plan = self.cursor.execute('EXPLAIN (FORMAT JSON) ' + query, params).fetchone()['QUERY PLAN'][0]['Plan']
            if _has_hnsw(plan) != self.ann:
                raise ValueError(f'PostgreSQL did not choose the expected semantic path (HNSW={self.ann})')
            self.verified = True
        return self.cursor.execute(query, params)


def _semantic(cur, scope, dense, settings, n_pool, *, ann):
    if dense is None:
        raise ValueError('Test JD is missing a nonzero dense vector')
    traced = _SemanticPlan(cur, ann)
    threshold = 0 if ann else n_pool
    with cur.connection.transaction(force_rollback=True):
        # The small corpus normally uses an exact scan. Force the ANN plan only for comparison.
        if ann:
            cur.execute('SET LOCAL enable_seqscan = off')
        rows, _ = branch_semantic.search(traced, scope, ANN_DEPTH, dense,
                                        settings.model_copy(update={'exact_below': threshold}),
                                        reverse=False, n_pool=n_pool)
    if not traced.verified:
        raise ValueError('Semantic scan did not execute')
    return rows


def _inventory(db_connection, jd_sources, cv_sources):
    original, edits = {}, set()
    for row in db_connection.execute("""
        SELECT cv_id, raw_json->>'source_id' AS source_id
        FROM cv WHERE is_latest AND status = 'active'
    """):
        source = row['source_id']
        if source and '::edit' in source:      # ::edit (T-edit) va ::edit2 (T-edit v2)
            edits.add(row['cv_id'])
        else:
            original[row['cv_id']] = source
    if len(original) != len(cv_sources) or set(original.values()) != set(cv_sources):
        raise ValueError('Active original CVs disagree with the dataset inventory')
    jds = {}
    for row in db_connection.execute("""
        SELECT j.jd_id, j.version, coalesce(j.raw_json->>'source_id', j.jd_id) AS source_id,
               j.ontology_version, j.pipeline_version, j.embed_model,
               CASE WHEN l2_norm(v.dense) > 0 THEN v.dense::text END AS dense
        FROM jd j LEFT JOIN jd_vector v USING (jd_id, version)
        WHERE j.is_latest AND coalesce(j.raw_json->>'source_id', j.jd_id) = ANY(%s)
    """, (jd_sources,)):
        if row['source_id'] in jds:
            raise ValueError(f"Duplicate active JD for {row['source_id']}")
        jds[row['source_id']] = row
    if jds.keys() != set(jd_sources):
        raise ValueError('Missing test JDs in the database')
    return original, edits, jds


def _case_signals(cur, scope, jd_key, symbols, sources, min_confidence, skills):
    from psycopg.types.json import Jsonb

    cte, params = scope
    groups = cur.execute("""
        SELECT fields->'options' AS options FROM jd_criterion
        WHERE (jd_id, version) = (%s, %s) AND type = 'skill_group' AND required
        ORDER BY group_no, criterion_id
    """, jd_key).fetchall()
    options = [dict(g=group, n=len(row['options']), i=i, concept=option.get('concept_id'),
                    raw=symbols.apply(option['raw_term']) if option.get('raw_term') else None,
                    display=option.get('raw_term') or option.get('concept_id'))
               for group, row in enumerate(groups) for i, option in enumerate(row['options'])]
    signals = defaultdict(dict)
    for row in cur.execute(cte + """
        , options AS (
            SELECT * FROM jsonb_to_recordset(%s) o(g int, n int, i int, concept text, raw text, display text)
        ), hits AS (
            SELECT t.cv_id, o.g, o.n, o.i, o.display, true AS raw
            FROM options o JOIN cv_text_search t ON t.tsv_work @@ phraseto_tsquery('simple', o.raw)
            JOIN eligible e ON t.cv_id = e.item_id WHERE o.concept IS NULL
            UNION ALL
            SELECT s.cv_id, o.g, o.n, o.i, o.display, false AS raw
            FROM options o JOIN cv_skill_evidence s ON s.concept_id = o.concept
            JOIN eligible e ON s.cv_id = e.item_id WHERE s.level = 1.0
        )
        SELECT cv_id, min(display) FILTER (WHERE raw) AS raw,
               CASE WHEN max(n) > 1 AND count(DISTINCT i) = 1 THEN min(display) END AS only_option
        FROM hits GROUP BY cv_id, g ORDER BY cv_id, g
    """, (*params, Jsonb(options))):
        for column in ('raw', 'only_option'):
            if row[column]:
                value = row[column]
                if column == 'only_option' and value in skills:
                    value = f'{skills[value].name} ({value})'
                signals[sources[str(row['cv_id'])]].setdefault(column, value)
    for row in cur.execute(cte + """
        SELECT e.item_id, min(r.target_group) AS target_group
        FROM eligible e JOIN cv_role_fit r ON r.cv_id = e.item_id
        CROSS JOIN jd_query j
        CROSS JOIN LATERAL jsonb_to_recordset(j.target_groups) AS g("group" text, conf real)
        WHERE (j.jd_id, j.version) = (%s, %s) AND g.conf >= %s
          AND g."group" = r.target_group AND r.relevant_months > 0
        GROUP BY e.item_id
    """, (*params, *jd_key, min_confidence)):
        signals[sources[str(row['item_id'])]]['role'] = row['target_group']
    return dict(signals)


def collect(jd_sources, cv_sources, url=TRAIN_DB, kb_url=DEFAULT_DB_URL, config_dir=None, *, compare_ann=False):
    settings = load_settings(config_dir)
    with connect(kb_url) as kb_conn:
        snapshot = load_snapshot_db(kb_conn, settings.ontology_version)
    symbols = Lexicons.from_config(settings).symbols
    config = settings.retrieve
    depth = config.modes.sourcing.L
    if depth < max(POOL_DEPTH, *CUTS):
        raise ValueError('Sourcing branch depth is smaller than an evaluation cutoff')
    rankings, overlaps, signals = {}, {}, {}
    with connect(url) as db_connection, db_connection.transaction():
        db_connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        cvs, edits, jds = _inventory(db_connection, jd_sources, cv_sources)
        sources = {str(key): value for key, value in cvs.items()}

        def source_ids(rows):
            return [sources[str(row['item_id'])] for row in rows]

        for source in jd_sources:
            jd = jds[source]
            jd_key = (jd['jd_id'], jd['version'])
            scope = eligible_cv(tuple(jd[key] for key in VERSION_KEYS), 'sourcing', None, edits, {}, False)
            production = retrieve_jd_to_cvs(db_connection, settings, snapshot, jd['jd_id'], exclude_cv_ids=edits, persist=False)
            if production.n_pool != len(cvs):
                raise ValueError(f'{source}: eligible corpus {production.n_pool}, expected {len(cvs)}')
            with db_connection.cursor() as cur:
                role, _ = branch_role.jd_to_cvs(cur, scope, depth, jd_key, config.role.min_group_confidence,
                                                rng=config.role.target_range)
                skill, _ = branch_skill.jd_to_cvs(cur, scope, depth, jd_key, snapshot, symbols,
                                                config.skill.evidence_level)
                sem, _ = branch_semantic.search(cur, scope, depth, jd['dense'], config.semantic,
                                                reverse=False, n_pool=len(cvs))
                rankings[source] = dict(role=source_ids(role), skill=source_ids(skill), sem=source_ids(sem),
                                        rrf=source_ids(production.candidates))
                if compare_ann:
                    exact = source_ids(_semantic(cur, scope, jd['dense'], config.semantic, len(cvs), ann=False))
                    ann = source_ids(_semantic(cur, scope, jd['dense'], config.semantic, len(cvs), ann=True))
                    overlaps[source] = len(set(exact) & set(ann)) / ANN_DEPTH
                    signals[source] = _case_signals(cur, scope, jd_key, symbols, sources,
                                                    config.role.min_group_confidence, snapshot.skills)
        metadata = {'corpus': len(cvs), 'excluded_edits': len(edits), 'config_hash': settings.config_hash(),
                    'ontology': snapshot.ontology_version, 'embedding': settings.models.embed.key,
                    'branch_depth': depth, 'rrf_depth': config.modes.sourcing.K}
    return rankings, overlaps, metadata, signals


def pooled_labels(split, merged, pool):
    labels = {}
    for row in split['pairs'].values():
        pair = (row['jd_id'], row['cv_id'])
        if row['split'] == 'test' and pair in pool:
            if pair in labels:
                raise ValueError(f'Duplicate original pair {pair}')
            labels[pair] = row
    for row in merged:
        pair = (row['jd_id'], row['cv_id'])
        grade = row['grade']
        if (pair not in pool or pair in labels or not row['label_source']
                or (grade is not None and (type(grade) is not int or grade not in range(4)))):
            raise ValueError(f'Unexpected, duplicate or invalid merged R-pool label for {pair}')
        labels[pair] = row
    return labels


def cut_metrics(rankings, positives, method, k, *, n_boot=2000):
    """Macro by JD over queries with at least one known positive in the given stratum."""
    recall = {}
    missed, trimmed = 0, 0
    for jd, positive in positives.items():
        if not positive:
            continue
        ranks = rankings[jd]
        at_cut = ranks_at(ranks, method, k)
        horizon = max(map(len, ranks.values()))
        recall[jd] = len(positive & at_cut) / len(positive)
        missed += len(positive - at_cut)
        trimmed += len(positive & (ranks_at(ranks, method, horizon) - at_cut))
    ci = paired_bootstrap(dict.fromkeys(recall, 0.0), recall, n_boot=n_boot)
    return ci, missed, trimmed, recall


def unique_positives(rankings, positives, k):
    unique = dict.fromkeys(BRANCHES, 0)
    for jd, positive in positives.items():
        top = {b: ranks_at(rankings[jd], b, k) for b in BRANCHES}
        for branch in BRANCHES:
            other = set().union(*(top[b] for b in BRANCHES if b != branch))
            unique[branch] += len(positive & (top[branch] - other))
    return unique


def _distribution(labels):
    counts = Counter(row['grade'] for row in labels.values())
    return ' / '.join(str(counts[g]) for g in (0, 1, 2, 3, None))


def _strata(labels, jds, cvs):
    groups = defaultdict(lambda: defaultdict(set))
    groups['All']
    for (jd, cv), row in labels.items():
        strata = ('All', f"Family · {jds[jd]['family']}",
                  f"Language · {jds[jd]['language']} → {cvs[cv]['language']}",
                  f"Source · {row['label_source']}")
        for stratum in strata:
            groups[stratum][jd]
            if row['grade'] in (2, 3):
                groups[stratum][jd].add(cv)
    return groups


def _hard_cases(labels, jds, cvs, signals):
    import re

    rules = {
        'Different title, same work': 'Grade ≥2, a shared normalized role with positive relevant months, and disjoint non-level title words',
        'Out-of-KB skill': 'Grade ≥2 and a named required tool with no KB concept that matches the CV work index',
        'OR group': 'Grade ≥2 and indexed work evidence for exactly one explicit option in a required multi-option group',
        'Short CV': 'Grade ≥2 and section word count at or below the corpus tenth percentile',
        'English JD / Vietnamese CV': 'Grade ≥2 with corpus language tags en / vi',
        'Vietnamese JD / English CV': 'Grade ≥2 with corpus language tags vi / en',
        'Mixed-language CV': 'Grade ≥2 with corpus language tag mixed on the CV',
    }
    lengths = {key: sum(len(text.split()) for text in doc['sections'].values()) for key, doc in cvs.items()}
    short = sorted(lengths.values())[(len(lengths) - 1) // 10]
    candidates = defaultdict(list)
    for (jd, cv), row in labels.items():
        if row['grade'] not in (2, 3):
            continue
        jd_doc, cv_doc = jds[jd], cvs[cv]
        signal = signals[jd].get(cv, {})
        title_words = [set(re.findall(r'\w+', doc['sections'].get('title', '').casefold()))
                       - {'senior', 'junior', 'lead', 'intern', 'mid', 'staff'} for doc in (jd_doc, cv_doc)]
        if signal.get('role') and all(title_words) and not set.intersection(*title_words):
            titles = ' / '.join(doc['sections']['title'] for doc in (jd_doc, cv_doc))
            candidates['Different title, same work'].append((jd, cv, f"{signal['role']}; {titles}"))
        if signal.get('raw', '').casefold() in {'paddleocr', 'polars', 'tesseract'}:
            candidates['Out-of-KB skill'].append((jd, cv, signal['raw']))
        if signal.get('only_option'):
            candidates['OR group'].append((jd, cv, signal['only_option']))
        if lengths[cv] <= short:
            candidates['Short CV'].append((jd, cv, f'{lengths[cv]} words (threshold {short})'))
        langs = jd_doc['language'], cv_doc['language']
        if langs == ('en', 'vi'):
            candidates['English JD / Vietnamese CV'].append((jd, cv, 'en / vi'))
        if langs == ('vi', 'en'):
            candidates['Vietnamese JD / English CV'].append((jd, cv, 'vi / en'))
        if langs[1] == 'mixed':
            candidates['Mixed-language CV'].append((jd, cv, f'{langs[0]} / mixed'))
    cases, selected = [], set()
    for name, rule in rules.items():
        available = (case for case in candidates[name] if case[:2] not in selected)
        case = min(available, key=lambda item: digest(item[:2]), default=None)
        if case is not None:
            selected.add(case[:2])
        cases.append((name, rule, case))
    return cases


def _interval(result):
    return f'{result.diff:.3f} [{result.lo:.3f}, {result.hi:.3f}]' if result else '—'


def _pass(value):
    return 'Pass' if value else 'Fail'


def render_report(rankings, overlaps, metadata, labels, pool, jds, cvs, signals, *, n_boot=2000, progress=None):
    pending = len(pool) - len(labels)
    boot_ann = paired_bootstrap(dict.fromkeys(overlaps, 0.0), overlaps, n_boot=n_boot)
    min_overlap = min(overlaps.values())
    # Fix the case list against the original judges before new R-pool judgments arrive.
    originals = {pair: row for pair, row in labels.items() if row.get('split') == 'test'}
    cases = _hard_cases(originals, jds, cvs, signals)
    found = sum(case is not None and case[1] in ranks_at(rankings[case[0]], 'rrf', 50)
                for _, _, case in cases)
    lines = [
        '# M11.1 · Matching v2 retrieval', '',
        'Labels = LLM judge per rubric. The inputs are synthetic JD/CV documents.', '',
        f"Corpus: **{metadata['corpus']:,} original CVs** across both synthetic cohorts. "
        f"Excluded **{metadata['excluded_edits']} `::edit` CVs** before scoring. "
        f"Queries: **{len(rankings)}** locked test-rank JDs. KB `{metadata['ontology']}`, "
        f"stored embeddings `{metadata['embedding']}`. Config hash `{metadata['config_hash']}`.", '',
        f'Pool: **{len(pool):,}** unique pairs from each JD’s Role, Skill, Semantic and production RRF Top 30. '
        f'**{len(labels):,}** have an accepted judgment and **{pending:,}** are pending. '
        f'Accepted distribution (grade 0 / 1 / 2 / 3 / insufficient): **{_distribution(labels)}**.',
    ]
    if pool_hash := metadata.get('pool_config_hash'):
        lines[4:4] = [f'The full config hash at pool generation was `{pool_hash}`. The pool membership '
                      'and all ranked-list digests reproduced under the evaluation configuration.', '']
    if pending and progress:
        counts = ' / '.join(str(progress['grade_counts'].get(grade, 0))
                            for grade in ('0', '1', '2', '3', 'insufficient'))
        lines += ['', f"Validated new judgments awaiting merge: **{progress['count']:,}** "
                  f"({', '.join(progress['sources'])}), distribution **{counts}** in the same grade order. "
                  f"Remaining judge decisions: **{pending - progress['count']:,}**."]
    lines += ['', '## Acceptance', '', '| Check | Result | Status |', '| --- | --- | --- |']
    if pending:
        lines.extend(f'| {name} | Awaiting the complete R-pool merge | Pending |' for name in (
            'Union Recall@50 ≥ 0.90', 'Union Recall@50 exceeds every single branch',
            'Each branch has unique positives at 50'))
    else:
        groups = _strata(labels, jds, cvs)
        all_positive = groups['All']
        scores = {method: cut_metrics(rankings, all_positive, method, 50, n_boot=n_boot)
                  for method in METHODS}
        union = scores['union'][0]
        unique = unique_positives(rankings, all_positive, 50)
        wins = union is not None and all(union.diff > scores[b][0].diff for b in BRANCHES)
        verdict = _pass(union.diff >= 0.90) if union else 'Undefined'
        lines.extend([
            f'| Union Recall@50 ≥ 0.90 | {_interval(union)} | {verdict} |',
            f'| Union Recall@50 exceeds every single branch | {_interval(union)} | {_pass(wins)} |',
            f'| Each branch has unique positives at 50 | {unique} | {_pass(all(unique.values()))} |',
        ])
    lines += [
        f'| All required hard cases in production RRF Top 50 | {found}/{len(cases)} | {_pass(found == len(cases))} |',
        f'| ANN vs exact Top 200 overlap ≥ 0.98 | Macro {_interval(boot_ann)}; minimum {min_overlap:.3f}; '
        f'{sum(value >= 0.98 for value in overlaps.values())}/{len(overlaps)} JDs meet 0.98 | '
        f'{_pass(min_overlap >= 0.98)} |',
        '| Ranking digest reproduced from the handoff | All single-branch and RRF lists match | Pass |', '',
        'ANN and exact used the same stored halfvec query vectors and the same eligibility and database snapshot. '
        'The evaluation verified the `cv_vector_dense_hnsw` index in the ANN plan and its absence in the exact plan. '
        'The overlap denominator is 200 for every JD. The threshold applies to every JD. '
        f'Intervals use {n_boot:,} percentile bootstrap draws with replacement by JD.', '',
        'At each cutoff, Union is the set union of the three equally cut single-branch lists. '
        'RRF is the production reranked retrieval list. Positive means grade 2 or 3. '
        'Only pooled pairs with a grade contribute ground truth. '
        'Pairs outside the pool and within-pool `insufficient` judgments remain unknown. '
        'Macro recall omits JDs with zero known positives in the relevant stratum.', '',
    ]
    if pending:
        lines.append('Recall, cutoff losses and unique contributions are pending the complete R-pool merge.')
    else:
        lines.extend(_recall_report(rankings, groups, scores, wins, n_boot))
    lines += ['', '## Hard cases', '',
              'One distinct case per rule in table order, chosen by minimum stable SHA-256 of the JD/CV IDs among qualifying '
              'bulk-03 positives in the pool, with no Top 50 filter. This fixes selection before new '
              'R-pool judgments arrive. Work-index rules use ingested required skill groups and direct '
              'work evidence. The raw-term case considers the named tools PaddleOCR, Polars and Tesseract '
              'identified in the test data. Listed-only skills and KB descendant expansion do not establish an OR witness.', '',
              '| Case | Selection rule | JD / CV and evidence | Role / Skill / Semantic ranks | RRF rank |',
              '| --- | --- | --- | --- | --- |']
    missed_cases = []
    for name, rule, case in cases:
        if case is None:
            lines.append(f'| {name} | {rule} | No qualifying bulk-03 positive in the pool | — | — |')
            continue
        jd, cv, evidence = case
        branches = {branch: rankings[jd][branch].index(cv) + 1 if cv in rankings[jd][branch] else None
                    for branch in BRANCHES}
        rrf = rankings[jd]['rrf']
        rank = rrf.index(cv) + 1 if cv in rrf else f'Outside Top {len(rrf)}'
        if cv not in rrf[:50]:
            early = ', '.join(f'{branch} at rank {position}' for branch, position in branches.items()
                              if position is not None and position <= 50)
            detail = f'{early} retrieved it within the branch cutoff.' if early else 'All branches missed it at 50.'
            missed_cases.append(f'- {jd} / {cv} reached RRF rank {rank}. {detail}')
        witness = f'{jd} / {cv}; {evidence}'.replace('|', r'\|')
        single_ranks = ' / '.join(str(position) if position is not None else '—' for position in branches.values())
        lines.append(f'| {name} | {rule} | {witness} | {single_ranks} | {rank} |')
    if missed_cases:
        lines += ['', *missed_cases]
    return '\n'.join(lines) + '\n'


def _recall_report(rankings, groups, scores, wins, n_boot):
    all_positive = groups['All']
    union = scores['union'][0]
    unique = unique_positives(rankings, all_positive, 50)
    lines = []
    lines += [
        '## Recall and positive losses', '',
        'Cells show recall [95% CI]; missed positive pairs; positives dropped at the cut from the full retrieved list. '
        'Counts sum over JDs. Each column uses its own candidate list. Family is the JD family. '
        'Language uses dataset document tags; source uses the original bulk-03 or merged judge source.', '',
        '| Stratum | K | JDs with positives | Role | Skill | Semantic | Union | RRF |',
        '| --- | ---: | ---: | --- | --- | --- | --- | --- |',
    ]
    for name, positives in sorted(groups.items()):
        for k in CUTS:
            cells = []
            for method in METHODS:
                interval, missed, trimmed, _ = cut_metrics(rankings, positives, method, k, n_boot=n_boot)
                cells.append(f'{_interval(interval)}; {missed}; {trimmed}' if interval else '—')
            lines.append(f'| {name} | {k} | {sum(map(bool, positives.values()))} | ' + ' | '.join(cells) + ' |')
    lines += ['', 'Unique positive pairs at each cutoff (Role / Skill / Semantic): ' + '; '.join(
        f'K={k}: ' + ' / '.join(map(str, unique_positives(rankings, all_positive, k).values())) for k in CUTS) + '.',
        '', 'Paired macro Recall@50 improvements, Union minus each branch:', '']
    for branch in BRANCHES:
        lines.append(f'- {branch}: {_interval(paired_bootstrap(scores[branch][3], scores["union"][3], n_boot=n_boot))}')
    if not wins or not union or union.diff < 0.90 or not all(unique.values()):
        lines += ['', 'The cutoff-loss counts distinguish positives ranked below 50 from positives absent '
                  'from the retrieved horizon.']
    return lines


def cmd_retrieval(args):
    data = Path(args.data_dir)
    split = json.loads((data / 'split.json').read_text(encoding='utf-8'))
    jds, cvs = documents(data)
    rankings, overlaps, metadata, signals = collect(test_jds(split), cvs, args.url, args.kb_url or DEFAULT_DB_URL,
                                                    args.config_dir, compare_ann=True)
    pool = pool_pairs(rankings)
    manifest = json.loads(Path(args.manifest).read_text(encoding='utf-8'))
    if (manifest['test_sha256'] != split['test_sha256'] or manifest['pool_sha256'] != digest(sorted(pool))):
        raise ValueError('Live R-pool membership differs from the handoff')
    if manifest['rankings_sha256'] != digest(rankings):
        raise ValueError('Live rankings differ from the pool-generation run')
    if manifest['config_hash'] != metadata['config_hash']:
        metadata['pool_config_hash'] = manifest['config_hash']
    labels_path = Path(args.labels) if args.labels else data / 'labels-v2' / 'R-pool.jsonl'
    if labels_path.is_file():
        if manifest.get('merged_sha256') != sha256(labels_path.read_bytes()).hexdigest():
            raise ValueError('Merged labels checksum differs from the handoff')
        merged = jsonl(labels_path)
    else:
        merged = []
        if not args.allow_pending:
            raise FileNotFoundError(f'Merged R-pool labels are required: {labels_path}')
    labels = pooled_labels(split, merged, pool)
    if len(labels) != len(pool) and labels_path.is_file():
        raise ValueError('Merged labels do not cover the R-pool')
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_report(rankings, overlaps, metadata, labels, pool, jds, cvs, signals,
                                 progress=manifest.get('validation_progress')), encoding='utf-8')
    print(f'Wrote {out}')
    return 0

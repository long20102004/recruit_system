import pytest

from cvmatch.command_line import build_parser
from cvmatch.evaluation.evaluate_retrieval import (
    _hard_cases, _has_hnsw, cut_metrics, pool_pairs, pooled_labels, render_report, test_jds as locked_jds,
    unique_positives,
)


def test_pool_includes_rrf_and_excludes_single_branch_rank_31():
    role = [f'role-{i}' for i in range(1, 32)]
    ranks = {'jd': dict(role=role, skill=['skill'], sem=['sem'], rrf=['rrf', 'sem'])}
    assert pool_pairs(ranks) == {('jd', cv) for cv in [*role[:30], 'skill', 'sem', 'rrf']}


def test_known_labels_are_restricted_to_pool_and_preserve_insufficient():
    split = {'pairs': {
        'first': dict(jd_id='jd', cv_id='known', grade=2, split='test'),
        'second': dict(jd_id='jd', cv_id='outside', grade=3, split='test'),
    }}
    pool = {('jd', 'known'), ('jd', 'judged'), ('jd', 'unseen')}
    merged = [dict(jd_id='jd', cv_id='judged', grade=None, label_source='openai/codex')]
    labels = pooled_labels(split, merged, pool)
    assert {key: row['grade'] for key, row in labels.items()} == {('jd', 'known'): 2, ('jd', 'judged'): None}
    with pytest.raises(ValueError, match='duplicate'):
        pooled_labels(split, merged + merged, pool)
    with pytest.raises(ValueError, match='Unexpected'):
        pooled_labels(split, [dict(merged[0], cv_id='outside')], pool)


def test_macro_recall_cut_losses_and_bootstrap_by_jd():
    ranks = {
        'a': dict(role=['r', 'late'], skill=['s'], sem=['s'], rrf=['unknown', 's']),
        'b': dict(role=['unknown'], skill=['wrong'], sem=['hit'], rrf=['hit']),
        'empty': dict(role=[], skill=[], sem=[], rrf=[]),
    }
    positives = {'a': {'r', 'late', 's', 'unretrieved'}, 'b': {'hit'}, 'empty': set()}
    ci, missed, trimmed, per_jd = cut_metrics(ranks, positives, 'union', 1)
    assert per_jd == {'a': 0.5, 'b': 1.0}
    assert (ci.diff, ci.lo, ci.hi, ci.n) == (0.75, 0.5, 1.0, 2)
    assert (missed, trimmed) == (2, 1)
    assert unique_positives(ranks, positives, 1) == {'role': 1, 'skill': 0, 'sem': 1}
    assert cut_metrics(ranks, positives, 'rrf', 1)[3] == {'a': 0.0, 'b': 1.0}
    assert cut_metrics(ranks, {'empty': set()}, 'rrf', 1)[0] is None


def test_hard_cases_use_structural_signals_and_positive_labels_only():
    def doc(title, language):
        return dict(language=language, sections=dict(title=title))

    jds = {'j': doc('Pipeline owner', 'en')}
    cvs = {'c': doc('Ingestion engineer', 'vi'), 'tool': doc('Ingestion engineer', 'vi'),
           'or': doc('Developer', 'vi'), 'language': doc('Data engineer', 'vi'),
           'shortest': doc('Dev', 'en'), 'negative': doc('Machine learning', 'mixed')}
    labels = {('j', cv): {'grade': 2} for cv in cvs if cv != 'negative'}
    labels['j', 'negative'] = {'grade': 1}
    signals = {'j': {'c': {'role': 'data'}, 'tool': {'raw': 'polars'}, 'or': {'only_option': 'Kafka'}}}
    cases = {name: pick for name, _, pick in _hard_cases(labels, jds, cvs, signals)}
    assert cases['Different title, same work'][:2] == ('j', 'c')
    assert cases['Out-of-KB skill'][2] == 'polars'
    assert cases['OR group'][2] == 'Kafka'
    assert cases['English JD / Vietnamese CV'][:2] == ('j', 'language')
    assert cases['Mixed-language CV'] is None


def test_index_plan_detection_and_cli_registration():
    assert _has_hnsw({'Plans': [{'Index Name': 'cv_vector_dense_hnsw'}]})
    assert not _has_hnsw({'Plans': [{'Index Name': 'other_index'}]})
    parsed = build_parser().parse_args(['eval', 'retrieval', '--data-dir', 'data', '--manifest', 'pool.json',
                                       '--out', 'report.md'])
    assert parsed.cmd == 'retrieval' and not parsed.allow_pending
    with pytest.raises(ValueError, match='locked'):
        locked_jds({'test_locked': False})


def test_report_requires_complete_pool_for_recall_acceptance():
    rankings = {'a': dict(role=['x'], skill=['y'], sem=['z'], rrf=['x', 'y', 'z'])}
    pool = pool_pairs(rankings)
    metadata = dict(corpus=3, excluded_edits=1, ontology='fixture', embedding='test', config_hash='hash')
    jds = {'a': dict(family='backend', language='en', sections={'title': 'Engineer'})}
    cvs = {cv: dict(language='vi', sections={'title': 'Developer'}) for cv in ('x', 'y', 'z')}
    labels = {('a', 'x'): dict(grade=2, label_source='bulk', split='test')}
    signals = {'a': {'x': {'role': 'backend'}}}
    args = (rankings, {'a': 1.0}, metadata, labels, pool, jds, cvs, signals)
    pending = render_report(*args)
    assert 'Awaiting the complete R-pool merge | Pending' in pending
    assert '## Recall and positive losses' not in pending
    labels.update({('a', cv): dict(grade=2, label_source='openai/codex') for cv in ('y', 'z')})
    report = render_report(*args)
    assert '## Recall and positive losses' in report
    assert '| Union Recall@50 ≥ 0.90 | 1.000 [1.000, 1.000] | Pass |' in report
    assert '| Language · en → vi | 50 | 1 |' in report
    assert '| Source · openai/codex | 50 | 1 |' in report

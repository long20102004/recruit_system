"""Local affirmative/negative evidence for rubric anchors.
Hints are alternatives, not independent requirements. This guard does not verify arbitrary facts.
"""
from __future__ import annotations
import re
from .coverage import normalize,contains_phrase

# Split coordinated statements as well as sentences, preserving dots inside API identifiers.
_SPLIT = re.compile(r'(?<=[.!?])\s+|[,;\n]+|\s+(?:và|nhưng|and|but)\s+', re.I)
_ASSERTION = re.compile(r'(?<!\w)(?:hỗ trợ|cung cấp|xây trên|xây dựng trên|dựa trên|được xây|sử dụng|dùng|là|có|giúp|cho phép|supports?|provides?|uses?|built on|based on|is|are)(?!\w)',re.I)
_NEGATION = re.compile(r"(?<!\w)(?:không|chẳng|chưa|not|never|cannot|can't|do(?:es)?n't|isn't|aren't)(?!\w)", re.I)
_ADDITIVE_NEGATION = re.compile(r'\bkhông\s+(?:chỉ|những)\b|\bnot\s+only\b')
_LEADING_SUBJECT = re.compile(r'^[-–—*•\s]*(?:(?:a|an|the)\s+)?(?:python\s+)?')

# Common mixed Vietnamese/English phrasing. The subject must occur both in
# the criterion and in the clause, e.g. keeping a key unchanged, not a value.
_CONCEPT_ALIASES = {
    'cùng đối tượng': (('==', 'tham chiếu'), ('chung instance', 'cùng instance', 'chung đối tượng')),
    'bất biến': (('key', 'khóa', 'tuple'), ('giữ nguyên', 'giữ cố định')),
}


def evidence_units(answer: str) -> list[str]:
    # Protect separators inside calls such as Objects.equals(a,b).
    depth=0;protected=[]
    for char in answer:
        if char in '([{': depth+=1
        if char in ',;' and depth:
            protected.append('\ue000' if char==',' else '\ue001')
        else: protected.append(char)
        if char in ')]}': depth=max(0,depth-1)
    units=[unit.strip().replace('\ue000',',').replace('\ue001',';')
        for unit in _SPLIT.split(''.join(protected)) if unit.strip()]
    return units[:24] or [answer]


def _has_negation(text: str) -> bool:
    # "not only ..." is not a denial of the following proposition.
    return bool(_NEGATION.search(_ADDITIVE_NEGATION.sub('', text)))


def clauses_by_criterion(clauses: list[str], criteria: list[dict], language: str) -> list[list[str]]:
    """Scope explicitly named subjects to criteria that describe the same subject."""
    hints = {normalize(hint) for criterion in criteria for hint in criterion.get('hints', []) if hint}
    patterns = [
        (hint, re.compile(re.escape(hint) + ('s?' if language == 'en' and hint[-1:].isalpha()
                                             and not hint.endswith('s') else '') + r'(?!\w)'))
        for hint in sorted(hints - {''}, key=lambda value: (-len(value), value))
    ]

    def subject(start: str, candidates: list[tuple[str, re.Pattern[str]]]) -> str | None:
        return next((hint for hint, pattern in candidates if pattern.match(start)), None)

    subjects = [subject(_LEADING_SUBJECT.sub('', normalize(criterion['label'])), patterns)
                for criterion in criteria]
    known = set(subjects) - {None}
    if len(known) < 2:
        return [clauses] * len(criteria)

    known_patterns = [(hint, pattern) for hint, pattern in patterns if hint in known]
    tagged = []
    previous_bare_subject = None
    for clause in clauses:
        start = _LEADING_SUBJECT.sub('', normalize(clause))
        owner = subject(start, known_patterns)
        # The conjunction splitter can leave "List" on its own before
        # "tuple ...". Keep the shared predicate available to both criteria.
        owners = {owner, previous_bare_subject} - {None} if owner else set()
        tagged.append((clause, owners))
        previous_bare_subject = next(
            (hint for hint, pattern in known_patterns if pattern.fullmatch(start)), None
        )
    return [
        [clause for clause, owners in tagged if not owners or target in owners] if target else clauses
        for target in subjects
    ]


def local_evidence(clauses: list[str], criterion: dict, other_labels: list[str]) -> dict:
    anchors=[criterion.get('label',''), *criterion.get('hints',[])]
    aliases = []
    for hint in criterion.get('hints', []):
        subjects, phrases = _CONCEPT_ALIASES.get(normalize(hint), ((), ()))
        for subject in subjects:
            if contains_phrase(criterion['label'], subject):
                aliases.extend((subject, phrase) for phrase in phrases)
    # Common terms such as "phần tử" don't tell us which property is being denied.
    shared_hints = {normalize(hint) for hint in criterion.get('hints', [])
                    if any(contains_phrase(label, hint) for label in other_labels)}
    affirmative=[];negated=[];mentions=[]
    references=criterion.get('reference_answers') or []
    reference_units = {normalize(unit).rstrip('.!?') for ref in references for unit in evidence_units(ref)}
    expects_negation = _has_negation(normalize(evidence_units(criterion.get('label', ''))[0]))
    for raw in clauses:
        unit=normalize(raw)
        # A reference can correctly describe a prohibition. Splitting it at
        # a comma can also leave just the negative clause about e.g. IoC.
        reference_match = unit.rstrip('.!?') in reference_units or any(
            contains_phrase(unit, ref.rstrip('.!?')) for ref in references if ref
        )
        contextual = [alias for subject, alias in aliases if contains_phrase(unit, subject)]
        for anchor in [*anchors, *contextual]:
            anchor=normalize(anchor).rstrip('.!?')
            if not anchor: continue
            match=re.search(r'(?<!\w)'+re.escape(anchor)+r'(?!\w)',unit)
            if match is None: continue
            prefix = ' '.join(unit[:match.start()].split()[-8:])
            if not expects_negation and not reference_match and _has_negation(prefix):
                if anchor not in shared_hints:
                    negated.append(raw)
                continue
            # A list or a question mentioning a term is not affirmative evidence.
            if '?' in raw or len(unit.split()) < 3 or unit.rstrip('.!?') == anchor: continue
            if anchor not in shared_hints:
                mentions.append(raw)
            if len(unit.split()) < 4 or not (_ASSERTION.search(unit) or anchor in contextual): continue
            affirmative.append(raw)
    return {'affirmative':bool(affirmative),'negated':bool(negated),
            'mentions':list(dict.fromkeys(mentions)), 'evidence':list(dict.fromkeys(affirmative))[:3]}

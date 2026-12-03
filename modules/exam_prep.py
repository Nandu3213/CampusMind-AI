import re


EXAM_PREP_ACTIONS = (
    {
        "label": "Important exam questions",
        "key": "exam_questions",
        "icon": ":material/quiz:",
        "query": (
            "Generate important short-answer and long-answer exam questions "
            "topic-wise from my uploaded documents."
        ),
    },
    {
        "label": "Revision checklist",
        "key": "exam_revision_checklist",
        "icon": ":material/checklist:",
        "query": "Create a numbered exam revision checklist from my uploaded documents.",
    },
    {
        "label": "Key concepts",
        "key": "exam_key_concepts",
        "icon": ":material/lightbulb:",
        "query": (
            "List the key concepts I should study for an exam from my documents "
            "and briefly explain each."
        ),
    },
    {
        "label": "Topic-wise preparation",
        "key": "exam_topic_wise",
        "icon": ":material/menu_book:",
        "query": (
            "Prepare each topic from my uploaded documents with revision points, "
            "short-answer questions, and long-answer questions."
        ),
    },
)

_GENERIC_SUBJECT_TERMS = {
    "a",
    "about",
    "all",
    "and",
    "an",
    "answer",
    "answers",
    "based",
    "briefly",
    "by",
    "checklist",
    "concept",
    "concepts",
    "create",
    "document",
    "documents",
    "every",
    "explain",
    "for",
    "each",
    "exam",
    "give",
    "from",
    "generate",
    "important",
    "include",
    "in",
    "i",
    "key",
    "list",
    "long",
    "main",
    "make",
    "me",
    "my",
    "numbered",
    "notes",
    "of",
    "on",
    "pdf",
    "pdfs",
    "points",
    "prepare",
    "preparation",
    "prep",
    "question",
    "questions",
    "revision",
    "revise",
    "short",
    "should",
    "study",
    "the",
    "their",
    "these",
    "this",
    "topic",
    "topics",
    "uploaded",
    "using",
    "what",
    "wise",
    "with",
    "your",
}

_EXAM_TERM_CORRECTIONS = {
    "imporant": "important",
    "impt": "important",
    "qestion": "question",
    "qestions": "questions",
    "quesiton": "question",
    "quesions": "questions",
    "questoin": "question",
    "questons": "questions",
    "qution": "question",
    "qutions": "questions",
}


def _normalized_words(query: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", query.casefold())).strip()


def normalize_exam_query(query: str) -> str:
    """Correct a small allowlist of exam-intent typos without altering topic words."""
    normalized = re.sub(
        r"\b[\w'-]+\b",
        lambda match: _EXAM_TERM_CORRECTIONS.get(
            match.group(0).casefold(),
            match.group(0),
        ),
        query,
        flags=re.IGNORECASE,
    )
    intent_words = _normalized_words(normalized)
    if any(
        phrase in intent_words
        for phrase in ("question", "questions", "key topic", "important topic")
    ):
        normalized = re.sub(r"\bimp\b", "important", normalized, flags=re.IGNORECASE)
    return normalized


def get_exam_intents(query: str, exam_mode: bool = False) -> tuple[str, ...]:
    """Return the exam-preparation tasks explicitly requested by the user."""
    normalized = _normalized_words(normalize_exam_query(query))
    if not normalized:
        return ()

    intents = []
    if any(
        phrase in normalized
        for phrase in (
            "exam question",
            "important question",
            "short answer",
            "long answer",
            "question bank",
            "give question",
            "make question",
            "prepare question",
            "generate question",
            "create question",
            "list question",
        )
    ):
        intents.append("important_questions")

    if any(
        phrase in normalized
        for phrase in ("revision note", "revise note", "revision notes")
    ):
        intents.append("revision_notes")
    elif any(phrase in normalized for phrase in ("revision", "revise", "checklist")):
        intents.append("revision_checklist")

    if any(
        phrase in normalized
        for phrase in (
            "key concept",
            "important concept",
            "exam key point",
            "concepts to study",
        )
    ):
        intents.append("key_concepts")

    if any(
        phrase in normalized
        for phrase in ("key topic", "important topic", "topics to study", "topics for exam")
    ):
        intents.append("key_topics")

    if any(
        phrase in normalized
        for phrase in ("topic wise", "by topic", "each topic", "every topic")
    ):
        intents.append("topic_wise")

    if not intents and any(
        phrase in normalized
        for phrase in ("exam prep", "exam preparation", "study for an exam", "exam study")
    ):
        intents.append("exam_overview")
    elif not intents and exam_mode:
        intents.append("exam_overview")

    return tuple(intents)


def is_exam_prep_query(query: str, exam_mode: bool = False) -> bool:
    return bool(get_exam_intents(query, exam_mode=exam_mode))


def has_explicit_exam_topic(query: str, exam_mode: bool = False) -> bool:
    """Distinguish a named subject query from a request covering all uploaded notes."""
    if not is_exam_prep_query(query, exam_mode=exam_mode):
        return False

    words = _normalized_words(normalize_exam_query(query)).split()
    return any(
        len(word) > 2 and word not in _GENERIC_SUBJECT_TERMS
        for word in words
    )


def is_document_wide_exam_request(query: str, exam_mode: bool = False) -> bool:
    return is_exam_prep_query(query, exam_mode=exam_mode) and not has_explicit_exam_topic(
        query,
        exam_mode=exam_mode,
    )


def build_exam_retrieval_queries(
    query: str,
    exam_mode: bool = False,
) -> list[str]:
    """Expand an exam query without dropping its user-specified subject."""
    base_query = normalize_exam_query(query).strip().rstrip(".!?")
    if not base_query or not is_exam_prep_query(base_query, exam_mode=exam_mode):
        return [base_query] if base_query else []

    variants = [base_query]
    suffixes = [
        "key concepts, terms, definitions, and principles",
        "main topics, methods, processes, and examples",
        "comparisons, practical applications, benefits, and limitations",
    ]
    for suffix in suffixes:
        expanded = f"{base_query} {suffix}"
        if expanded not in variants:
            variants.append(expanded)
    return variants


def build_exam_task_instructions(query: str, exam_mode: bool = False) -> str:
    """Build grounded, task-specific formatting instructions for exam requests."""
    intents = get_exam_intents(query, exam_mode=exam_mode)
    if not intents:
        return ""

    instructions = [
        "These exam-preparation instructions supersede the default answer format.",
        "Use only facts supported by the supplied document context. Do not invent topics, questions, answers, or examples.",
        "Cite each supported topic or item with its exact [Source: filename.pdf, Page X] reference.",
        "If a requested topic or detail is absent, name what is missing and do not fill the gap with outside knowledge.",
    ]

    if "important_questions" in intents:
        instructions.extend(
            [
                "Create important questions grouped under the document-supported topic headings.",
                "Separate short-answer questions from long-answer questions.",
                "Only include question forms that can be grounded in the supplied text; do not imply that these are guaranteed exam questions.",
            ]
        )

    if "revision_checklist" in intents:
        instructions.append(
            "Create a numbered revision checklist, ordered from core ideas to supporting details, and cite each item."
        )

    if "revision_notes" in intents:
        instructions.append(
            "Create concise revision notes grouped by topic, using numbered key ideas and supporting details with citations."
        )

    if "key_concepts" in intents:
        instructions.append(
            "List the key concepts with a brief, simple explanation for each and cite the supporting pages."
        )

    if "key_topics" in intents:
        instructions.append(
            "Identify the main topics supported by the context and briefly explain each with source and page citations."
        )

    if "topic_wise" in intents:
        instructions.append(
            "Organize the response by topic. For each supported topic, include concise revision points and relevant short- and long-answer questions when the text supports them."
        )

    if "exam_overview" in intents:
        instructions.append(
            "Identify the main topics in the supplied material and provide concise revision points and document-supported questions for each."
        )

    return "\n".join(f"- {instruction}" for instruction in instructions)


def insufficient_information_message(query: str, exam_mode: bool = False) -> str:
    if is_exam_prep_query(query, exam_mode=exam_mode):
        return (
            "I don't have enough information in the uploaded documents to build this "
            "exam-preparation response. The requested topic or supporting details "
            "were not found in the retrieved text. Try a topic covered by your PDFs "
            "or upload more relevant material."
        )
    return (
        "I don't have enough information in the uploaded documents "
        "to answer this question."
    )

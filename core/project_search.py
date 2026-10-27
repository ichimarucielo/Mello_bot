"""Local, dependency-free search across the automation catalog."""

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

from core.models import Manifest


_STOP_WORDS = {
    "a", "ao", "aos", "as", "com", "como", "da", "das", "de", "do", "dos",
    "e", "em", "entre", "eu", "fazer", "gostaria", "me", "na", "nas", "no",
    "nos", "o", "os", "para", "por", "preciso", "que", "quero", "se", "um",
    "uma", "usar", "dois", "duas", "arquivo", "arquivos", "documento",
    "documentos", "relatorio", "relatorios", "dados", "processo", "projeto",
    "projetos", "automacao", "automacoes",
}

_SYNONYM_GROUPS = (
    (
        "conciliacao",
        "conciliar",
        "conciliacoes",
        "comparar",
        "comparacao",
        "cruzar",
        "reconciliar",
        "divergencia",
        "divergencias",
    ),
    ("excel", "xlsx", "planilha", "planilhas", "workbook"),
    ("faturamento", "billing", "fatura", "faturas"),
    ("nota_fiscal", "nf", "nfe", "nota", "notas", "fiscal", "prefeitura"),
    (
        "validacao",
        "validar",
        "checagem",
        "check",
        "verificacao",
    ),
)

_CANONICAL_TERM = {
    alias: canonical
    for group in _SYNONYM_GROUPS
    for canonical, *aliases in [group]
    for alias in (canonical, *aliases)
}

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class ProjectSearchResult:
    project: Manifest
    score: float
    matched_terms: list[str]


def _normalize_token(token: str) -> str:
    normalized = unicodedata.normalize("NFKD", token.casefold())
    return "".join(char for char in normalized if not unicodedata.combining(char))


def _terms(text: str) -> list[str]:
    return [
        _CANONICAL_TERM.get(token, token)
        for token in _raw_terms(text)
    ]


def _raw_terms(text: str) -> list[str]:
    normalized_text = _normalize_token(text)
    tokens = _TOKEN_PATTERN.findall(normalized_text)
    return [
        token
        for token in tokens
        if token not in _STOP_WORDS and len(token) > 1
    ]


def _project_text(project: Manifest) -> str:
    fields = [
        project.id,
        project.name,
        project.category,
        project.description,
        *project.tags,
        *project.outputs,
    ]
    for required_file in project.required_files:
        fields.extend(
            [
                required_file.id,
                required_file.display_name,
                *required_file.accepted_extensions,
                *required_file.required_columns,
                *required_file.critical_columns,
            ]
        )
    for step in project.steps:
        fields.extend(
            [step.operation, step.description, step.source or "", step.target or ""]
        )
    if project.pipeline:
        for operation in project.pipeline.operations:
            fields.extend(
                [
                    operation.operation,
                    operation.description,
                    operation.source or "",
                    operation.target or "",
                ]
            )
    return " ".join(fields)


def search_projects(
    query: str,
    projects: list[Manifest],
    *,
    limit: int = 5,
) -> list[ProjectSearchResult]:
    """Rank catalog entries with BM25 and a small Portuguese domain synonym map."""
    raw_query_terms = list(dict.fromkeys(_raw_terms(query)))
    query_terms = list(dict.fromkeys(_terms(query)))
    if not query_terms or not projects or limit < 1:
        return []

    documents = [_terms(_project_text(project)) for project in projects]
    document_frequencies = Counter(
        term
        for document in documents
        for term in set(document)
    )
    average_length = sum(map(len, documents)) / len(documents) or 1
    query_tokens = set(query_terms)
    results: list[ProjectSearchResult] = []

    for project, document in zip(projects, documents):
        frequencies = Counter(document)
        score = 0.0
        for term in query_terms:
            term_frequency = frequencies[term]
            if not term_frequency:
                continue
            doc_frequency = document_frequencies[term]
            inverse_frequency = math.log(
                1 + (len(documents) - doc_frequency + 0.5) / (doc_frequency + 0.5)
            )
            length_normalizer = 1.5 * (
                1 - 0.75 + 0.75 * len(document) / average_length
            )
            score += inverse_frequency * (
                term_frequency * 2.5 / (term_frequency + length_normalizer)
            )
        if score <= 0:
            continue

        matched_canonical_terms = query_tokens.intersection(frequencies)
        matched_terms = [
            term
            for term in raw_query_terms
            if _CANONICAL_TERM.get(term, term) in matched_canonical_terms
        ]
        results.append(
            ProjectSearchResult(
                project=project,
                score=score,
                matched_terms=matched_terms,
            )
        )

    return sorted(results, key=lambda result: result.score, reverse=True)[:limit]

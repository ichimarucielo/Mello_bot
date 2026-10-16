"""Shared parsing rules for explicit keys in natural-language requests."""
import re
import unicodedata


OPERATION_PREFIXES = (
    "remover", "remova", "validar", "valide", "exportar", "exporte",
    "gerar", "gere", "criar", "calcular", "agrupar", "filtrar", "ordenar", "deduplicar",
)


def normalize_text(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value.lower())
                   if not unicodedata.combining(c))


def is_operation_clause(value):
    normalized = normalize_text(value).strip()
    return any(normalized == prefix or normalized.startswith(prefix + " ")
               for prefix in OPERATION_PREFIXES)


def explicit_keys(prompt, known_keys=()):
    """None means no explicit key clause; [] means an unusable clause."""
    match = re.search(
        r"(?:usando\s+|(?:por|pelo|pela)\s+(?:chaves?(?: principal)?(?: de)?\s+)?|"
        r"chaves?(?: principal)?(?: de)?\s+)(.+?)"
        r"(?=\s+e\s+(?:gerar|criar|produzir|exportar|identificar|entregar|validar|remover)\b|[.;\n]|$)",
        prompt, re.IGNORECASE,
    )
    if not match:
        return None
    phrase = re.sub(r"^chaves?(?: principal)?(?: de)?\s+", "",
                    match.group(1).strip(" ,:;"), flags=re.IGNORECASE)
    normalized = normalize_text(phrase)
    matched = [key for key in known_keys if key and normalize_text(key) in normalized
               and not is_operation_clause(key)]
    if matched:
        return sorted(dict.fromkeys(matched), key=lambda key: normalized.find(normalize_text(key)))
    keys = []
    for item in re.split(r"\s*(?:,|\be\b)\s*", phrase, flags=re.IGNORECASE):
        candidate = item.strip(" .,:;")
        if is_operation_clause(candidate):
            break
        if candidate:
            keys.append(candidate)
    return keys

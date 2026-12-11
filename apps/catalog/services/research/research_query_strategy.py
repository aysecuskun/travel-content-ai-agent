"""Build diversified search queries for destination research."""

def build_research_queries(
    subject_name,
    city=None,
    country=None,
    alternative_names=None,
):
    """Return deduplicated broad, official and academic search queries."""
    subject = (subject_name or "").strip()
    if not subject:
        raise ValueError("Araştırma konusu boş olamaz.")

    names = []
    for value in [subject, *(alternative_names or [])]:
        if isinstance(value, str) and value.strip():
            normalized = value.strip()
            if normalized.casefold() not in {item.casefold() for item in names}:
                names.append(normalized)

    topic = " OR ".join(f'"{name}"' for name in names)
    context = " ".join(
        value.strip()
        for value in (city, country)
        if isinstance(value, str) and value.strip()
    )
    suffix = f" {context}" if context else ""

    return [
        f"{topic}{suffix}",
        f'{topic} (site:gov.tr OR site:bel.tr OR site:ibb.istanbul OR site:muze.gov.tr){suffix}',
        f'{topic} (site:edu.tr OR site:ac.tr OR site:edu){suffix}',
    ]

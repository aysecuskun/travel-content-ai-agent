
"""Deterministic quality assessment engine.

Evaluates persisted Research and Content Agent outputs.
Does not regenerate content, recalculate source reliability or authorize
publication. The Orchestrator owns routing and retry decisions.
"""

import uuid
import re
import unicodedata

from apps.catalog.contracts.quality.quality_assessment import (
    QUALITY_AGENT_NAME,
    QUALITY_AGENT_VERSION,
    QUALITY_POLICY_VERSION,
    QualityAssessment,
    QualityCheck,
    QualityFeedback,
    QualityFinding,
)


ENGINE_VERSION = "0.1.0"

CONTENT_FIELDS = (
    "story",
    "legends",
    "why_visit",
    "visitor_tips",
)

INSUFFICIENT_EVIDENCE_PHRASES = (
    "yeterli doğrulanmış bilgi bulunmamaktadır",
    "yeterli doğrulanmış bilgiye ulaşılamamıştır",
    "yeterli doğrulanmış bilgiye rastlanmamıştır",
    "yeterli doğrulanmış bilgi mevcut değildir",
    "yeterli doğrulanabilir bilgi bulunmamaktadır",
    "yeterli güvenilir bilgi bulunmamaktadır",
    "kaynaklarda yeterli bilgi bulunmamaktadır",
    "mevcut kaynaklar bu bilgiyi doğrulamamaktadır",
    "mevcut kaynaklar bu iddiayı doğrulamamaktadır",
    "doğrulanabilir bilgi bulunmamaktadır",
    "verilen kaynaklarda yeterli doğrulanmış bilgi bulunmamaktadır",
    "ziyaretçilere yönelik öneriler konusunda yeterli doğrulanmış bilgi bulunmamaktadır",
)


class QualityAssessmentEngineError(Exception):
    """Raised when deterministic quality assessment cannot be completed."""


def _normalize_text(value):
    if not isinstance(value, str):
        return ""

    value = unicodedata.normalize("NFKC", value).casefold()
    return re.sub(r"\s+", " ", value).strip()


def _normalize_url(value):
    if not isinstance(value, str):
        return ""

    return value.strip().rstrip("/").casefold()


def _has_insufficient_evidence_statement(value):
    normalized = _normalize_text(value)

    return any(
        _normalize_text(phrase) in normalized
        for phrase in INSUFFICIENT_EVIDENCE_PHRASES
    )


def _get_sources(discovery_run):
    try:
        return list(discovery_run.source_results.all())
    except (AttributeError, TypeError) as exc:
        raise QualityAssessmentEngineError(
            "DiscoveryRun kaynak kayıtları okunamadı."
        ) from exc


def _add_check(
    checks,
    *,
    check_name,
    category,
    status,
    reason,
    evidence_refs=None,
):
    checks.append(
        QualityCheck(
            check_name=check_name,
            category=category,
            status=status,
            evaluator="DETERMINISTIC",
            reason=reason,
            evidence_refs=evidence_refs or [],
            confidence=1.0,
        )
    )


def _add_finding(
    findings,
    *,
    finding_code,
    category,
    severity,
    description,
    affected_agent,
    evidence_refs=None,
):
    findings.append(
        QualityFinding(
            finding_code=finding_code,
            category=category,
            severity=severity,
            description=description,
            affected_agent=affected_agent,
            evidence_refs=evidence_refs or [],
        )
    )


def _evaluate_content_section(
    *,
    field_name,
    content_draft,
    citations,
    source_map,
    checks,
    findings,
):
    """Validate one section using the existing Content Agent citation schema."""

    content_ref = f"content_draft:{content_draft.pk}:{field_name}"
    section_text = getattr(content_draft, field_name, None)

    if not isinstance(section_text, str) or len(section_text.strip()) < 50:
        _add_check(
            checks,
            check_name=f"{field_name}_completeness",
            category="CONTENT",
            status="FAIL",
            reason="İçerik bölümü boş veya 50 karakterden kısa.",
            evidence_refs=[content_ref],
        )
        _add_finding(
            findings,
            finding_code=f"CONTENT_SECTION_INCOMPLETE_{field_name.upper()}",
            category="CONTENT",
            severity="HIGH",
            description=(
                f"'{field_name}' bölümü eksik veya yeterli uzunlukta değil."
            ),
            affected_agent="content_agent",
            evidence_refs=[content_ref],
        )
        return set()

    if not isinstance(citations, list):
        _add_check(
            checks,
            check_name=f"{field_name}_citation_structure",
            category="CONTENT",
            status="FAIL",
            reason="Kaynak referansları liste formatında değil.",
            evidence_refs=[content_ref],
        )
        _add_finding(
            findings,
            finding_code=f"CONTENT_CITATION_STRUCTURE_INVALID_{field_name.upper()}",
            category="CONTENT",
            severity="HIGH",
            description=(
                f"'{field_name}' bölümünün kaynak referansları geçersiz."
            ),
            affected_agent="content_agent",
            evidence_refs=[content_ref],
        )
        return set()

    if not citations:
        if _has_insufficient_evidence_statement(section_text):
            _add_check(
                checks,
                check_name=f"{field_name}_evidence",
                category="CONTENT",
                status="UNKNOWN",
                reason=(
                    "Bölüm kanıt yetersizliğini açıkça belirtiyor; "
                    "kaynak referansı bulunmuyor."
                ),
                evidence_refs=[content_ref],
            )
            _add_finding(
                findings,
                finding_code=f"CONTENT_EVIDENCE_GAP_{field_name.upper()}",
                category="CONTENT",
                severity="MEDIUM",
                description=(
                    f"'{field_name}' bölümü için yeterli doğrulanmış "
                    "kaynak kanıtı bulunmuyor."
                ),
                affected_agent="research_agent",
                evidence_refs=[content_ref],
            )
        else:
            _add_check(
                checks,
                check_name=f"{field_name}_evidence",
                category="CONTENT",
                status="FAIL",
                reason=(
                    "Bölüm kaynak içermiyor ve kanıt yetersizliğini "
                    "açıkça belirtmiyor."
                ),
                evidence_refs=[content_ref],
            )
            _add_finding(
                findings,
                finding_code=f"CONTENT_UNSUPPORTED_SECTION_{field_name.upper()}",
                category="CONTENT",
                severity="HIGH",
                description=(
                    f"'{field_name}' bölümünde kaynak referansı "
                    "veya açık kanıt yetersizliği açıklaması bulunmuyor."
                ),
                affected_agent="content_agent",
                evidence_refs=[content_ref],
            )

        return set()

    used_source_urls = set()
    invalid_references = []

    for index, citation in enumerate(citations):
        citation_ref = f"{content_ref}:citation:{index}"

        if not isinstance(citation, dict):
            invalid_references.append(citation_ref)
            continue

        source_id = citation.get("source_result_id")
        quote = citation.get("evidence_quote")

        if (
            not isinstance(source_id, int)
            or isinstance(source_id, bool)
            or source_id <= 0
            or not isinstance(quote, str)
            or len(quote.strip()) < 20
        ):
            invalid_references.append(citation_ref)
            continue

        source = source_map.get(source_id)

        if source is None or source.status != "processed":
            invalid_references.append(citation_ref)
            continue

        normalized_quote = _normalize_text(quote)
        normalized_source_content = _normalize_text(source.content)

        if not normalized_quote or normalized_quote not in normalized_source_content:
            invalid_references.append(citation_ref)
            continue

        normalized_url = _normalize_url(source.source_url)
        if normalized_url:
            used_source_urls.add(normalized_url)

    if invalid_references:
        _add_check(
            checks,
            check_name=f"{field_name}_citation_integrity",
            category="CONTENT",
            status="FAIL",
            reason=(
                "Bir veya daha fazla kaynak kimliği geçersiz, aynı "
                "keşif çalışmasına ait değil veya alıntı kaynak metninde "
                "bulunamıyor."
            ),
            evidence_refs=invalid_references,
        )
        _add_finding(
            findings,
            finding_code=f"CONTENT_CITATION_INTEGRITY_{field_name.upper()}",
            category="CONTENT",
            severity="HIGH",
            description=(
                f"'{field_name}' bölümünde geçersiz kaynak kimliği "
                "veya kaynak metniyle eşleşmeyen alıntı bulundu."
            ),
            affected_agent="content_agent",
            evidence_refs=invalid_references,
        )
    else:
        _add_check(
            checks,
            check_name=f"{field_name}_citation_integrity",
            category="CONTENT",
            status="PASS",
            reason=(
                "Kaynak kimlikleri aynı keşif çalışmasındaki kayıtlarla "
                "eşleşiyor ve alıntılar kaynak metinlerinde bulunuyor."
            ),
            evidence_refs=[content_ref],
        )

    return used_source_urls


def assess_destination_content(
    discovery_run,
    content_draft,
    *,
    workflow_id=None,
    iteration=0,
):
    """Assess one persisted destination content draft."""

    if discovery_run is None or content_draft is None:
        raise QualityAssessmentEngineError(
            "DiscoveryRun ve ContentDraft zorunludur."
        )

    if getattr(discovery_run, "pk", None) is None:
        raise QualityAssessmentEngineError(
            "DiscoveryRun veritabanına kaydedilmiş olmalıdır."
        )

    if getattr(content_draft, "pk", None) is None:
        raise QualityAssessmentEngineError(
            "ContentDraft veritabanına kaydedilmiş olmalıdır."
        )

    if getattr(content_draft, "discovery_run_id", None) != discovery_run.pk:
        raise QualityAssessmentEngineError(
            "ContentDraft ile DiscoveryRun eşleşmiyor."
        )

    if (
        not isinstance(iteration, int)
        or isinstance(iteration, bool)
        or iteration < 0
    ):
        raise QualityAssessmentEngineError(
            "iteration sıfır veya daha büyük bir tam sayı olmalıdır."
        )

    sources = _get_sources(discovery_run)
    source_map = {
        source.pk: source
        for source in sources
    }

    checks = []
    findings = []

    processed_sources = [
        source for source in sources
        if source.status == "processed"
    ]

    _add_check(
        checks,
        check_name="research_processed_sources",
        category="RESEARCH",
        status="PASS" if processed_sources else "FAIL",
        reason=(
            f"{len(processed_sources)} işlenmiş kaynak bulundu."
            if processed_sources
            else "Keşif çalışmasında işlenmiş kaynak bulunamadı."
        ),
        evidence_refs=[
            f"discovery_source:{source.pk}"
            for source in processed_sources
        ],
    )

    if not processed_sources:
        _add_finding(
            findings,
            finding_code="RESEARCH_NO_PROCESSED_SOURCES",
            category="RESEARCH",
            severity="HIGH",
            description=(
                "Keşif çalışmasında kalite değerlendirmesinde "
                "kullanılabilecek işlenmiş kaynak bulunamadı."
            ),
            affected_agent="research_agent",
            evidence_refs=[f"discovery_run:{discovery_run.pk}"],
        )

    if content_draft.status != "pending_review":
        _add_check(
            checks,
            check_name="content_review_status",
            category="WORKFLOW",
            status="FAIL",
            reason="İçerik taslağının durumu pending_review değil.",
            evidence_refs=[f"content_draft:{content_draft.pk}"],
        )
        _add_finding(
            findings,
            finding_code="CONTENT_INVALID_REVIEW_STATUS",
            category="WORKFLOW",
            severity="HIGH",
            description=(
                "Kalite değerlendirmesine giren içerik taslağı "
                "insan incelemesi bekleyen durumda değil."
            ),
            affected_agent="content_agent",
            evidence_refs=[f"content_draft:{content_draft.pk}"],
        )
    else:
        _add_check(
            checks,
            check_name="content_review_status",
            category="WORKFLOW",
            status="PASS",
            reason="İçerik taslağı insan incelemesi bekliyor.",
            evidence_refs=[f"content_draft:{content_draft.pk}"],
        )

    source_references = content_draft.source_references

    if not isinstance(source_references, dict):
        raise QualityAssessmentEngineError(
            "ContentDraft source_references alanı geçerli bir nesne değil."
        )

    all_used_source_urls = set()

    for field_name in CONTENT_FIELDS:
        citations = source_references.get(field_name, [])

        used_urls = _evaluate_content_section(
            field_name=field_name,
            content_draft=content_draft,
            citations=citations,
            source_map=source_map,
            checks=checks,
            findings=findings,
        )
        all_used_source_urls.update(used_urls)

    if len(all_used_source_urls) >= 2:
        _add_check(
            checks,
            check_name="research_source_diversity",
            category="RESEARCH",
            status="PASS",
            reason=(
                "İçerik en az iki farklı kaynak URL'sine referans veriyor."
            ),
            evidence_refs=[
                f"source_url:{url}"
                for url in sorted(all_used_source_urls)
            ],
        )
    else:
        _add_check(
            checks,
            check_name="research_source_diversity",
            category="RESEARCH",
            status="UNKNOWN",
            reason=(
                "İçerikte iki farklı kaynak URL'si doğrulanamadı."
            ),
            evidence_refs=[f"content_draft:{content_draft.pk}"],
        )
        _add_finding(
            findings,
            finding_code="RESEARCH_INSUFFICIENT_SOURCE_DIVERSITY",
            category="RESEARCH",
            severity="MEDIUM",
            description=(
                "İçeriğin kaynak çeşitliliği yeterince doğrulanamadı. "
                "Araştırma kapsamının insan tarafından incelenmesi gerekiyor."
            ),
            affected_agent="research_agent",
            evidence_refs=[f"content_draft:{content_draft.pk}"],
        )

    high_findings = [
        finding for finding in findings
        if finding.severity in {"HIGH", "CRITICAL"}
    ]

    if high_findings:
        decision = "REWORK"
        risk_level = "HIGH"

        feedback = [
            QualityFeedback(
                target_agent=(
                    finding.affected_agent
                    if finding.affected_agent in {
                        "research_agent",
                        "content_agent",
                    }
                    else "content_agent"
                ),
                instruction=(
                    "İlgili kalite bulgusunu gider ve güncel çıktıyı "
                    "yeniden üret. Kaynak kayıtlarını ve alıntıların "
                    "orijinal metinlerle eşleşmesini kontrol et."
                ),
                reason=finding.description,
                related_finding_codes=[finding.finding_code],
                priority="HIGH",
            )
            for finding in high_findings
        ]
    elif findings:
        decision = "REVIEW"
        risk_level = "MEDIUM"
        feedback = []
    else:
        decision = "PASS"
        risk_level = "LOW"
        feedback = []

    return QualityAssessment(
        assessment_id=f"quality-{uuid.uuid4().hex}",
        workflow_id=(
            str(workflow_id)
            if workflow_id is not None
            else f"discovery-run-{discovery_run.pk}"
        ),
        subject_type="DESTINATION_CONTENT",
        subject_id=str(content_draft.pk),
        iteration=iteration,
        decision=decision,
        risk_level=risk_level,
        checks=checks,
        findings=findings,
        feedback=feedback,
        review_required=True,
        publication_allowed=False,
        agent_name=QUALITY_AGENT_NAME,
        agent_version=QUALITY_AGENT_VERSION,
        policy_version=QUALITY_POLICY_VERSION,
    )

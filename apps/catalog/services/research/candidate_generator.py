
import json
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Protocol
from urllib.parse import urlparse

from pydantic import ValidationError

from apps.catalog.models import (
    DiscoveryEvidence,
    DiscoverySourceResult,
)
from apps.catalog.services.candidate_validator import DiscoveryCandidate
from apps.catalog.services.research.source_evaluator import is_candidate_source_eligible


class LLMClient(Protocol):
    """LLM sağlayıcı adaptörünün uygulaması gereken arayüz."""

    def generate_json(self, system_prompt, user_prompt):
        ...


class CandidateGenerationError(Exception):
    """Aday üretimi sırasında oluşan hatalar."""


@dataclass
class CandidateGenerationResult:
    """Aday üretme işleminin sonucu."""

    candidates: list = field(default_factory=list)
    skipped_sources: int = 0
    rejected_candidates: int = 0
    errors: list = field(default_factory=list)


SYSTEM_PROMPT = """
Sen Türkiye destinasyonları hakkında araştırma yapan
bir seyahat içerik araştırma asistanısın.

Görevin, verilen kaynak metinlerinden doğrulanabilir
destinasyon adayları ve bu adayları destekleyen kanıtlar çıkarmaktır.

Kanıtın desteklediği kriter şu değerlerden biri olmalıdır:
- popularity
- content_value
- product_value

Kanıt türü şu değerlerden biri olmalıdır:
- popularity
- rating
- review_count
- tourism_value
- content_value
- general

Kurallar:

1. Yalnızca verilen kaynaklarda bulunan bilgileri kullan.
2. Kaynakta bulunmayan bilgileri tahmin etme.
3. Koordinatları kaynakta açıkça bulunmuyorsa null bırak.
4. İlçe bilgisi kaynakta yoksa null bırak.
5. Alternatif isimleri yalnızca kaynak tarafından destekleniyorsa ekle.
6. Aynı destinasyonu birden fazla aday olarak üretme.
7. Her adayın en az bir kaynak kanıtı bulunmalıdır.
8. evidence_text alanında kaynaktan alınmış gerçek bir metin parçası kullan.
9. Kanıtın hangi kriteri desteklediğini belirt.
10. criterion_score değerini 0-100 arasında üret.
11. evidence_confidence değerini 0-1 arasında belirt.
12. Kaynak güvenilirliği puanı üretme. Bu değer ayrı bir
    kaynak değerlendirme süreci tarafından belirlenir.
13. Kaynakta olmayan hikâye, efsane, tarih veya ziyaretçi
    bilgisi uydurma.
14. Bir kaynak destinasyonu desteklemiyorsa o kaynağı kullanma.
15. source_url değerini yalnızca verilen kaynak URL'lerinden seç.

Yalnızca geçerli JSON döndür.
Markdown veya açıklama ekleme.
"""


def _parse_response(response):
    """LLM yanıtını JSON nesnesine dönüştürür."""

    if isinstance(response, dict):
        return response

    if isinstance(response, str):
        try:
            parsed = json.loads(response)
        except json.JSONDecodeError as exc:
            raise CandidateGenerationError(
                "LLM yanıtı geçerli JSON formatında değil."
            ) from exc

        if isinstance(parsed, dict):
            return parsed

    raise CandidateGenerationError(
        "LLM beklenen JSON nesnesini döndürmedi."
    )


def _prepare_source_data(sources):
    """LLM'e gönderilecek kaynak verilerini hazırlar."""

    source_data = []
    source_map = {}

    for source in sources:
        if not isinstance(source, DiscoverySourceResult):
            continue

        if not is_candidate_source_eligible(source):
            continue

        source_data.append({
            "url": source.source_url,
            "title": source.source_title,
            "content": source.content[:12000],
            "source_type": source.source_type,
            "reliability_score": (
                str(source.reliability_score)
                if source.reliability_score is not None
                else None
            ),
        })

        source_map[source.source_url] = source

    return source_data, source_map


def _build_user_prompt(
    subject,
    country,
    city,
    item_type,
    sources,
):
    """Araştırma isteğini ve kaynakları prompt'a dönüştürür."""

    return json.dumps(
        {
            "research_subject": subject,
            "country": country,
            "city": city,
            "item_type": item_type,
            "sources": sources,
            "required_output": {
                "candidates": [
                    {
                        "candidate": {
                            "name": "Destinasyon adı",
                            "alternative_names": [],
                            "item_type": item_type,
                            "country": country,
                            "city": city,
                            "district": None,
                            "latitude": None,
                            "longitude": None,
                            "discovery_summary": (
                                "Kaynaklarla desteklenen kısa açıklama."
                            ),
                        },
                        "evidences": [
                            {
                                "source_url": (
                                    "Verilen kaynaklardan birinin URL değeri"
                                ),
                                "evidence_type": "tourism_value",
                                "supports_criterion": "content_value",
                                "evidence_text": (
                                    "Kaynak metninden gerçek alıntı."
                                ),
                                "criterion_score": 80,
                                "evidence_confidence": 0.90,
                            }
                        ],
                    }
                ]
            },
        },
        ensure_ascii=False,
    )


def map_evidence_source_type(source):
    """Ham kaynak türünü DiscoveryEvidence seçeneklerine dönüştürür."""

    source_type = source.source_type
    domain = urlparse(source.source_url).hostname or ""
    domain = domain.lower().removeprefix("www.")

    if source_type == DiscoverySourceResult.SourceType.OFFICIAL:
        return DiscoveryEvidence.SourceType.OFFICIAL

    if source_type == DiscoverySourceResult.SourceType.GOVERNMENT:
        return DiscoveryEvidence.SourceType.GOVERNMENT

    if source_type == DiscoverySourceResult.SourceType.ACADEMIC:
        return DiscoveryEvidence.SourceType.ACADEMIC

    if source_type == DiscoverySourceResult.SourceType.ENCYCLOPEDIA:
        return DiscoveryEvidence.SourceType.ENCYCLOPEDIA

    if source_type == DiscoverySourceResult.SourceType.NEWS:
        return DiscoveryEvidence.SourceType.NEWS

    if source_type == DiscoverySourceResult.SourceType.COMMERCIAL:
        review_domains = (
            "yelp.com",
            "tripadvisor.com",
            "foursquare.com",
        )

        if any(
            domain == item or domain.endswith(f".{item}")
            for item in review_domains
        ):
            return DiscoveryEvidence.SourceType.REVIEW_PLATFORM

        return DiscoveryEvidence.SourceType.TRAVEL_PLATFORM

    if source_type == DiscoverySourceResult.SourceType.USER_GENERATED:
        return DiscoveryEvidence.SourceType.SOCIAL_MEDIA

    return DiscoveryEvidence.SourceType.OTHER


def _validate_evidence(item, source):
    """LLM'in ürettiği kanıtı doğrular."""

    if not isinstance(item, dict):
        return None

    evidence_text = item.get("evidence_text")

    if not isinstance(evidence_text, str) or not evidence_text.strip():
        return None

    normalized_content = " ".join(source.content.casefold().split())
    normalized_evidence = " ".join(evidence_text.casefold().split())

    if normalized_evidence not in normalized_content:
        return None

    valid_criteria = {
        "popularity",
        "content_value",
        "product_value",
    }

    criterion = item.get("supports_criterion")

    if criterion not in valid_criteria:
        return None

    valid_evidence_types = {
        choice
        for choice, _ in DiscoveryEvidence.EvidenceType.choices
    }

    evidence_type = item.get("evidence_type")

    if evidence_type not in valid_evidence_types:
        return None

    try:
        confidence = Decimal(str(item.get("evidence_confidence")))
        criterion_score = Decimal(str(item.get("criterion_score")))
    except (InvalidOperation, TypeError, ValueError):
        return None

    if (
        not confidence.is_finite()
        or not Decimal("0") <= confidence <= Decimal("1")
    ):
        return None

    if (
        not criterion_score.is_finite()
        or not Decimal("0") <= criterion_score <= Decimal("100")
    ):
        return None

    reliability = source.reliability_score

    if reliability is None:
        reliability = Decimal("0.50")

    reliability = Decimal(str(reliability))

    if (
        not reliability.is_finite()
        or not Decimal("0") <= reliability <= Decimal("1")
    ):
        return None

    reliability = reliability.quantize(Decimal("0.01"))
    confidence = confidence.quantize(Decimal("0.01"))

    source_name = (
        source.source_title or source.source_url
    )[:200]

    return {
        "source_result_id": source.pk,
        "source_type": map_evidence_source_type(source),
        "source_name": source_name,
        "source_url": source.source_url,
        "source_title": source.source_title,
        "evidence_type": evidence_type,
        "supports_criterion": criterion,
        "evidence_text": evidence_text.strip(),
        "observed_data": {
            "criterion_score": float(criterion_score),
        },
        "reliability_score": reliability,
        "evidence_confidence": confidence,
        "collected_at": source.collected_at,
    }


def generate_candidates(
    llm_client,
    subject,
    country,
    city,
    item_type="destination",
    sources=None,
):
    """
    Kaynaklardan aday üretir ve doğrulanmış adayları döndürür.

    Veritabanına kayıt yapmaz. Kayıt işlemi Candidate Persister
    tarafından gerçekleştirilir.
    """

    sources = sources or []

    source_data, source_map = _prepare_source_data(sources)

    result = CandidateGenerationResult(
        skipped_sources=len(sources) - len(source_data)
    )

    if not source_data:
        result.errors.append(
            "Aday üretimi için kullanılabilir kaynak bulunamadı."
        )
        return result

    user_prompt = _build_user_prompt(
        subject=subject,
        country=country,
        city=city,
        item_type=item_type,
        sources=source_data,
    )

    try:
        response = llm_client.generate_json(
            SYSTEM_PROMPT,
            user_prompt,
        )
        parsed_response = _parse_response(response)

    except CandidateGenerationError:
        raise

    except Exception as exc:
        raise CandidateGenerationError(
            "LLM aday üretimi sırasında hata oluştu. "
            f"Neden: {type(exc).__name__}: {exc}"
        ) from exc

    raw_candidates = parsed_response.get("candidates")

    if not isinstance(raw_candidates, list):
        raise CandidateGenerationError(
            "LLM yanıtında candidates listesi bulunamadı."
        )

    seen_candidates = set()

    for index, raw_candidate in enumerate(raw_candidates):
        try:
            if not isinstance(raw_candidate, dict):
                raise ValueError(
                    "Aday verisi beklenen nesne formatında değil."
                )

            candidate_data = raw_candidate.get("candidate")
            raw_evidences = raw_candidate.get("evidences")

            if not isinstance(raw_evidences, list) or not raw_evidences:
                raise ValueError(
                    "Aday için en az bir kanıt gereklidir."
                )

            candidate = DiscoveryCandidate.model_validate(
                candidate_data
            )

            if candidate.item_type != item_type:
                raise ValueError(
                    "Aday türü araştırma türüyle eşleşmiyor."
                )

            normalized_name = candidate.name.casefold()

            if normalized_name in seen_candidates:
                raise ValueError(
                    "Aynı aday birden fazla kez üretildi."
                )

            validated_evidences = []

            for raw_evidence in raw_evidences:
                if not isinstance(raw_evidence, dict):
                    continue

                source_url = raw_evidence.get("source_url")
                source = source_map.get(source_url)

                if source is None:
                    continue

                evidence = _validate_evidence(
                    raw_evidence,
                    source,
                )

                if evidence is not None:
                    validated_evidences.append(evidence)

            if not validated_evidences:
                raise ValueError(
                    "Aday için doğrulanabilir kanıt bulunamadı."
                )

            seen_candidates.add(normalized_name)

            result.candidates.append({
                "candidate": candidate.model_dump(),
                "evidences": validated_evidences,
            })

        except (ValidationError, ValueError, TypeError) as exc:
            result.rejected_candidates += 1
            result.errors.append(
                f"Aday {index + 1}: {str(exc)}"
            )

    return result

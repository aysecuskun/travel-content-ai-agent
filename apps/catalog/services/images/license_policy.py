
"""Centralized, conservative image license policy evaluation."""

from dataclasses import dataclass
from enum import StrEnum


class LicenseDecision(StrEnum):
    """Possible outcomes of an automated license policy evaluation."""

    ACCEPT = "accept"
    REVIEW = "review"
    REJECT = "reject"


@dataclass(frozen=True)
class LicensePolicyResult:
    """Immutable result of evaluating an image license."""

    decision: LicenseDecision
    policy_code: str
    policy_version: str
    commercial_use_allowed: bool | None
    modification_allowed: bool | None
    attribution_required: bool | None
    reasons: tuple[str, ...]

    @property
    def is_eligible_for_approval(self):
        return self.decision == LicenseDecision.ACCEPT


POLICY_VERSION = "1.0.0"


# These rules represent known license terms, not proof that a particular
# image is actually distributed under that license.
LICENSE_RULES = {
    "CC0": {
        "commercial": True,
        "modification": True,
        "attribution": False,
    },
    "CC BY 2.0": {
        "commercial": True,
        "modification": True,
        "attribution": True,
    },
    "CC BY 2.5": {
        "commercial": True,
        "modification": True,
        "attribution": True,
    },
    "CC BY 3.0": {
        "commercial": True,
        "modification": True,
        "attribution": True,
    },
    "CC BY 4.0": {
        "commercial": True,
        "modification": True,
        "attribution": True,
    },
    "CC BY-SA 2.0": {
        "commercial": True,
        "modification": True,
        "attribution": True,
    },
    "CC BY-SA 2.5": {
        "commercial": True,
        "modification": True,
        "attribution": True,
    },
    "CC BY-SA 3.0": {
        "commercial": True,
        "modification": True,
        "attribution": True,
    },
    "CC BY-SA 4.0": {
        "commercial": True,
        "modification": True,
        "attribution": True,
    },
    "CC BY-ND 2.0": {
        "commercial": True,
        "modification": False,
        "attribution": True,
    },
    "CC BY-ND 3.0": {
        "commercial": True,
        "modification": False,
        "attribution": True,
    },
    "CC BY-ND 4.0": {
        "commercial": True,
        "modification": False,
        "attribution": True,
    },
    "CC BY-NC 2.0": {
        "commercial": False,
        "modification": True,
        "attribution": True,
    },
    "CC BY-NC 3.0": {
        "commercial": False,
        "modification": True,
        "attribution": True,
    },
    "CC BY-NC 4.0": {
        "commercial": False,
        "modification": True,
        "attribution": True,
    },
    "CC BY-NC-SA 2.0": {
        "commercial": False,
        "modification": True,
        "attribution": True,
    },
    "CC BY-NC-SA 3.0": {
        "commercial": False,
        "modification": True,
        "attribution": True,
    },
    "CC BY-NC-SA 4.0": {
        "commercial": False,
        "modification": True,
        "attribution": True,
    },
    "CC BY-NC-ND 2.0": {
        "commercial": False,
        "modification": False,
        "attribution": True,
    },
    "CC BY-NC-ND 3.0": {
        "commercial": False,
        "modification": False,
        "attribution": True,
    },
    "CC BY-NC-ND 4.0": {
        "commercial": False,
        "modification": False,
        "attribution": True,
    },
}


def normalize_license_code(value):
    """Normalize common Creative Commons license code variations."""
    if not value or not isinstance(value, str):
        return ""

    normalized = " ".join(value.strip().upper().split())

    normalized = normalized.replace(
        "CREATIVE COMMONS ATTRIBUTION-SHARE ALIKE",
        "CC BY-SA",
    )
    normalized = normalized.replace(
        "CREATIVE COMMONS ATTRIBUTION-NONCOMMERCIAL-SHARE ALIKE",
        "CC BY-NC-SA",
    )
    normalized = normalized.replace(
        "CREATIVE COMMONS ATTRIBUTION-NONCOMMERCIAL-NO DERIVATIVES",
        "CC BY-NC-ND",
    )
    normalized = normalized.replace(
        "CREATIVE COMMONS ATTRIBUTION-NONCOMMERCIAL",
        "CC BY-NC",
    )
    normalized = normalized.replace(
        "CREATIVE COMMONS ATTRIBUTION-NO DERIVATIVES",
        "CC BY-ND",
    )
    normalized = normalized.replace(
        "CREATIVE COMMONS ATTRIBUTION",
        "CC BY",
    )

    normalized = normalized.replace("VERSION ", "")
    normalized = normalized.replace("V4.0", "4.0")
    normalized = normalized.replace("V3.0", "3.0")
    normalized = normalized.replace("V2.5", "2.5")
    normalized = normalized.replace("V2.0", "2.0")

    return normalized


def evaluate_license(
    license_code="",
    commercial_use_allowed=None,
    modification_allowed=None,
    attribution_required=None,
    permission_evidence_url="",
):
    """
    Evaluate license terms conservatively.

    This function evaluates policy metadata only. It does not verify
    ownership, source authenticity, license URL contents or permission
    evidence. It must never be treated as a human copyright approval.
    """
    normalized_code = normalize_license_code(license_code)

    reasons = []

    if normalized_code in LICENSE_RULES:
        rule = LICENSE_RULES[normalized_code]

        commercial = rule["commercial"]
        modification = rule["modification"]
        attribution = rule["attribution"]

        if commercial is False:
            reasons.append(
                "Lisans ticari kullanıma izin vermiyor."
            )

        if modification is False:
            reasons.append(
                "Lisans görselin değiştirilmesine izin vermiyor."
            )

        if commercial is False or modification is False:
            decision = LicenseDecision.REJECT
        else:
            decision = LicenseDecision.REVIEW
            reasons.append(
                "Lisans koşulları uygun görünüyor ancak görselin "
                "bu lisans altında yayımlandığı ayrıca doğrulanmalıdır."
            )

        return LicensePolicyResult(
            decision=decision,
            policy_code=normalized_code,
            policy_version=POLICY_VERSION,
            commercial_use_allowed=commercial,
            modification_allowed=modification,
            attribution_required=attribution,
            reasons=tuple(reasons),
        )

    # Unknown licenses must never inherit permissions from a URL or
    # from provider-supplied boolean values.
    if commercial_use_allowed is False:
        reasons.append(
            "Ticari kullanım izni açıkça reddedilmiş."
        )

    if modification_allowed is False:
        reasons.append(
            "Değiştirme izni açıkça reddedilmiş."
        )

    if (
        commercial_use_allowed is False
        or modification_allowed is False
    ):
        decision = LicenseDecision.REJECT
    else:
        decision = LicenseDecision.REVIEW
        reasons.append(
            "Lisans türü tanınmıyor veya yeterli lisans bilgisi yok."
        )

    if permission_evidence_url:
        reasons.append(
            "İzin kanıtı bağlantısı mevcut; içeriği ayrıca "
            "doğrulanmalıdır."
        )

    return LicensePolicyResult(
        decision=decision,
        policy_code=normalized_code,
        policy_version=POLICY_VERSION,
        commercial_use_allowed=commercial_use_allowed,
        modification_allowed=modification_allowed,
        attribution_required=attribution_required,
        reasons=tuple(reasons),
    )

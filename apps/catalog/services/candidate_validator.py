
from decimal import Decimal
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class DiscoveryCandidate(BaseModel):
    """
    Discovery modülünün keşfettiği adaylar için
    standart veri modeli.
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    name: str = Field(
        min_length=2,
        max_length=255,
        description="Destinasyon, yemek veya aktivitenin adı.",
    )

    alternative_names: list[str] = Field(
        default_factory=list,
        description="Farklı dillerdeki veya kullanımdaki isimler.",
    )

    item_type: Literal["destination", "food", "activity"]

    country: str = Field(min_length=2, max_length=100)

    city: str = Field(min_length=2, max_length=100)

    district: str | None = Field(
        default=None,
        max_length=100,
    )

    latitude: Decimal | None = Field(
        default=None,
        ge=Decimal("-90"),
        le=Decimal("90"),
        max_digits=9,
        decimal_places=6,
    )

    longitude: Decimal | None = Field(
        default=None,
        ge=Decimal("-180"),
        le=Decimal("180"),
        max_digits=9,
        decimal_places=6,
    )

    discovery_summary: str = Field(
        min_length=10,
        max_length=2000,
    )

    @field_validator("alternative_names")
    @classmethod
    def validate_alternative_names(cls, values):
        cleaned_values = []
        seen = set()

        for value in values:
            name = value.strip()

            if not name:
                continue

            if len(name) > 255:
                raise ValueError(
                    "Alternatif isimler 255 karakteri aşamaz."
                )

            normalized_name = name.casefold()

            if normalized_name not in seen:
                cleaned_values.append(name)
                seen.add(normalized_name)

        return cleaned_values

    @model_validator(mode="after")
    def validate_coordinate_pair(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError(
                "Enlem ve boylam birlikte girilmeli veya "
                "ikisi de boş bırakılmalıdır."
            )

        return self

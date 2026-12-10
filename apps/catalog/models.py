
import uuid

from django.conf import settings
from django.db import models
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
)


# ============================================================
# 1. DISCOVERY RUN
# ============================================================

class DiscoveryRun(models.Model):
    """AI tarafından başlatılan toplu keşif çalışması."""

    class ItemType(models.TextChoices):
        ALL = "all", "Tümü"
        DESTINATION = "destination", "Destinasyon"
        FOOD = "food", "Yemek"
        ACTIVITY = "activity", "Aktivite"

    class Status(models.TextChoices):
        PENDING = "pending", "Bekliyor"
        RUNNING = "running", "Çalışıyor"
        COMPLETED = "completed", "Tamamlandı"
        FAILED = "failed", "Başarısız"
        CANCELLED = "cancelled", "İptal edildi"

    class DiscoveryApproach(models.TextChoices):
        POPULAR = "popular", "Popüler"
        BROAD = "broad", "Geniş kapsamlı"

    name = models.CharField(
        max_length=200,
        verbose_name="Keşif çalışması adı",
    )

    item_type = models.CharField(
        max_length=20,
        choices=ItemType.choices,
        default=ItemType.DESTINATION,
        verbose_name="İçerik türü",
    )

    country = models.CharField(
        max_length=100,
        default="Türkiye",
        verbose_name="Ülke",
    )

    city = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Şehir",
    )

    discovery_goal = models.TextField(
        blank=True,
        verbose_name="Keşif amacı",
    )

    discovery_approach = models.CharField(
        max_length=20,
        choices=DiscoveryApproach.choices,
        default=DiscoveryApproach.POPULAR,
        verbose_name="Keşif yaklaşımı",
    )

    candidate_target = models.PositiveSmallIntegerField(
        default=50,
        validators=[MinValueValidator(1)],
        verbose_name="Hedef aday sayısı",
    )

    candidates_found = models.PositiveIntegerField(
        default=0,
        verbose_name="Bulunan aday sayısı",
    )

    candidates_created = models.PositiveIntegerField(
        default=0,
        verbose_name="Oluşturulan katalog kaydı sayısı",
    )

    duplicates_found = models.PositiveIntegerField(
        default=0,
        verbose_name="Mükerrer eşleşme sayısı",
    )

    failed_candidates = models.PositiveIntegerField(
        default=0,
        verbose_name="Başarısız aday sayısı",
    )

    criteria = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Keşif kriterleri",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="Durum",
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Başlangıç zamanı",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Tamamlanma zamanı",
    )

    summary = models.TextField(
        blank=True,
        verbose_name="Keşif özeti",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Oluşturulma zamanı",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Güncellenme zamanı",
    )

    class Meta:
        verbose_name = "Keşif çalışması"
        verbose_name_plural = "Keşif çalışmaları"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


# ============================================================
# 2. CATALOG ITEM
# ============================================================

class CatalogItem(models.Model):
    """Keşfedilen veya içerik üretim sürecindeki ana katalog kaydı."""

    class ItemType(models.TextChoices):
        DESTINATION = "destination", "Destinasyon"
        FOOD = "food", "Yemek"
        ACTIVITY = "activity", "Aktivite"

    class Status(models.TextChoices):
        DISCOVERED = "discovered", "Keşfedildi"
        PENDING_REVIEW = "pending_review", "İnceleme bekliyor"
        SELECTED = "selected", "Araştırmaya seçildi"
        IN_PROGRESS = "in_progress", "İşlem devam ediyor"
        QUALITY_REVIEW = "quality_review", "Kalite kontrolünde"
        PENDING_APPROVAL = "pending_approval", "Son onay bekliyor"
        APPROVED = "approved", "Onaylandı"
        EXPORTED = "exported", "Dışa aktarıldı"
        REJECTED = "rejected", "Reddedildi"
        DUPLICATE = "duplicate", "Mükerrer kayıt"
        NEEDS_REVISION = "needs_revision", "Düzeltme gerekiyor"

    class DuplicateStatus(models.TextChoices):
        NOT_CHECKED = "not_checked", "Kontrol edilmedi"
        NO_MATCH = "no_match", "Eşleşme bulunamadı"
        POSSIBLE_MATCH = "possible_match", "Olası eşleşme"
        CONFIRMED_MATCH = "confirmed_match", "Eşleşme doğrulandı"

    class ScoreStatus(models.TextChoices):
        NOT_EVALUATED = "not_evaluated", "Henüz değerlendirilmedi"
        COMPLETE = "complete", "Değerlendirme tamamlandı"
        INSUFFICIENT_EVIDENCE = (
            "insufficient_evidence",
            "Yetersiz kanıt",
        )

    name = models.CharField(
        max_length=250,
        verbose_name="Kayıt adı",
    )

    slug = models.SlugField(
        max_length=270,
        blank=True,
        verbose_name="Slug",
    )

    alternative_names = models.JSONField(
        default=list,
        blank=True,
        verbose_name="Alternatif isimler",
        help_text="Farklı dillerdeki veya kullanımdaki isimler.",
    )

    item_type = models.CharField(
        max_length=20,
        choices=ItemType.choices,
        verbose_name="Kayıt türü",
    )

    country = models.CharField(
        max_length=100,
        default="Türkiye",
        verbose_name="Ülke",
    )

    city = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Şehir",
    )

    district = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="İlçe",
    )

    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-90),
            MaxValueValidator(90),
        ],
        verbose_name="Enlem",
    )

    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-180),
            MaxValueValidator(180),
        ],
        verbose_name="Boylam",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.DISCOVERED,
        verbose_name="İş akışı durumu",
    )

    discovery_summary = models.TextField(
        blank=True,
        verbose_name="Keşif özeti",
    )

    # Aday değerlendirme puanları (0-100)

    popularity_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
        verbose_name="Popülerlik puanı",
    )

    source_reliability_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
        verbose_name="Kaynak güvenilirliği puanı",
    )

    content_value_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
        verbose_name="İçerik zenginliği puanı",
    )

    product_value_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
        verbose_name="Ürün değeri puanı",
    )

    total_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
        verbose_name="Toplam aday puanı",
        help_text="Yeterli kanıt varsa hesaplanır.",
    )

    score_status = models.CharField(
        max_length=30,
        choices=ScoreStatus.choices,
        default=ScoreStatus.NOT_EVALUATED,
        verbose_name="Puanlama durumu",
    )

    score_version = models.CharField(
        max_length=20,
        default="v1.0",
        verbose_name="Puanlama modeli sürümü",
    )

    score_explanation = models.TextField(
        blank=True,
        verbose_name="Puanlama açıklaması",
    )

    score_details = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Ayrıntılı puanlama verileri",
    )

    score_calculated_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Puanlama zamanı",
    )

    # Mükerrer kayıt kontrolü

    duplicate_status = models.CharField(
        max_length=30,
        choices=DuplicateStatus.choices,
        default=DuplicateStatus.NOT_CHECKED,
        verbose_name="Mükerrerlik kontrol durumu",
    )

    duplicate_of = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="duplicate_records",
        verbose_name="Eşleşen katalog kaydı",
    )

    # Admin inceleme bilgileri

    review_note = models.TextField(
        blank=True,
        verbose_name="Admin inceleme notu",
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="İnceleme zamanı",
    )

    rejection_reason = models.TextField(
        blank=True,
        verbose_name="Reddedilme gerekçesi",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Ek bilgiler",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Oluşturulma zamanı",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Güncellenme zamanı",
    )

    class Meta:
        verbose_name = "Katalog kaydı"
        verbose_name_plural = "Katalog kayıtları"
        ordering = ["name"]
        indexes = [
            models.Index(fields=["item_type", "status"]),
            models.Index(fields=["country", "city"]),
            models.Index(fields=["duplicate_status"]),
            models.Index(fields=["total_score"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_item_type_display()})"


# ============================================================
# 3. DISCOVERY EVIDENCE
# ============================================================

class DiscoveryEvidence(models.Model):
    """Katalog kaydını destekleyen kaynak ve araştırma kanıtı."""

    class SourceType(models.TextChoices):
        OFFICIAL = "official", "Resmî web sitesi"
        GOVERNMENT = "government", "Kamu kurumu"
        ACADEMIC = "academic", "Akademik kaynak"
        ENCYCLOPEDIA = "encyclopedia", "Ansiklopedi"
        TRAVEL_PLATFORM = "travel_platform", "Seyahat platformu"
        REVIEW_PLATFORM = "review_platform", "Değerlendirme platformu"
        TRAVEL_BLOG = "travel_blog", "Seyahat blogu"
        NEWS = "news", "Haber kaynağı"
        SOCIAL_MEDIA = "social_media", "Sosyal medya"
        OTHER = "other", "Diğer"

    class EvidenceType(models.TextChoices):
        POPULARITY = "popularity", "Popülerlik"
        RATING = "rating", "Kullanıcı puanı"
        REVIEW_COUNT = "review_count", "Değerlendirme sayısı"
        TOURISM_VALUE = "tourism_value", "Turistik değer"
        CONTENT_VALUE = "content_value", "İçerik zenginliği"
        GENERAL = "general", "Genel bilgi"

    class SupportsCriterion(models.TextChoices):
        POPULARITY = "popularity", "Popülerlik"
        SOURCE_RELIABILITY = (
            "source_reliability",
            "Kaynak güvenilirliği",
        )
        CONTENT_VALUE = "content_value", "İçerik zenginliği"
        PRODUCT_VALUE = "product_value", "Ürün değeri"

    discovery_run = models.ForeignKey(
        DiscoveryRun,
        on_delete=models.PROTECT,
        related_name="evidences",
        verbose_name="Keşif çalışması",
    )

    catalog_item = models.ForeignKey(
        CatalogItem,
        on_delete=models.PROTECT,
        related_name="discovery_evidences",
        verbose_name="Katalog kaydı",
    )

    source_result = models.ForeignKey(
        "DiscoverySourceResult",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="evidences",
        verbose_name="Ham araştırma kaynağı",
    )

    source_type = models.CharField(
        max_length=30,
        choices=SourceType.choices,
        default=SourceType.OTHER,
        verbose_name="Kaynak türü",
    )

    source_name = models.CharField(
        max_length=200,
        verbose_name="Kaynak adı",
    )

    source_url = models.URLField(
        max_length=1000,
        blank=True,
        verbose_name="Kaynak bağlantısı",
    )

    source_title = models.CharField(
        max_length=500,
        blank=True,
        verbose_name="Kaynak başlığı",
    )

    evidence_type = models.CharField(
        max_length=30,
        choices=EvidenceType.choices,
        default=EvidenceType.GENERAL,
        verbose_name="Kanıt türü",
    )

    supports_criterion = models.CharField(
        max_length=30,
        choices=SupportsCriterion.choices,
        default=SupportsCriterion.POPULARITY,
        verbose_name="Desteklediği değerlendirme kriteri",
    )

    evidence_text = models.TextField(
        blank=True,
        verbose_name="Elde edilen bilgi",
    )

    observed_data = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Ölçülen veriler",
    )

    reliability_score = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(1),
        ],
        verbose_name="Kaynak güvenilirlik puanı",
        help_text="0.00 ile 1.00 arasında değerlendirme.",
    )

    evidence_confidence = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(1),
        ],
        verbose_name="Kanıt güven düzeyi",
        help_text="Bu kanıtın iddiayı destekleme düzeyi.",
    )

    collected_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Bilginin toplandığı zaman",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Kaydın oluşturulma zamanı",
    )

    class Meta:
        verbose_name = "Keşif kanıtı"
        verbose_name_plural = "Keşif kanıtları"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["catalog_item", "evidence_type"]
            ),
            models.Index(
                fields=["discovery_run", "source_type"]
            ),
            models.Index(
                fields=["supports_criterion"]
            ),
        ]

    def __str__(self):
        return f"{self.catalog_item.name} - {self.source_name}"


# ============================================================
# 4. DISCOVERY CANDIDATE REVIEW
# ============================================================

class DiscoveryCandidateReview(models.Model):
    """Olası mükerrer adayların yönetici inceleme kayıtları."""

    class Status(models.TextChoices):
        PENDING = "pending", "İnceleme bekliyor"
        APPROVED = "approved", "Onaylandı"
        REJECTED = "rejected", "Reddedildi"

    discovery_run = models.ForeignKey(
        DiscoveryRun,
        on_delete=models.PROTECT,
        related_name="candidate_reviews",
        verbose_name="Keşif çalışması",
    )

    matched_catalog_item = models.ForeignKey(
        CatalogItem,
        on_delete=models.PROTECT,
        related_name="candidate_reviews",
        verbose_name="Olası eşleşen katalog kaydı",
    )

    candidate_snapshot = models.JSONField(
        default=dict,
        verbose_name="Adayın keşfedilen bilgileri",
    )

    match_confidence = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
        verbose_name="Eşleşme güven puanı",
    )

    match_reason = models.TextField(
        blank=True,
        verbose_name="Eşleşme gerekçesi",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="İnceleme durumu",
    )

    review_note = models.TextField(
        blank=True,
        verbose_name="Yönetici inceleme notu",
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="İnceleme zamanı",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Oluşturulma zamanı",
    )

    class Meta:
        verbose_name = "Aday eşleşme incelemesi"
        verbose_name_plural = "Aday eşleşme incelemeleri"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["discovery_run", "status"]),
        ]

    def __str__(self):
        return (
            f"{self.candidate_snapshot.get('name', 'İsimsiz aday')} "
            f"- {self.get_status_display()}"
        )


# ============================================================
# 5. DISCOVERY SOURCE RESULT
# ============================================================

class DiscoverySourceResult(models.Model):
    """
    Arama sağlayıcılarından toplanan ham web kaynakları
    ve bu kaynakların değerlendirme sonuçları.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Analiz bekliyor"
        PROCESSED = "processed", "Analiz edildi"
        REJECTED = "rejected", "Uygun bulunmadı"
        FAILED = "failed", "İşlem başarısız"

    class SourceType(models.TextChoices):
        OFFICIAL = "official", "Resmî kaynak"
        GOVERNMENT = "government", "Kamu kurumu"
        ACADEMIC = "academic", "Akademik kaynak"
        ENCYCLOPEDIA = "encyclopedia", "Ansiklopedi"
        NEWS = "news", "Haber kaynağı"
        COMMERCIAL = "commercial", "Ticari platform"
        USER_GENERATED = "user_generated", "Kullanıcı içeriği"
        OTHER = "other", "Diğer"

    discovery_run = models.ForeignKey(
        DiscoveryRun,
        on_delete=models.PROTECT,
        related_name="source_results",
        verbose_name="Keşif çalışması",
    )

    provider = models.CharField(
        max_length=50,
        default="tavily",
        verbose_name="Arama sağlayıcısı",
    )

    search_query = models.CharField(
        max_length=500,
        verbose_name="Arama sorgusu",
    )

    source_url = models.URLField(
        max_length=1000,
        verbose_name="Kaynak bağlantısı",
    )

    source_title = models.CharField(
        max_length=500,
        blank=True,
        verbose_name="Kaynak başlığı",
    )

    content = models.TextField(
        blank=True,
        verbose_name="Toplanan içerik",
        help_text="Arama sağlayıcısının döndürdüğü metin veya özet.",
    )

    provider_score = models.DecimalField(
        max_digits=6,
        decimal_places=5,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(1),
        ],
        verbose_name="Sağlayıcı sonuç puanı",
    )

    # Kaynak değerlendirme alanları

    source_type = models.CharField(
        max_length=30,
        choices=SourceType.choices,
        default=SourceType.OTHER,
        verbose_name="Kaynak türü",
    )

    relevance_score = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(1),
        ],
        verbose_name="Alaka puanı",
    )

    reliability_score = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(1),
        ],
        verbose_name="Güvenilirlik puanı",
    )

    evaluation_details = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Değerlendirme ayrıntıları",
    )

    raw_data = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Ham API yanıtı",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="Analiz durumu",
    )

    processing_note = models.TextField(
        blank=True,
        verbose_name="İşlem notu",
    )

    collected_at = models.DateTimeField(
        verbose_name="Toplanma zamanı",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Veritabanına kayıt zamanı",
    )

    class Meta:
        verbose_name = "Araştırma kaynak sonucu"
        verbose_name_plural = "Araştırma kaynak sonuçları"
        ordering = ["-collected_at"]
        indexes = [
            models.Index(fields=["discovery_run", "status"]),
            models.Index(fields=["provider"]),
            models.Index(fields=["source_type"]),
        ]

    def __str__(self):
        return f"{self.provider} - {self.source_title or self.source_url}"


# ============================================================
# 6. CONTENT DRAFT
# ============================================================

class ContentDraft(models.Model):
    """
    AI tarafından üretilen destinasyon/yemek/aktivite içerik taslağı.
    Her üretim ayrı bir sürüm olarak saklanır.
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Taslak"
        PENDING_REVIEW = "pending_review", "İnceleme bekliyor"
        APPROVED = "approved", "Onaylandı"
        REJECTED = "rejected", "Reddedildi"
        NEEDS_REVISION = "needs_revision", "Düzeltme gerekiyor"

    discovery_run = models.ForeignKey(
        DiscoveryRun,
        on_delete=models.PROTECT,
        related_name="content_drafts",
        verbose_name="Keşif çalışması",
    )

    catalog_item = models.ForeignKey(
        CatalogItem,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="content_drafts",
        verbose_name="Katalog kaydı",
        help_text="İçerik üretimi sırasında henüz katalog kaydı olmayabilir.",
    )

    version = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name="İçerik sürümü",
    )

    story = models.TextField(
        blank=True,
        verbose_name="Destinasyon hikâyesi",
    )

    legends = models.TextField(
        blank=True,
        verbose_name="Efsaneler ve anlatılar",
    )

    why_visit = models.TextField(
        blank=True,
        verbose_name="Neden ziyaret edilmeli?",
    )

    visitor_tips = models.TextField(
        blank=True,
        verbose_name="Ziyaretçi ipuçları",
    )

    source_references = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="İçerik kaynakları ve kanıtları",
        help_text=(
            "Her içerik bölümünü destekleyen kaynak ID'leri, "
            "URL'ler ve ilgili alıntılar."
        ),
    )

    generation_model = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Üretimde kullanılan model",
    )

    prompt_version = models.CharField(
        max_length=30,
        blank=True,
        verbose_name="Prompt sürümü",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        verbose_name="İçerik durumu",
    )

    review_note = models.TextField(
        blank=True,
        verbose_name="Yönetici inceleme notu",
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="İnceleme zamanı",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Oluşturulma zamanı",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Güncellenme zamanı",
    )

    class Meta:
        verbose_name = "İçerik taslağı"
        verbose_name_plural = "İçerik taslakları"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["discovery_run", "version"],
                name="unique_content_draft_run_version",
            ),
        ]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["discovery_run", "status"]),
        ]

    def __str__(self):
        subject = (
            self.catalog_item.name
            if self.catalog_item
            else self.discovery_run.name
        )
        return f"{subject} - İçerik v{self.version}"


class ContentDraftReview(models.Model):
    """Immutable human decision record for a generated content draft."""

    class Decision(models.TextChoices):
        APPROVED = "approved", "Onaylandı"
        REJECTED = "rejected", "Reddedildi"
        CHANGES_REQUESTED = "changes_requested", "Revizyon istendi"

    content_draft = models.ForeignKey(
        ContentDraft, on_delete=models.PROTECT, related_name="reviews",
        verbose_name="İçerik taslağı",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="content_draft_reviews", verbose_name="İncelemeyi yapan",
    )
    decision = models.CharField(
        max_length=30, choices=Decision.choices, verbose_name="İnceleme kararı",
    )
    review_note = models.TextField(blank=True, verbose_name="İnceleme notu")
    content_snapshot = models.JSONField(
        default=dict, verbose_name="İnceleme anındaki içerik",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="İnceleme zamanı")

    class Meta:
        verbose_name = "İçerik taslağı incelemesi"
        verbose_name_plural = "İçerik taslağı incelemeleri"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["content_draft", "-created_at"], name="content_draft_review_idx"),
            models.Index(fields=["decision", "-created_at"], name="content_review_decision_idx"),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError("İçerik inceleme kayıtları değiştirilemez.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("İçerik inceleme kayıtları silinemez.")

    def __str__(self):
        return f"{self.content_draft} - {self.get_decision_display()} - {self.created_at:%Y-%m-%d %H:%M}"


# ============================================================
# 7. IMAGE SEARCH RUN
# ============================================================

class ImageSearchRun(models.Model):
    """Bir katalog kaydı için tek bir sağlayıcıda yürütülen görsel araması."""

    class Provider(models.TextChoices):
        WIKIMEDIA = "wikimedia", "Wikimedia Commons"
        PIXABAY = "pixabay", "Pixabay"
        FLICKR = "flickr", "Flickr"
        UNSPLASH = "unsplash", "Unsplash"
        OTHER = "other", "Diğer"

    class Status(models.TextChoices):
        PENDING = "pending", "Bekliyor"
        RUNNING = "running", "Çalışıyor"
        COMPLETED = "completed", "Tamamlandı"
        PARTIAL = "partial", "Kısmen tamamlandı"
        FAILED = "failed", "Başarısız"
        CANCELLED = "cancelled", "İptal edildi"

    discovery_run = models.ForeignKey(
        DiscoveryRun,
        on_delete=models.PROTECT,
        related_name="image_search_runs",
        verbose_name="Keşif çalışması",
    )

    catalog_item = models.ForeignKey(
        CatalogItem,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="image_search_runs",
        verbose_name="Katalog kaydı",
        help_text="Arama henüz katalog kaydına bağlanmadıysa boş bırakılabilir.",
    )

    provider = models.CharField(
        max_length=30,
        choices=Provider.choices,
        verbose_name="Görsel sağlayıcısı",
    )

    search_query = models.CharField(
        max_length=500,
        verbose_name="Arama sorgusu",
    )

    requested_count = models.PositiveSmallIntegerField(
        default=20,
        validators=[MinValueValidator(1)],
        verbose_name="İstenen sonuç sayısı",
    )

    results_count = models.PositiveIntegerField(
        default=0,
        verbose_name="Bulunan sonuç sayısı",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="Arama durumu",
    )

    error_message = models.TextField(
        blank=True,
        verbose_name="Hata açıklaması",
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Başlangıç zamanı",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Tamamlanma zamanı",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Oluşturulma zamanı",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Güncellenme zamanı",
    )

    class Meta:
        verbose_name = "Görsel arama çalışması"
        verbose_name_plural = "Görsel arama çalışmaları"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["discovery_run", "status"]),
            models.Index(fields=["catalog_item", "provider"]),
            models.Index(fields=["provider", "status"]),
        ]

    def __str__(self):
        subject = (
            self.catalog_item.name
            if self.catalog_item
            else self.discovery_run.name
        )
        return f"{subject} - {self.get_provider_display()}"


# ============================================================
# 8. IMAGE CANDIDATE
# ============================================================

class ImageCandidate(models.Model):
    """
    Görsel sağlayıcısından bulunan aday ve bu görselin kullanım hakkı
    incelemesine ilişkin kayıt.

    Bir görselin bulunmuş veya seçilmiş olması, kullanım hakkının
    onaylandığı anlamına gelmez. Dışa aktarma uygunluğu ayrıca kontrol edilir.
    """

    class CopyrightStatus(models.TextChoices):
        UNVERIFIED = "unverified", "Henüz doğrulanmadı"
        PENDING = "pending", "Telif incelemesi bekliyor"
        APPROVED = "approved", "Kullanım için onaylandı"
        REJECTED = "rejected", "Kullanımı reddedildi"
        PERMISSION_REQUIRED = "permission_required", "İzin alınması gerekiyor"

    search_run = models.ForeignKey(
        ImageSearchRun,
        on_delete=models.PROTECT,
        related_name="candidates",
        verbose_name="Görsel arama çalışması",
    )

    provider_image_id = models.CharField(
        max_length=250,
        blank=True,
        verbose_name="Sağlayıcı görsel kimliği",
    )

    image_url = models.URLField(
        max_length=2000,
        verbose_name="Orijinal görsel bağlantısı",
    )

    image_file = models.ImageField(
        upload_to="catalog/images/%Y/%m/",
        blank=True,
        verbose_name="İndirilen görsel dosyası",
    )

    thumbnail_url = models.URLField(
        max_length=2000,
        blank=True,
        verbose_name="Önizleme görseli bağlantısı",
    )

    source_page_url = models.URLField(
        max_length=2000,
        blank=True,
        verbose_name="Orijinal kaynak sayfası",
        help_text="Görselin lisans ve hak sahibi bilgilerinin kontrol edileceği sayfa.",
    )

    title = models.CharField(
        max_length=500,
        blank=True,
        verbose_name="Görsel başlığı",
    )

    photographer_name = models.CharField(
        max_length=250,
        blank=True,
        verbose_name="Fotoğrafçı / eser sahibi",
    )

    rights_holder = models.CharField(
        max_length=250,
        blank=True,
        verbose_name="Hak sahibi",
    )

    license_code = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Lisans kodu",
        help_text="Örnek: CC0, CC-BY-4.0 veya sağlayıcıya özgü lisans kodu.",
    )

    license_name = models.CharField(
        max_length=250,
        blank=True,
        verbose_name="Lisans adı",
    )

    license_url = models.URLField(
        max_length=2000,
        blank=True,
        verbose_name="Lisans metni bağlantısı",
    )

    commercial_use_allowed = models.BooleanField(
        null=True,
        blank=True,
        verbose_name="Ticari kullanıma izin veriliyor mu?",
        help_text="Yalnızca lisans koşulları incelendikten sonra doldurulmalıdır.",
    )

    modification_allowed = models.BooleanField(
        null=True,
        blank=True,
        verbose_name="Değiştirmeye izin veriliyor mu?",
    )

    attribution_required = models.BooleanField(
        null=True,
        blank=True,
        verbose_name="Atıf gerekiyor mu?",
    )

    attribution_text = models.TextField(
        blank=True,
        verbose_name="Gerekli atıf metni",
    )

    permission_evidence_url = models.URLField(
        max_length=2000,
        blank=True,
        verbose_name="İzin belgesi / kanıt bağlantısı",
        help_text="Doğrudan izin veya lisans kanıtının bulunduğu bağlantı.",
    )

    rights_evidence = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Lisans ve hak kanıtı arşivi",
        help_text=(
            "Kontrol tarihi, lisans sayfası bilgileri, alınan izin, "
            "atıf koşulları ve arşiv kayıtlarının yapılandırılmış özeti."
        ),
    )

    rights_checked_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Lisansın kontrol edildiği zaman",
    )

    copyright_status = models.CharField(
        max_length=30,
        choices=CopyrightStatus.choices,
        default=CopyrightStatus.UNVERIFIED,
        verbose_name="Telif inceleme durumu",
    )

    copyright_review_note = models.TextField(
        blank=True,
        verbose_name="Telif inceleme notu",
    )

    copyright_reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Telif inceleme zamanı",
    )

    width = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name="Görsel genişliği (px)",
    )

    height = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name="Görsel yüksekliği (px)",
    )

    file_format = models.CharField(
        max_length=30,
        blank=True,
        verbose_name="Dosya biçimi",
    )

    file_hash_sha256 = models.CharField(
        max_length=64,
        blank=True,
        verbose_name="Arşivlenen dosyanın SHA-256 özeti",
        help_text="Dosyanın sonradan değişip değişmediğini kontrol etmeye yardımcı olur.",
    )

    match_score = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(1),
        ],
        verbose_name="Destinasyon eşleşme puanı",
    )

    quality_score = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(1),
        ],
        verbose_name="Görsel kalite puanı",
    )

    selected_for_use = models.BooleanField(
        default=False,
        verbose_name="Kullanım için seçildi mi?",
    )

    image_role = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="Görsel kullanım kategorisi",
        help_text="Örneğin kapak, mimari detay, çevre veya atmosfer.",
    )

    display_order = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
        verbose_name="Gösterim sırası",
    )

    raw_provider_data = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Sağlayıcının ham yanıtı",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Oluşturulma zamanı",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Güncellenme zamanı",
    )

    class Meta:
        verbose_name = "Görsel adayı"
        verbose_name_plural = "Görsel adayları"
        ordering = ["-match_score", "-quality_score", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["search_run", "provider_image_id"],
                condition=~models.Q(provider_image_id=""),
                name="unique_image_candidate_provider_id_per_run",
            ),
        ]
        indexes = [
            models.Index(fields=["search_run", "copyright_status"]),
            models.Index(fields=["selected_for_use", "copyright_status"]),
            models.Index(fields=["photographer_name"]),
        ]

    def get_rights_metadata_snapshot(self):
        """
        Telif incelemesine esas güncel metadata'nın
        karşılaştırılabilir anlık görüntüsünü oluşturur.
        """
        return {
            "image_url": self.image_url,
            "file_hash_sha256": self.file_hash_sha256,
            "source_page_url": self.source_page_url,
            "title": self.title,
            "photographer_name": self.photographer_name,
            "rights_holder": self.rights_holder,
            "license_code": self.license_code,
            "license_name": self.license_name,
            "license_url": self.license_url,
            "commercial_use_allowed": self.commercial_use_allowed,
            "modification_allowed": self.modification_allowed,
            "attribution_required": self.attribution_required,
            "attribution_text": self.attribution_text,
            "permission_evidence_url": self.permission_evidence_url,
            "rights_evidence": self.rights_evidence,
        }

    @property
    def is_eligible_for_export(self):
        """
        Dışa aktarma için güncel politika, insan incelemesi,
        hak doğrulaması ve kanıt bütünlüğü koşullarını kontrol eder.
        """
        from apps.catalog.services.images.license_policy import POLICY_VERSION

        if not self.selected_for_use:
            return False

        if self.copyright_status == self.CopyrightStatus.REJECTED:
            return False

        if self.commercial_use_allowed is not True:
            return False

        if self.modification_allowed is not True:
            return False

        if self.attribution_required and not self.attribution_text:
            return False

        if not self.source_page_url:
            return False

        has_license_evidence = bool(
            self.license_name and self.license_url
        )
        has_permission_evidence = bool(self.permission_evidence_url)

        if not has_license_evidence and not has_permission_evidence:
            return False

        current_snapshot = self.get_rights_metadata_snapshot()

        latest_copyright_review = (
            self.copyright_reviews
            .order_by("-created_at", "-id")
            .first()
        )

        # Explicit human approval is mandatory and must match current metadata.
        if latest_copyright_review is None:
            return False

        if (
            latest_copyright_review.decision
            != ImageCopyrightReview.Decision.APPROVED
        ):
            return False

        if self.copyright_status != self.CopyrightStatus.APPROVED:
            return False

        if latest_copyright_review.metadata_snapshot != current_snapshot:
            return False


        latest_policy_evaluation = (
            self.license_policy_evaluations
            .order_by("-created_at", "-id")
            .first()
        )

        if latest_policy_evaluation is None:
            return False

        if latest_policy_evaluation.policy_version != POLICY_VERSION:
            return False

        if (
            latest_policy_evaluation.decision
            != ImageLicensePolicyEvaluation.Decision.ACCEPT
        ):
            return False

        if latest_policy_evaluation.metadata_snapshot != current_snapshot:
            return False

        latest_verification = (
            self.rights_verifications
            .order_by("-created_at", "-id")
            .first()
        )

        if latest_verification is None:
            return False

        if (
            latest_verification.decision
            != ImageRightsVerification.Decision.ACCEPT
        ):
            return False

        if latest_verification.metadata_snapshot != current_snapshot:
            return False

        current_evidence_snapshot = []

        for evidence in self.rights_evidence_records.order_by("id"):
            current_evidence_snapshot.append({
                "evidence_id": evidence.pk,
                "evidence_type": evidence.evidence_type,
                "source_url": evidence.source_url,
                "source_name": evidence.source_name,
                "collection_status": evidence.collection_status,
                "content_sha256": evidence.content_sha256,
                "claims": evidence.claims,
                "collected_at": evidence.collected_at.isoformat(),
            })

        if latest_verification.evidence_snapshot != current_evidence_snapshot:
            return False

        return True

    def __str__(self):
        return self.title or self.provider_image_id or self.image_url


# ============================================================
# 9. IMAGE COPYRIGHT REVIEW
# ============================================================

class ImageCopyrightReview(models.Model):
    """
    Bir görsel adayı için gerçekleştirilen telif incelemesinin
    değiştirilmeyen denetim kaydı.
    """

    class Decision(models.TextChoices):
        APPROVED = "approved", "Onaylandı"
        REJECTED = "rejected", "Reddedildi"

    image_candidate = models.ForeignKey(
        ImageCandidate,
        on_delete=models.PROTECT,
        related_name="copyright_reviews",
        verbose_name="Görsel adayı",
    )

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="image_copyright_reviews",
        verbose_name="İncelemeyi yapan",
    )

    decision = models.CharField(
        max_length=20,
        choices=Decision.choices,
        verbose_name="İnceleme kararı",
    )

    commercial_use_allowed = models.BooleanField(
        verbose_name="Ticari kullanıma izin veriliyor mu?",
    )

    modification_allowed = models.BooleanField(
        verbose_name="Değiştirmeye izin veriliyor mu?",
    )

    attribution_required = models.BooleanField(
        verbose_name="Atıf gerekiyor mu?",
    )

    attribution_text = models.TextField(
        blank=True,
        verbose_name="Atıf metni",
    )

    license_code = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="İncelenen lisans kodu",
    )

    license_name = models.CharField(
        max_length=250,
        blank=True,
        verbose_name="İncelenen lisans adı",
    )

    license_url = models.URLField(
        max_length=2000,
        blank=True,
        verbose_name="İncelenen lisans bağlantısı",
    )

    source_page_url = models.URLField(
        max_length=2000,
        blank=True,
        verbose_name="İncelenen kaynak sayfası",
    )

    permission_evidence_url = models.URLField(
        max_length=2000,
        blank=True,
        verbose_name="İzin kanıtı bağlantısı",
    )

    metadata_snapshot = models.JSONField(
        default=dict,
        verbose_name="İnceleme anındaki metadata",
    )

    review_note = models.TextField(
        blank=True,
        verbose_name="İnceleme notu",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="İnceleme zamanı",
    )

    class Meta:
        verbose_name = "Görsel telif incelemesi"
        verbose_name_plural = "Görsel telif incelemeleri"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["image_candidate", "-created_at"],
                name="img_copyright_review_idx",
            ),
            models.Index(
                fields=["decision", "-created_at"],
                name="img_copyright_decision_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.image_candidate} - "
            f"{self.get_decision_display()} - "
            f"{self.created_at:%Y-%m-%d %H:%M}"
        )


# ============================================================
# 10. IMAGE LICENSE POLICY EVALUATION
# ============================================================

class ImageLicensePolicyEvaluation(models.Model):
    """
    Görsel lisansının merkezi politika kurallarına göre
    değerlendirilmesinin değiştirilmeyen denetim kaydı.

    Bu kayıt insan telif onayı değildir.
    """

    class Decision(models.TextChoices):
        ACCEPT = "accept", "Politika koşulları uygun"
        REVIEW = "review", "İnsan incelemesi gerekiyor"
        REJECT = "reject", "Politika gereği reddedildi"

    image_candidate = models.ForeignKey(
        ImageCandidate,
        on_delete=models.PROTECT,
        related_name="license_policy_evaluations",
        verbose_name="Görsel adayı",
    )

    policy_code = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Normalize edilmiş lisans kodu",
    )

    policy_version = models.CharField(
        max_length=30,
        verbose_name="Politika sürümü",
    )

    decision = models.CharField(
        max_length=20,
        choices=Decision.choices,
        verbose_name="Politika kararı",
    )

    commercial_use_allowed = models.BooleanField(
        null=True,
        blank=True,
        verbose_name="Ticari kullanım izni",
    )

    modification_allowed = models.BooleanField(
        null=True,
        blank=True,
        verbose_name="Değiştirme izni",
    )

    attribution_required = models.BooleanField(
        null=True,
        blank=True,
        verbose_name="Atıf zorunluluğu",
    )

    reasons = models.JSONField(
        default=list,
        blank=True,
        verbose_name="Karar gerekçeleri",
    )

    metadata_snapshot = models.JSONField(
        default=dict,
        verbose_name="Değerlendirme anındaki lisans metadata'sı",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Değerlendirme zamanı",
    )

    class Meta:
        verbose_name = "Lisans politika değerlendirmesi"
        verbose_name_plural = "Lisans politika değerlendirmeleri"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["image_candidate", "-created_at"],
                name="img_license_policy_idx",
            ),
            models.Index(
                fields=["decision", "-created_at"],
                name="img_license_decision_idx",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError(
                "Lisans politika değerlendirme kayıtları değiştirilemez."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError(
            "Lisans politika değerlendirme kayıtları silinemez."
        )

    def __str__(self):
        return (
            f"{self.image_candidate} - "
            f"{self.get_decision_display()} - "
            f"{self.policy_version}"
        )
from apps.catalog.image_rights_models import (
    ImageRightsEvidence,
    ImageRightsVerification,
)


# ============================================================
# 11. COPYRIGHT ASSESSMENT
# ============================================================

class CopyrightAssessment(models.Model):
    """
    Copyright Agent tarafından oluşturulan değiştirilemez
    telif değerlendirme kaydı.

    Bu kayıt insan onayı veya yayın izni değildir.
    """

    class Recommendation(models.TextChoices):
        ACCEPT = "ACCEPT", "Uygun görünüyor"
        REVIEW = "REVIEW", "İnsan incelemesi gerekiyor"
        REJECT = "REJECT", "Reddedilmesi öneriliyor"

    class RiskLevel(models.TextChoices):
        LOW = "LOW", "Düşük"
        MEDIUM = "MEDIUM", "Orta"
        HIGH = "HIGH", "Yüksek"
        CRITICAL = "CRITICAL", "Kritik"

    image_candidate = models.ForeignKey(
        ImageCandidate,
        on_delete=models.PROTECT,
        related_name="copyright_assessments",
        verbose_name="Görsel adayı",
    )

    preliminary_verification = models.ForeignKey(
        ImageRightsVerification,
        on_delete=models.PROTECT,
        related_name="copyright_assessments",
        verbose_name="Esas alınan teknik hak doğrulaması",
    )

    recommendation = models.CharField(
        max_length=20,
        choices=Recommendation.choices,
        verbose_name="Ajan önerisi",
    )

    risk_level = models.CharField(
        max_length=20,
        choices=RiskLevel.choices,
        verbose_name="Risk seviyesi",
    )

    review_required = models.BooleanField(
        default=True,
        verbose_name="İnsan incelemesi zorunlu mu?",
    )

    publication_allowed = models.BooleanField(
        default=False,
        editable=False,
        verbose_name="Yayın izni",
        help_text="Copyright Agent hiçbir koşulda doğrudan yayın izni vermez.",
    )

    checks = models.JSONField(
        default=list,
        blank=True,
        verbose_name="Kontrol sonuçları",
    )

    findings = models.JSONField(
        default=list,
        blank=True,
        verbose_name="Tespit edilen bulgular",
    )

    evidence_ids = models.JSONField(
        default=list,
        blank=True,
        verbose_name="Referans verilen kanıt kimlikleri",
    )

    metadata_snapshot = models.JSONField(
        default=dict,
        verbose_name="Değerlendirme anındaki metadata",
    )

    evidence_snapshot = models.JSONField(
        default=list,
         blank=True,
        verbose_name="Değerlendirme anındaki kanıt snapshot'ı",
    )

    agent_name = models.CharField(
        max_length=100,
        default="copyright_agent",
        verbose_name="Ajan adı",
    )

    agent_version = models.CharField(
        max_length=30,
        verbose_name="Ajan sürümü",
    )

    policy_version = models.CharField(
        max_length=30,
        verbose_name="Değerlendirme politikası sürümü",
    )

    assessment_hash = models.CharField(
        max_length=64,
        verbose_name="Değerlendirme SHA-256 özeti",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Değerlendirme zamanı",
    )

    class Meta:
        verbose_name = "Copyright Agent değerlendirmesi"
        verbose_name_plural = "Copyright Agent değerlendirmeleri"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["image_candidate", "-created_at"],
                name="copyright_assessment_idx",
            ),
            models.Index(
                fields=["recommendation", "-created_at"],
                name="copyright_recommendation_idx",
            ),
            models.Index(
                fields=["risk_level", "-created_at"],
                name="copyright_risk_level_idx",
            ),
        ]

    def clean(self):
        import re
        from django.core.exceptions import ValidationError

        if self.publication_allowed is not False:
            raise ValidationError({
                "publication_allowed": (
                    "Copyright Agent doğrudan yayın izni veremez."
                )
            })

        if self.review_required is not True:
            raise ValidationError({
                "review_required": (
                    "İlk sürümde insan incelemesi zorunludur."
                )
            })

        if (
            self.recommendation == self.Recommendation.REJECT
            and not self.findings
        ):
            raise ValidationError({
                "findings": (
                    "REJECT önerisi en az bir bulgu içermelidir."
                )
            })

        if not re.fullmatch(
            r"[a-fA-F0-9]{64}",
            self.assessment_hash or "",
        ):
            raise ValidationError({
                "assessment_hash": (
                    "Geçerli bir SHA-256 değerlendirme özeti gereklidir."
                )
            })

        if self.image_candidate_id and self.preliminary_verification_id:
            verification = self.preliminary_verification

            if verification.image_candidate_id != self.image_candidate_id:
                raise ValidationError({
                    "preliminary_verification": (
                        "Teknik doğrulama başka bir görsel adayına ait."
                    )
                })

            if self.metadata_snapshot != verification.metadata_snapshot:
                raise ValidationError({
                    "metadata_snapshot": (
                        "Metadata snapshot teknik doğrulama kaydıyla eşleşmiyor."
                    )
                })

            if self.evidence_snapshot != verification.evidence_snapshot:
                raise ValidationError({
                    "evidence_snapshot": (
                        "Evidence snapshot teknik doğrulama kaydıyla eşleşmiyor."
                    )
                })

            if not isinstance(self.evidence_snapshot, list):
                raise ValidationError({
                    "evidence_snapshot": (
                        "Kanıt snapshot'ı liste olmalıdır."
                    )
                })

            snapshot_ids = {
                item.get("evidence_id")
                for item in self.evidence_snapshot
                if isinstance(item, dict)
                and isinstance(item.get("evidence_id"), int)
                and not isinstance(item.get("evidence_id"), bool)
            }

            if not isinstance(self.evidence_ids, list):
                raise ValidationError({
                    "evidence_ids": (
                        "Kanıt kimlikleri liste olmalıdır."
                    )
                })

            if any(
                not isinstance(item, int)
                or isinstance(item, bool)
                or item <= 0
                for item in self.evidence_ids
            ):
                raise ValidationError({
                    "evidence_ids": (
                        "Kanıt kimlikleri pozitif tam sayılar olmalıdır."
                    )
                })

            if len(self.evidence_ids) != len(set(self.evidence_ids)):
                raise ValidationError({
                    "evidence_ids": (
                        "Tekrarlanan kanıt kimliği bulunamaz."
                    )
                })

            if not set(self.evidence_ids).issubset(snapshot_ids):
                raise ValidationError({
                    "evidence_ids": (
                        "Kanıt kimlikleri doğrulama snapshot'ında bulunmalıdır."
                    )
                })

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError(
                "CopyrightAssessment kayıtları değiştirilemez."
            )

        self.publication_allowed = False
        self.review_required = True

        self.full_clean()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError(
            "CopyrightAssessment kayıtları silinemez."
        )

    def __str__(self):
        return (
            f"{self.image_candidate} - "
            f"{self.recommendation} - "
            f"{self.risk_level}"
        )

# ============================================================
# ORCHESTRATOR WORKFLOW
# ============================================================

class OrchestratorWorkflow(models.Model):
    """Durable execution record for an Orchestrator workflow."""

    class Status(models.TextChoices):
        RUNNING = "RUNNING", "Çalışıyor"
        WAITING_FOR_REVIEW = "WAITING_FOR_REVIEW", "İnsan incelemesi bekliyor"
        COMPLETED = "COMPLETED", "Tamamlandı"
        FAILED = "FAILED", "Başarısız"
        CANCELLED = "CANCELLED", "İptal edildi"

    workflow_id = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        verbose_name="Workflow kimliği",
    )

    discovery_run = models.ForeignKey(
        DiscoveryRun,
        on_delete=models.PROTECT,
        related_name="orchestrator_workflows",
        verbose_name="Keşif çalışması",
    )

    requested_by = models.CharField(
        max_length=150,
        verbose_name="İş akışını başlatan",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.RUNNING,
        db_index=True,
        verbose_name="İş akışı durumu",
    )

    current_stage = models.CharField(
        max_length=30,
        default="RESEARCH",
        verbose_name="Mevcut aşama",
    )

    iteration = models.PositiveSmallIntegerField(
        default=0,
        verbose_name="Yineleme",
    )

    max_iterations = models.PositiveSmallIntegerField(
        default=3,
        verbose_name="Azami yineleme",
    )

    include_images = models.BooleanField(
        default=True,
        verbose_name="Görsel aşaması etkin",
    )

    catalog_item_ids = models.JSONField(
        default=list,
        blank=True,
        verbose_name="İş akışına alınan katalog kayıtları",
    )

    agent_results = models.JSONField(
        default=list,
        blank=True,
        verbose_name="Ajan çalışma sonuçları",
    )

    transitions = models.JSONField(
        default=list,
        blank=True,
        verbose_name="Aşama geçişleri",
    )

    human_review = models.JSONField(
        null=True,
        blank=True,
        verbose_name="İnsan inceleme isteği",
    )

    last_error = models.TextField(
        blank=True,
        verbose_name="Son hata",
    )

    started_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Başlangıç zamanı",
    )

    finished_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Bitiş zamanı",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Güncellenme zamanı",
    )

    class Meta:
        verbose_name = "Orchestrator iş akışı"
        verbose_name_plural = "Orchestrator iş akışları"
        ordering = ["-started_at"]
        indexes = [
            models.Index(
                fields=["discovery_run", "status"],
                name="cat_orc_disc_5c31b2_idx",
            ),
            models.Index(
                fields=["status", "updated_at"],
                name="cat_orc_stat_6b20ab_idx",
            ),
        ]

    def __str__(self):
        return f"{self.workflow_id} - {self.status}"


class OrchestratorWorkflowReview(models.Model):
    """Immutable human decision record for a workflow review request."""

    class Decision(models.TextChoices):
        APPROVED = "APPROVED", "Onaylandı"
        REJECTED = "REJECTED", "Reddedildi"
        CHANGES_REQUESTED = "CHANGES_REQUESTED", "Revizyon istendi"

    workflow = models.ForeignKey(
        OrchestratorWorkflow,
        on_delete=models.PROTECT,
        related_name="human_review_decisions",
        verbose_name="İş akışı",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orchestrator_workflow_reviews",
        verbose_name="İncelemeyi yapan",
    )
    decision = models.CharField(
        max_length=30,
        choices=Decision.choices,
        verbose_name="İnceleme kararı",
    )
    review_note = models.TextField(blank=True, verbose_name="İnceleme notu")
    request_snapshot = models.JSONField(
        default=dict,
        verbose_name="İnceleme isteğinin karar anındaki kopyası",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Karar zamanı")

    class Meta:
        verbose_name = "İş akışı insan incelemesi"
        verbose_name_plural = "İş akışı insan incelemeleri"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["workflow", "-created_at"], name="workflow_review_history_idx"),
            models.Index(fields=["decision", "-created_at"], name="workflow_review_decision_idx"),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError("İş akışı inceleme kayıtları değiştirilemez.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("İş akışı inceleme kayıtları silinemez.")

    def __str__(self):
        return f"{self.workflow.workflow_id} - {self.get_decision_display()}"

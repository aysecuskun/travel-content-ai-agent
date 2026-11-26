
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

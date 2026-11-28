from django.contrib import admin

from .models import (
    DiscoveryRun,
    CatalogItem,
    DiscoveryEvidence,
    DiscoveryCandidateReview,
    DiscoverySourceResult,
    ContentDraft,
    ImageSearchRun,
    ImageCandidate,
)


@admin.register(DiscoveryRun)
class DiscoveryRunAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "item_type",
        "discovery_approach",
        "country",
        "city",
        "candidate_target",
        "candidates_found",
        "candidates_created",
        "duplicates_found",
        "failed_candidates",
        "status",
        "created_at",
    )
    list_filter = (
        "item_type",
        "discovery_approach",
        "status",
        "country",
    )
    search_fields = ("name", "city", "country", "summary")
    readonly_fields = (
        "candidates_found",
        "candidates_created",
        "duplicates_found",
        "failed_candidates",
        "created_at",
        "updated_at",
        "started_at",
        "completed_at",
    )
    ordering = ("-created_at",)

    fieldsets = (
        ("Keşif Bilgileri", {
            "fields": (
                "name",
                "item_type",
                "discovery_approach",
                "country",
                "city",
                "discovery_goal",
                "candidate_target",
                "criteria",
            )
        }),
        ("Çalışma Durumu", {
            "fields": (
                "status",
                "started_at",
                "completed_at",
                "summary",
            )
        }),
        ("Keşif Sonuçları", {
            "fields": (
                "candidates_found",
                "candidates_created",
                "duplicates_found",
                "failed_candidates",
            )
        }),
        ("Sistem Bilgileri", {
            "fields": ("created_at", "updated_at"),
        }),
    )


@admin.register(CatalogItem)
class CatalogItemAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "item_type",
        "country",
        "city",
        "status",
        "total_score",
        "score_status",
        "duplicate_status",
        "created_at",
    )
    list_filter = (
        "item_type",
        "status",
        "country",
        "city",
        "score_status",
        "duplicate_status",
    )
    search_fields = (
        "name",
        "slug",
        "alternative_names",
        "country",
        "city",
        "district",
        "discovery_summary",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
        "score_calculated_at",
    )
    ordering = ("-created_at",)
    list_per_page = 25
    list_select_related = ("duplicate_of",)

    fieldsets = (
        ("Temel Bilgiler", {
            "fields": (
                "name",
                "slug",
                "alternative_names",
                "item_type",
                "country",
                "city",
                "district",
                "latitude",
                "longitude",
            )
        }),
        ("Keşif ve İnceleme", {
            "fields": (
                "status",
                "discovery_summary",
                "review_note",
                "reviewed_at",
                "rejection_reason",
            )
        }),
        ("Puanlama", {
            "fields": (
                "popularity_score",
                "source_reliability_score",
                "content_value_score",
                "product_value_score",
                "total_score",
                "score_status",
                "score_version",
                "score_explanation",
                "score_details",
                "score_calculated_at",
            )
        }),
        ("Mükerrer Kayıt Kontrolü", {
            "fields": (
                "duplicate_status",
                "duplicate_of",
            )
        }),
        ("Ek Veriler", {
            "fields": ("metadata",),
            "classes": ("collapse",),
        }),
        ("Sistem Bilgileri", {
            "fields": ("created_at", "updated_at"),
        }),
    )


@admin.register(DiscoveryEvidence)
class DiscoveryEvidenceAdmin(admin.ModelAdmin):
    list_display = (
        "catalog_item",
        "source_name",
        "source_type",
        "evidence_type",
        "supports_criterion",
        "reliability_score",
        "evidence_confidence",
        "collected_at",
    )
    list_filter = (
        "source_type",
        "evidence_type",
        "supports_criterion",
    )
    search_fields = (
        "catalog_item__name",
        "source_name",
        "source_title",
        "source_url",
        "evidence_text",
    )
    readonly_fields = ("created_at",)
    ordering = ("-created_at",)
    list_per_page = 25
    list_select_related = ("catalog_item", "discovery_run")

    fieldsets = (
        ("İlişkili Kayıtlar", {
            "fields": (
                "catalog_item",
                "discovery_run",
            )
        }),
        ("Kaynak Bilgileri", {
            "fields": (
                "source_type",
                "source_name",
                "source_url",
                "source_title",
            )
        }),
        ("Kanıt Bilgileri", {
            "fields": (
                "evidence_type",
                "supports_criterion",
                "evidence_text",
                "observed_data",
            )
        }),
        ("Güvenilirlik", {
            "fields": (
                "reliability_score",
                "evidence_confidence",
                "collected_at",
            )
        }),
        ("Sistem Bilgileri", {
            "fields": ("created_at",),
        }),
    )


@admin.register(DiscoveryCandidateReview)
class DiscoveryCandidateReviewAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "matched_catalog_item",
        "match_confidence",
        "status",
        "discovery_run",
        "created_at",
    )

    list_filter = (
        "status",
        "discovery_run",
    )

    search_fields = (
        "candidate_snapshot",
        "matched_catalog_item__name",
        "match_reason",
    )

    readonly_fields = (
        "created_at",
    )

    fieldsets = (
        (
            "Aday ve eşleşme bilgileri",
            {
                "fields": (
                    "discovery_run",
                    "matched_catalog_item",
                    "candidate_snapshot",
                    "match_confidence",
                    "match_reason",
                )
            },
        ),
        (
            "Yönetici incelemesi",
            {
                "fields": (
                    "status",
                    "review_note",
                    "reviewed_at",
                )
            },
        ),
        (
            "Sistem bilgileri",
            {
                "fields": ("created_at",),
            },
        ),
    )


@admin.register(DiscoverySourceResult)
class DiscoverySourceResultAdmin(admin.ModelAdmin):
    list_display = (
        "source_title",
        "provider",
        "source_type",
        "relevance_score",
        "reliability_score",
        "status",
        "collected_at",
    )

    list_filter = (
        "provider",
        "source_type",
        "status",
    )

    search_fields = (
        "source_title",
        "source_url",
        "search_query",
        "content",
    )

    readonly_fields = (
        "created_at",
        "collected_at",
        "raw_data",
    )

    list_select_related = ("discovery_run",)
    ordering = ("-collected_at",)
    list_per_page = 25

    fieldsets = (
        ("Keşif ve Kaynak Bilgileri", {
            "fields": (
                "discovery_run",
                "provider",
                "search_query",
                "source_title",
                "source_url",
                "content",
                "provider_score",
            )
        }),
        ("Kaynak Değerlendirmesi", {
            "fields": (
                "source_type",
                "relevance_score",
                "reliability_score",
                "evaluation_details",
                "status",
                "processing_note",
            )
        }),
        ("Ham Veri ve Sistem Bilgileri", {
            "fields": (
                "raw_data",
                "collected_at",
                "created_at",
            ),
            "classes": ("collapse",),
        }),
    )


@admin.register(ContentDraft)
class ContentDraftAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "get_subject",
        "version",
        "status",
        "generation_model",
        "created_at",
    )

    list_filter = (
        "status",
        "discovery_run",
    )

    search_fields = (
        "story",
        "legends",
        "why_visit",
        "visitor_tips",
        "discovery_run__name",
        "catalog_item__name",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    list_select_related = (
        "discovery_run",
        "catalog_item",
    )

    ordering = ("-created_at",)
    list_per_page = 25

    fieldsets = (
        ("İçerik İlişkileri", {
            "fields": (
                "discovery_run",
                "catalog_item",
                "version",
                "status",
            )
        }),
        ("Üretilen İçerikler", {
            "fields": (
                "story",
                "legends",
                "why_visit",
                "visitor_tips",
            )
        }),
        ("Kaynak ve Üretim Bilgileri", {
            "fields": (
                "source_references",
                "generation_model",
                "prompt_version",
            )
        }),
        ("Yönetici İncelemesi", {
            "fields": (
                "review_note",
                "reviewed_at",
            )
        }),
        ("Sistem Bilgileri", {
            "fields": (
                "created_at",
                "updated_at",
            )
        }),
    )

    @admin.display(description="İçerik konusu")
    def get_subject(self, obj):
        if obj.catalog_item:
            return obj.catalog_item.name
        return obj.discovery_run.name

@admin.register(ImageSearchRun)
class ImageSearchRunAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "discovery_run",
        "catalog_item",
        "provider",
        "search_query",
        "status",
        "results_count",
        "created_at",
    )

    list_filter = (
        "provider",
        "status",
        "created_at",
    )

    search_fields = (
        "search_query",
        "discovery_run__name",
        "catalog_item__name",
        "error_message",
    )

    readonly_fields = (
        "results_count",
        "started_at",
        "completed_at",
        "created_at",
        "updated_at",
    )

    list_select_related = (
        "discovery_run",
        "catalog_item",
    )

    ordering = ("-created_at",)
    list_per_page = 25

    fieldsets = (
        ("Arama Bilgileri", {
            "fields": (
                "discovery_run",
                "catalog_item",
                "provider",
                "search_query",
                "requested_count",
            )
        }),
        ("Çalışma Durumu", {
            "fields": (
                "status",
                "results_count",
                "error_message",
                "started_at",
                "completed_at",
            )
        }),
        ("Sistem Bilgileri", {
            "fields": (
                "created_at",
                "updated_at",
            )
        }),
    )


@admin.register(ImageCandidate)
class ImageCandidateAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "photographer_name",
        "get_provider",
        "license_name",
        "commercial_use_allowed",
        "copyright_status",
        "selected_for_use",
        "get_export_eligibility",
    )

    list_filter = (
        "copyright_status",
        "selected_for_use",
        "commercial_use_allowed",
        "modification_allowed",
        "attribution_required",
        "search_run__provider",
    )

    search_fields = (
        "title",
        "photographer_name",
        "rights_holder",
        "license_name",
        "license_code",
        "provider_image_id",
        "source_page_url",
        "search_run__search_query",
        "search_run__discovery_run__name",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
        "get_export_eligibility",
    )

    list_select_related = (
        "search_run",
        "search_run__discovery_run",
    )

    ordering = ("-created_at",)
    list_per_page = 25

    fieldsets = (
        ("Arama ve Kaynak Bilgileri", {
            "fields": (
                "search_run",
                "provider_image_id",
                "title",
                "image_url",
                "thumbnail_url",
                "source_page_url",
            )
        }),
        ("Fotoğrafçı ve Lisans Bilgileri", {
            "fields": (
                "photographer_name",
                "rights_holder",
                "license_code",
                "license_name",
                "license_url",
                "commercial_use_allowed",
                "modification_allowed",
                "attribution_required",
                "attribution_text",
                "permission_evidence_url",
            )
        }),
        ("Telif Kanıtları ve İnceleme", {
            "fields": (
                "rights_evidence",
                "rights_checked_at",
                "copyright_status",
                "copyright_review_note",
                "copyright_reviewed_at",
                "get_export_eligibility",
            )
        }),
        ("Görsel Teknik Bilgileri", {
            "fields": (
                "width",
                "height",
                "file_format",
                "file_hash_sha256",
            )
        }),
        ("Puanlama ve Kullanım", {
            "fields": (
                "match_score",
                "quality_score",
                "selected_for_use",
                "image_role",
                "display_order",
            )
        }),
        ("Ham Sağlayıcı Verisi", {
            "fields": (
                "raw_provider_data",
            ),
            "classes": ("collapse",),
        }),
        ("Sistem Bilgileri", {
            "fields": (
                "created_at",
                "updated_at",
            )
        }),
    )

    @admin.display(description="Sağlayıcı")
    def get_provider(self, obj):
        return obj.search_run.get_provider_display()

    @admin.display(
        description="Dışa Aktarım Uygunluğu",
        boolean=True,
    )
    def get_export_eligibility(self, obj):
        return obj.is_eligible_for_export

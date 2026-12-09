
from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ActionForm
from django.core.exceptions import ValidationError
from django.utils.html import format_html

from .models import (
    DiscoveryRun,
    CatalogItem,
    DiscoveryEvidence,
    DiscoveryCandidateReview,
    DiscoverySourceResult,
    ContentDraft,\n    ContentDraftReview,\n    OrchestratorWorkflow,\n    OrchestratorWorkflowReview,
    ImageSearchRun,
    ImageCandidate,
    ImageCopyrightReview,
    ImageLicensePolicyEvaluation,
)

from .services.candidate_review_service import (
    approve_candidate_review,
    reject_candidate_review,
)

from .services.images.search_service import (
    run_wikimedia_image_search,
)

from .services.images.copyright_review_service import (
    review_image_copyright,
)

from .services.images.license_policy_evaluation_service import (
    evaluate_and_record_license_policy,
)


# ============================================================
# ADMIN ACTION FORMS
# ============================================================

class CopyrightReviewActionForm(ActionForm):
    review_note = forms.CharField(
        label="Telif inceleme gerekçesi",
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 2,
                "cols": 60,
                "placeholder": (
                    "Onay veya ret kararının gerekçesini yazın..."
                ),
            }
        ),
        help_text=(
            "Ret işlemi için zorunludur. "
            "Seçilen tüm görsellere aynı gerekçe uygulanır."
        ),
    )

class ContentDraftReviewActionForm(ActionForm):
    review_note = forms.CharField(
        label="İçerik inceleme notu",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2, "cols": 60}),
        help_text="Ret ve revizyon kararlarında zorunludur.",
    )


class OrchestratorWorkflowReviewActionForm(ActionForm):
    review_note = forms.CharField(
        label="Workflow inceleme notu",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2, "cols": 60}),
        help_text="Ret ve revizyon kararlarında zorunludur.",
    )

class CandidateReviewActionForm(ActionForm):
    review_note = forms.CharField(
        label="Aday inceleme notu",
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 2,
                "cols": 60,
                "placeholder": (
                    "Onay veya ret kararının gerekçesini yazın..."
                ),
            }
        ),
        help_text=(
            "Ret işlemi için zorunludur. "
            "Seçilen tüm adaylara aynı not uygulanır."
        ),
    )


# ============================================================
# DISCOVERY
# ============================================================

@admin.register(DiscoveryRun)
class DiscoveryRunAdmin(admin.ModelAdmin):
    list_display = (
        "name", "item_type", "discovery_approach", "country", "city",
        "candidate_target", "candidates_found", "candidates_created",
        "duplicates_found", "failed_candidates", "status", "created_at",
    )
    list_filter = ("item_type", "discovery_approach", "status", "country")
    search_fields = ("name", "city", "country", "summary")
    readonly_fields = (
        "candidates_found", "candidates_created", "duplicates_found",
        "failed_candidates", "created_at", "updated_at",
        "started_at", "completed_at",
    )
    ordering = ("-created_at",)

    fieldsets = (
        ("Keşif Bilgileri", {
            "fields": (
                "name", "item_type", "discovery_approach", "country",
                "city", "discovery_goal", "candidate_target", "criteria",
            )
        }),
        ("Çalışma Durumu", {
            "fields": ("status", "started_at", "completed_at", "summary")
        }),
        ("Keşif Sonuçları", {
            "fields": (
                "candidates_found", "candidates_created",
                "duplicates_found", "failed_candidates",
            )
        }),
        ("Sistem Bilgileri", {
            "fields": ("created_at", "updated_at")
        }),
    )


@admin.register(CatalogItem)
class CatalogItemAdmin(admin.ModelAdmin):
    list_display = (
        "name", "item_type", "country", "city", "status",
        "total_score", "score_status", "duplicate_status", "created_at",
    )
    list_filter = (
        "item_type", "status", "country", "city",
        "score_status", "duplicate_status",
    )
    search_fields = (
        "name", "slug", "alternative_names", "country", "city",
        "district", "discovery_summary",
    )
    readonly_fields = ("created_at", "updated_at", "score_calculated_at")
    ordering = ("-created_at",)
    list_per_page = 25
    list_select_related = ("duplicate_of",)

    fieldsets = (
        ("Temel Bilgiler", {
            "fields": (
                "name", "slug", "alternative_names", "item_type",
                "country", "city", "district", "latitude", "longitude",
            )
        }),
        ("Keşif ve İnceleme", {
            "fields": (
                "status", "discovery_summary", "review_note",
                "reviewed_at", "rejection_reason",
            )
        }),
        ("Puanlama", {
            "fields": (
                "popularity_score", "source_reliability_score",
                "content_value_score", "product_value_score",
                "total_score", "score_status", "score_version",
                "score_explanation", "score_details", "score_calculated_at",
            )
        }),
        ("Mükerrer Kayıt Kontrolü", {
            "fields": ("duplicate_status", "duplicate_of")
        }),
        ("Ek Veriler", {
            "fields": ("metadata",),
            "classes": ("collapse",),
        }),
        ("Sistem Bilgileri", {
            "fields": ("created_at", "updated_at")
        }),
    )


@admin.register(DiscoveryEvidence)
class DiscoveryEvidenceAdmin(admin.ModelAdmin):
    list_display = (
        "catalog_item", "source_name", "source_type", "evidence_type",
        "supports_criterion", "reliability_score", "evidence_confidence",
        "collected_at",
    )
    list_filter = ("source_type", "evidence_type", "supports_criterion")
    search_fields = (
        "catalog_item__name", "source_name", "source_title",
        "source_url", "evidence_text",
    )
    readonly_fields = ("created_at",)
    ordering = ("-created_at",)
    list_per_page = 25
    list_select_related = ("catalog_item", "discovery_run")

    fieldsets = (
        ("İlişkili Kayıtlar", {
            "fields": ("catalog_item", "discovery_run")
        }),
        ("Kaynak Bilgileri", {
            "fields": (
                "source_type", "source_name", "source_url", "source_title",
            )
        }),
        ("Kanıt Bilgileri", {
            "fields": (
                "evidence_type", "supports_criterion",
                "evidence_text", "observed_data",
            )
        }),
        ("Güvenilirlik", {
            "fields": (
                "reliability_score", "evidence_confidence", "collected_at",
            )
        }),
        ("Sistem Bilgileri", {
            "fields": ("created_at",)
        }),
    )


@admin.register(DiscoveryCandidateReview)
class DiscoveryCandidateReviewAdmin(admin.ModelAdmin):
    action_form = CandidateReviewActionForm

    list_display = (
        "id",
        "matched_catalog_item",
        "match_confidence",
        "status",
        "discovery_run",
        "created_at",
        "reviewed_at",
    )

    list_filter = (
        "status",
        "discovery_run",
    )

    search_fields = (
        "candidate_snapshot",
        "matched_catalog_item__name",
        "match_reason",
        "review_note",
    )

    readonly_fields = (
        "discovery_run",
        "matched_catalog_item",
        "candidate_snapshot",
        "match_confidence",
        "match_reason",
        "status",
        "review_note",
        "reviewed_at",
        "created_at",
    )

    list_select_related = (
        "discovery_run",
        "matched_catalog_item",
    )

    ordering = ("-created_at",)
    list_per_page = 25

    actions = (
        "approve_candidate_reviews",
        "reject_candidate_reviews",
    )

    fieldsets = (
        ("Aday ve eşleşme bilgileri", {
            "fields": (
                "discovery_run",
                "matched_catalog_item",
                "candidate_snapshot",
                "match_confidence",
                "match_reason",
            )
        }),
        ("Yönetici incelemesi", {
            "fields": (
                "status",
                "review_note",
                "reviewed_at",
            )
        }),
        ("Sistem bilgileri", {
            "fields": ("created_at",)
        }),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def _run_candidate_review(self, request, queryset, decision):
        review_note = (
            request.POST.get("review_note") or ""
        ).strip()

        if decision == "reject" and not review_note:
            self.message_user(
                request,
                (
                    "Ret işlemi için inceleme gerekçesi zorunludur. "
                    "İşlemi tekrar deneyip gerekçeyi girin."
                ),
                level=messages.ERROR,
            )
            return

        succeeded = 0
        failed = 0
        evidence_created = 0

        for review in queryset.order_by("pk").iterator():
            try:
                if decision == "approve":
                    result = approve_candidate_review(
                        review=review,
                        review_note=review_note,
                    )
                    evidence_created += result.evidence_created_count

                else:
                    reject_candidate_review(
                        review=review,
                        review_note=review_note,
                    )

                succeeded += 1

            except ValidationError as exc:
                failed += 1

                self.message_user(
                    request,
                    (
                        f"Aday incelemesi #{review.pk}: "
                        f"{'; '.join(exc.messages)}"
                    ),
                    level=messages.ERROR,
                )

        if decision == "approve":
            summary = (
                f"Onaylanan: {succeeded}, "
                f"Başarısız: {failed}, "
                f"Oluşturulan kanıt: {evidence_created}."
            )
        else:
            summary = (
                f"Reddedilen: {succeeded}, "
                f"Başarısız: {failed}."
            )

        self.message_user(
            request,
            summary,
            level=(
                messages.SUCCESS
                if not failed
                else messages.WARNING
            ),
        )

    @admin.action(description="Seçilen aday eşleşmelerini ONAYLA")
    def approve_candidate_reviews(self, request, queryset):
        self._run_candidate_review(
            request,
            queryset,
            "approve",
        )

    @admin.action(description="Seçilen aday eşleşmelerini REDDET")
    def reject_candidate_reviews(self, request, queryset):
        self._run_candidate_review(
            request,
            queryset,
            "reject",
        )


@admin.register(DiscoverySourceResult)
class DiscoverySourceResultAdmin(admin.ModelAdmin):
    list_display = (
        "source_title", "provider", "source_type", "relevance_score",
        "reliability_score", "status", "collected_at",
    )
    list_filter = ("provider", "source_type", "status")
    search_fields = (
        "source_title", "source_url", "search_query", "content",
    )
    readonly_fields = ("created_at", "collected_at", "raw_data")
    list_select_related = ("discovery_run",)
    ordering = ("-collected_at",)
    list_per_page = 25

    fieldsets = (
        ("Keşif ve Kaynak Bilgileri", {
            "fields": (
                "discovery_run", "provider", "search_query",
                "source_title", "source_url", "content", "provider_score",
            )
        }),
        ("Kaynak Değerlendirmesi", {
            "fields": (
                "source_type", "relevance_score", "reliability_score",
                "evaluation_details", "status", "processing_note",
            )
        }),
        ("Ham Veri ve Sistem Bilgileri", {
            "fields": ("raw_data", "collected_at", "created_at"),
            "classes": ("collapse",),
        }),
    )


@admin.register(ContentDraft)
class ContentDraftAdmin(admin.ModelAdmin):
    action_form = ContentDraftReviewActionForm
    actions = ("approve_content_drafts", "reject_content_drafts", "request_content_revisions")

    list_display = ("id", "get_subject", "version", "status", "generation_model", "created_at")
    list_filter = ("status", "discovery_run")
    search_fields = ("story", "legends", "why_visit", "visitor_tips", "discovery_run__name", "catalog_item__name")
    readonly_fields = ("status", "review_note", "reviewed_at", "created_at", "updated_at")
    list_select_related = ("discovery_run", "catalog_item")
    ordering = ("-created_at",)
    list_per_page = 25

    fieldsets = (
        ("İçerik İlişkileri", {"fields": ("discovery_run", "catalog_item", "version", "status")}),
        ("Üretilen İçerikler", {"fields": ("story", "legends", "why_visit", "visitor_tips")}),
        ("Kaynak ve Üretim Bilgileri", {"fields": ("source_references", "generation_model", "prompt_version")}),
        ("Yönetici İncelemesi", {"fields": ("review_note", "reviewed_at")}),
        ("Sistem Bilgileri", {"fields": ("created_at", "updated_at")}),
    )

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj and obj.status != ContentDraft.Status.PENDING_REVIEW:
            fields.extend([
                "story", "legends", "why_visit", "visitor_tips",
                "source_references", "generation_model", "prompt_version",
                "discovery_run", "catalog_item", "version",
            ])
        return tuple(fields)

    def _apply_review(self, request, queryset, decision):
        from apps.catalog.services.content_review_service import review_content_draft
        note = (request.POST.get("review_note") or "").strip()
        succeeded = failed = 0
        for draft in queryset.order_by("pk").iterator():
            try:
                review_content_draft(
                    content_draft=draft, reviewed_by=request.user,
                    decision=decision, review_note=note,
                )
                succeeded += 1
            except (ValidationError, ValueError, TypeError) as exc:
                failed += 1
                self.message_user(request, f"Taslak #{draft.pk}: {exc}", level=messages.ERROR)
        self.message_user(
            request, f"İncelenen: {succeeded}, başarısız: {failed}.",
            level=messages.WARNING if failed else messages.SUCCESS,
        )

    @admin.action(description="Seçilen içerik taslaklarını onayla")
    def approve_content_drafts(self, request, queryset):
        from apps.catalog.models import ContentDraftReview
        self._apply_review(request, queryset, ContentDraftReview.Decision.APPROVED)

    @admin.action(description="Seçilen içerik taslaklarını reddet")
    def reject_content_drafts(self, request, queryset):
        from apps.catalog.models import ContentDraftReview
        self._apply_review(request, queryset, ContentDraftReview.Decision.REJECTED)

    @admin.action(description="Seçilen içerikler için revizyon iste")
    def request_content_revisions(self, request, queryset):
        from apps.catalog.models import ContentDraftReview
        self._apply_review(request, queryset, ContentDraftReview.Decision.CHANGES_REQUESTED)

    @admin.display(description="İçerik konusu")
    def get_subject(self, obj):
        return obj.catalog_item.name if obj.catalog_item else obj.discovery_run.name


@admin.register(ContentDraftReview)
class ContentDraftReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "content_draft", "decision", "reviewed_by", "created_at")
    list_filter = ("decision", "created_at")
    search_fields = ("content_draft__discovery_run__name", "content_draft__catalog_item__name", "reviewed_by__username", "review_note")
    list_select_related = ("content_draft", "reviewed_by")
    ordering = ("-created_at",)
    readonly_fields = ("content_draft", "reviewed_by", "decision", "review_note", "content_snapshot", "created_at")
    fields = readonly_fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ============================================================
# IMAGE SEARCH
# ============================================================

@admin.register(ImageSearchRun)
class ImageSearchRunAdmin(admin.ModelAdmin):
    list_display = (
        "id", "discovery_run", "catalog_item", "provider",
        "search_query", "status", "results_count", "created_at",
    )
    list_filter = ("provider", "status", "created_at")
    search_fields = (
        "search_query", "discovery_run__name",
        "catalog_item__name", "error_message",
    )
    readonly_fields = (
        "results_count", "started_at", "completed_at",
        "created_at", "updated_at",
    )
    list_select_related = ("discovery_run", "catalog_item")
    ordering = ("-created_at",)
    list_per_page = 25
    actions = ("start_wikimedia_search",)

    fieldsets = (
        ("Arama Bilgileri", {
            "fields": (
                "discovery_run", "catalog_item", "provider",
                "search_query", "requested_count",
            )
        }),
        ("Çalışma Durumu", {
            "fields": (
                "status", "results_count", "error_message",
                "started_at", "completed_at",
            )
        }),
        ("Sistem Bilgileri", {
            "fields": ("created_at", "updated_at")
        }),
    )

    @admin.action(description="Seçilen kayıtlar için Wikimedia aramasını başlat")
    def start_wikimedia_search(self, request, queryset):
        succeeded = failed = skipped = 0

        for search_run in queryset.order_by("pk").iterator():
            if search_run.provider != ImageSearchRun.Provider.WIKIMEDIA:
                skipped += 1
                continue

            if search_run.status == ImageSearchRun.Status.RUNNING:
                skipped += 1
                continue

            try:
                run_wikimedia_image_search(search_run)
                succeeded += 1
            except Exception:
                failed += 1

        summary = (
            f"Tamamlanan: {succeeded}, "
            f"Başarısız: {failed}, Atlanan: {skipped}."
        )

        self.message_user(
            request,
            summary,
            level=messages.WARNING if failed or skipped else messages.SUCCESS,
        )


# ============================================================
# IMAGE CANDIDATES
# ============================================================

@admin.register(ImageCandidate)
class ImageCandidateAdmin(admin.ModelAdmin):
    action_form = CopyrightReviewActionForm

    list_display = (
        "id", "get_thumbnail", "title", "photographer_name",
        "get_provider", "license_name", "get_policy_decision",
        "commercial_use_allowed", "copyright_status", "selected_for_use",
        "get_download_status", "get_export_eligibility",
    )
    list_display_links = ("id", "title")

    list_filter = (
        "copyright_status", "selected_for_use",
        "commercial_use_allowed", "modification_allowed",
        "attribution_required", "search_run__provider",
        "license_policy_evaluations__decision",
    )

    search_fields = (
        "title", "photographer_name", "rights_holder",
        "license_name", "license_code", "provider_image_id",
        "source_page_url", "search_run__search_query",
        "search_run__discovery_run__name",
    )

    readonly_fields = (
        "image_file",
        "get_image_preview",
        "created_at",
        "updated_at",
        "get_export_eligibility",
        "get_policy_decision",
        "get_policy_version",
        "get_policy_reasons",
        "image_url",
        "thumbnail_url",
        "source_page_url",
        "title",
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
        "rights_evidence",
        "rights_checked_at",
        "copyright_status",
        "copyright_review_note",
        "copyright_reviewed_at",
        "width",
        "height",
        "file_format",
        "file_hash_sha256",
        "raw_provider_data",
        "search_run",
        "provider_image_id",
    )

    list_select_related = ("search_run", "search_run__discovery_run")
    ordering = ("-created_at",)
    list_per_page = 25

    actions = (
        "evaluate_license_policy",
        "approve_copyright",
        "reject_copyright",
    )

    fieldsets = (
        ("Arama ve Kaynak Bilgileri", {
            "fields": (
                "search_run", "provider_image_id", "title",
                "image_url", "thumbnail_url", "source_page_url",
            )
        }),
        ("İndirilen Görsel", {
            "fields": ("get_image_preview", "image_file")
        }),
        ("Fotoğrafçı ve Lisans Bilgileri", {
            "fields": (
                "photographer_name", "rights_holder",
                "license_code", "license_name", "license_url",
                "commercial_use_allowed", "modification_allowed",
                "attribution_required", "attribution_text",
                "permission_evidence_url",
            )
        }),
        ("Merkezi Lisans Politikası Değerlendirmesi", {
            "fields": (
                "get_policy_decision",
                "get_policy_version",
                "get_policy_reasons",
            )
        }),
        ("Telif Kanıtları ve İnsan İncelemesi", {
            "fields": (
                "rights_evidence", "rights_checked_at",
                "copyright_status", "copyright_review_note",
                "copyright_reviewed_at", "get_export_eligibility",
            )
        }),
        ("Görsel Teknik Bilgileri", {
            "fields": (
                "width", "height", "file_format", "file_hash_sha256",
            )
        }),
        ("Puanlama ve Kullanım", {
            "fields": (
                "match_score", "quality_score",
                "selected_for_use", "image_role", "display_order",
            )
        }),
        ("Ham Sağlayıcı Verisi", {
            "fields": ("raw_provider_data",),
            "classes": ("collapse",),
        }),
        ("Sistem Bilgileri", {
            "fields": ("created_at", "updated_at")
        }),
    )

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset.prefetch_related("license_policy_evaluations")

    def _latest_policy_evaluation(self, obj):
        evaluations = list(obj.license_policy_evaluations.all())
        if not evaluations:
            return None
        return max(
            evaluations,
            key=lambda evaluation: (evaluation.created_at, evaluation.pk),
        )

    @admin.action(description="Seçilen görsellerin lisans politikasını değerlendir")
    def evaluate_license_policy(self, request, queryset):
        succeeded = failed = 0

        for candidate in queryset.order_by("pk").iterator():
            try:
                evaluate_and_record_license_policy(candidate)
                succeeded += 1
            except (ValidationError, ValueError, TypeError) as exc:
                failed += 1
                self.message_user(
                    request,
                    f"Görsel #{candidate.pk}: {exc}",
                    level=messages.ERROR,
                )

        self.message_user(
            request,
            f"Değerlendirilen: {succeeded}, başarısız: {failed}. "
            "Bu işlem insan telif onayı vermemiştir.",
            level=messages.SUCCESS if not failed else messages.WARNING,
        )

    # Adayların toplu silinmesini engelle.
    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    # Tekil aday silme işlemini de engelle.
    def has_delete_permission(self, request, obj=None):
        return False

    def _run_copyright_review(self, request, queryset, decision):
        review_note = (request.POST.get("review_note") or "").strip()

        if (
            decision == ImageCopyrightReview.Decision.REJECTED
            and not review_note
        ):
            self.message_user(
                request,
                "Ret işlemi için telif inceleme gerekçesi zorunludur. "
                "İşlemi tekrar deneyip gerekçeyi girin.",
                level=messages.ERROR,
            )
            return

        succeeded = failed = 0

        for candidate in queryset.order_by("pk").iterator():
            try:
                review_image_copyright(
                    image_candidate=candidate,
                    reviewed_by=request.user,
                    decision=decision,
                    review_note=review_note,
                )
                succeeded += 1

            except ValidationError as exc:
                failed += 1
                self.message_user(
                    request,
                    f"Görsel #{candidate.pk}: {'; '.join(exc.messages)}",
                    level=messages.ERROR,
                )

        if decision == ImageCopyrightReview.Decision.APPROVED:
            action_label = "Onaylanan"
        else:
            action_label = "Reddedilen"

        self.message_user(
            request,
            f"{action_label}: {succeeded}, başarısız: {failed}.",
            level=messages.SUCCESS if not failed else messages.WARNING,
        )

    @admin.action(description="Seçilen görsellerin telifini ONAYLA")
    def approve_copyright(self, request, queryset):
        self._run_copyright_review(
            request,
            queryset,
            ImageCopyrightReview.Decision.APPROVED,
        )

    @admin.action(description="Seçilen görsellerin telifini REDDET")
    def reject_copyright(self, request, queryset):
        self._run_copyright_review(
            request,
            queryset,
            ImageCopyrightReview.Decision.REJECTED,
        )

    @admin.display(description="Lisans politikası")
    def get_policy_decision(self, obj):
        evaluation = self._latest_policy_evaluation(obj)

        if evaluation is None:
            return "Henüz değerlendirilmedi"

        labels = {
            ImageLicensePolicyEvaluation.Decision.ACCEPT: "ACCEPT",
            ImageLicensePolicyEvaluation.Decision.REVIEW: "REVIEW",
            ImageLicensePolicyEvaluation.Decision.REJECT: "REJECT",
        }

        return labels.get(evaluation.decision, evaluation.decision)

    @admin.display(description="Politika sürümü")
    def get_policy_version(self, obj):
        evaluation = self._latest_policy_evaluation(obj)
        return evaluation.policy_version if evaluation else "—"

    @admin.display(description="Politika gerekçeleri")
    def get_policy_reasons(self, obj):
        evaluation = self._latest_policy_evaluation(obj)

        if evaluation is None:
            return "Henüz değerlendirme kaydı yok."

        return "\n".join(
            f"• {reason}"
            for reason in evaluation.reasons
        ) or "Gerekçe kaydedilmemiş."

    @admin.display(description="Sağlayıcı")
    def get_provider(self, obj):
        return obj.search_run.get_provider_display()

    @admin.display(description="Önizleme")
    def get_thumbnail(self, obj):
        if not obj.image_file:
            return "—"

        try:
            image_url = obj.image_file.url
        except ValueError:
            return "—"

        return format_html(
            '<img src="{}" width="64" height="48" '
            'style="object-fit: contain; border-radius: 4px;" />',
            image_url,
        )

    @admin.display(description="İndirilen Görsel")
    def get_image_preview(self, obj):
        if not obj.image_file:
            return "Henüz indirilmedi."

        try:
            image_url = obj.image_file.url
        except ValueError:
            return "Dosya yolu bulunamadı."

        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer">'
            '<img src="{}" style="max-width: 600px; max-height: 400px; '
            'object-fit: contain;" /><br>Orijinal görseli aç</a>',
            image_url,
            image_url,
        )

    @admin.display(description="İndirildi", boolean=True)
    def get_download_status(self, obj):
        return bool(obj.image_file)

    @admin.display(description="Dışa Aktarım Uygunluğu", boolean=True)
    def get_export_eligibility(self, obj):
        return obj.is_eligible_for_export


# ============================================================
# IMMUTABLE COPYRIGHT REVIEW HISTORY
# ============================================================

@admin.register(ImageCopyrightReview)
class ImageCopyrightReviewAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "image_candidate",
        "decision",
        "reviewed_by",
        "created_at",
    )
    list_filter = ("decision", "created_at")
    search_fields = (
        "image_candidate__title",
        "image_candidate__provider_image_id",
        "reviewed_by__username",
        "review_note",
    )
    list_select_related = ("image_candidate", "reviewed_by")
    ordering = ("-created_at",)

    readonly_fields = (
        "image_candidate",
        "reviewed_by",
        "decision",
        "commercial_use_allowed",
        "modification_allowed",
        "attribution_required",
        "attribution_text",
        "license_code",
        "license_name",
        "license_url",
        "source_page_url",
        "permission_evidence_url",
        "metadata_snapshot",
        "review_note",
        "created_at",
    )

    fields = readonly_fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ============================================================
# IMMUTABLE LICENSE POLICY EVALUATION HISTORY
# ============================================================

@admin.register(ImageLicensePolicyEvaluation)
class ImageLicensePolicyEvaluationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "image_candidate",
        "decision",
        "policy_code",
        "policy_version",
        "created_at",
    )
    list_filter = (
        "decision",
        "policy_version",
        "created_at",
    )
    search_fields = (
        "image_candidate__title",
        "image_candidate__provider_image_id",
        "policy_code",
    )
    list_select_related = ("image_candidate",)
    ordering = ("-created_at",)
    list_per_page = 50

    readonly_fields = (
        "image_candidate",
        "policy_code",
        "policy_version",
        "decision",
        "commercial_use_allowed",
        "modification_allowed",
        "attribution_required",
        "reasons",
        "metadata_snapshot",
        "created_at",
    )

    fields = readonly_fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OrchestratorWorkflow)
class OrchestratorWorkflowAdmin(admin.ModelAdmin):
    action_form = OrchestratorWorkflowReviewActionForm
    actions = ("approve_workflows", "reject_workflows", "request_workflow_revisions")

    list_display = ("workflow_id", "discovery_run", "status", "current_stage", "started_at")
    list_filter = ("status", "current_stage")
    search_fields = ("workflow_id", "discovery_run__name", "requested_by")
    list_select_related = ("discovery_run",)
    readonly_fields = (
        "workflow_id", "discovery_run", "requested_by", "status",
        "current_stage", "iteration", "max_iterations", "include_images",
        "catalog_item_ids", "agent_results", "transitions", "human_review",
        "last_error", "started_at", "finished_at", "updated_at",
    )
    fields = readonly_fields

    def _apply_workflow_review(self, request, queryset, decision):
        from apps.catalog.services.orchestrator_review_service import (
            review_orchestrator_workflow,
        )
        note = (request.POST.get("review_note") or "").strip()
        succeeded = failed = 0
        for workflow in queryset.order_by("pk").iterator():
            try:
                review_orchestrator_workflow(
                    workflow=workflow,
                    reviewed_by=request.user,
                    decision=decision,
                    review_note=note,
                )
                succeeded += 1
            except (ValidationError, ValueError, TypeError) as exc:
                failed += 1
                self.message_user(
                    request, f"Workflow #{workflow.pk}: {exc}",
                    level=messages.ERROR,
                )
        self.message_user(
            request, f"İncelenen: {succeeded}, başarısız: {failed}.",
            level=messages.WARNING if failed else messages.SUCCESS,
        )

    @admin.action(description="Seçilen workflow kayıtlarını onayla")
    def approve_workflows(self, request, queryset):
        from apps.catalog.models import OrchestratorWorkflowReview
        self._apply_workflow_review(
            request, queryset, OrchestratorWorkflowReview.Decision.APPROVED
        )

    @admin.action(description="Seçilen workflow kayıtlarını reddet")
    def reject_workflows(self, request, queryset):
        from apps.catalog.models import OrchestratorWorkflowReview
        self._apply_workflow_review(
            request, queryset, OrchestratorWorkflowReview.Decision.REJECTED
        )

    @admin.action(description="Seçilen workflow kayıtları için revizyon iste")
    def request_workflow_revisions(self, request, queryset):
        from apps.catalog.models import OrchestratorWorkflowReview
        self._apply_workflow_review(
            request, queryset,
            OrchestratorWorkflowReview.Decision.CHANGES_REQUESTED,
        )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OrchestratorWorkflowReview)
class OrchestratorWorkflowReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "workflow", "decision", "reviewed_by", "created_at")
    list_filter = ("decision", "created_at")
    search_fields = ("workflow__workflow_id", "reviewed_by__username", "review_note")
    list_select_related = ("workflow", "reviewed_by")
    ordering = ("-created_at",)
    readonly_fields = (
        "workflow", "reviewed_by", "decision", "review_note",
        "request_snapshot", "created_at",
    )
    fields = readonly_fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

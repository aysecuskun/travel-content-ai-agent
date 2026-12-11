# Orchestrator Agent

**Document Version:** 1.2.0  
**Agent Version:** 0.6.0  
**Status:** Implemented — durable checkpoints, unexpected-error quarantine, stale-workflow recovery, Candidate Review continuation and bounded Content REWORK  
**Last Updated:** 2026-12-09

---

# PART 1 — ENGLISH

## 1. Purpose and boundaries

The Orchestrator coordinates the existing Research, Content, Image, Copyright and Quality Agents. It owns workflow sequencing and workflow-level safety gates; specialist agents retain their domain logic.

The Orchestrator does not:
- approve candidate matches on behalf of a human;
- approve ContentDraft records;
- grant image publication rights;
- publish content;
- automatically replay unsupported specialist-agent routes.

Publication authorization is permanently false in the workflow result contract.

## 2. Current execution path

For destination discovery, the current path is:

1. Research Agent
2. Candidate Review gate
3. Content Agent
4. Optional Image Agent
5. Copyright Agent for image evidence packages
6. Quality Agent
7. Human Review

If any Candidate Review for the DiscoveryRun is still PENDING, the Orchestrator stops before Content, Image and Quality. This is a workflow-wide gate, including when other candidates from the same research run were successfully created.

Image processing is skipped when `include_images=False`. Copyright assessment is only called for image candidates that contain an evidence package. Missing evidence packages and specialist failures are recorded as failed agent executions.

## 3. Durable workflow state

Each invocation creates an `OrchestratorWorkflow` database record containing:

- stable workflow UUID and DiscoveryRun relation;
- requester and workflow options;
- status, current stage, iteration and iteration limit;
- persisted CatalogItem IDs;
- serialized agent execution results and stage transitions;
- human-review request and last error;
- start, update and finish timestamps.

The workflow is checkpointed after Research, at stage boundaries, after each Content execution, after each Image/Copyright item, and after each Quality execution. A process interruption therefore retains the last completed agent results and the last known stage. Candidate-review pauses are persisted as `WAITING_FOR_REVIEW`.

Transient Tavily Search and Extract calls use a shared bounded retry policy: at most three attempts (initial call plus two retries), exponential delays of 0.5 and 1.0 seconds, and retries only for recognized transient connection, timeout, rate-limit, and server errors. Permanent client/validation errors are not retried. OpenAI SDK retries are configured separately with `max_retries=2` and a 45-second request timeout. Retries occur at the individual API-call boundary; the complete agent or workflow is never replayed automatically.

Unexpected exceptions escaping the specialist-agent boundaries are logged and, when a workflow record is already active, persisted as an `ERROR` transition to `WAITING_FOR_REVIEW`. The latest checkpoint, agent results, catalog item IDs and transition history are retained. The exception is not retried and no agent is replayed automatically.

Stale `RUNNING` workflows can also be handled through `recover_stale_workflows(stale_before=..., batch_size=...)`. Recovery must only be invoked after confirming that the worker process is no longer active; a long-running but healthy agent call can otherwise look stale. It moves stale records to `WAITING_FOR_REVIEW`, preserves the last checkpoint and history, and records the actual previous stage and reason for human inspection. It deliberately does not replay any agent: an interruption can occur after an external side effect but before its result is saved, so blind replay could create duplicate research runs, image searches, or drafts. This is quarantine, not automatic crash-resume.

There is no generic approve/reject/restart/resume API for arbitrary interrupted workflows. Human review requires manual inspection and reconciliation of possible side effects. The only implemented continuation method is scoped to the Candidate Review gate. No global idempotency guarantee is claimed.

## 4. Candidate Review continuation

Use `Orchestrator.resume_after_candidate_reviews(workflow_id, request)` to continue a workflow paused specifically at the Candidate Review gate.

Continuation rules:

- The workflow must exist and belong to the DiscoveryRun in the request.
- The stored workflow must be `WAITING_FOR_REVIEW` and its persisted review reason must identify the Candidate Review gate.
- Every Candidate Review for that DiscoveryRun must be resolved; any remaining PENDING review blocks continuation.
- The request's `max_iterations` and `include_images` values must match the original workflow.
- The workflow is claimed with a conditional status update so a second caller cannot resume the same paused record.
- Research is not rerun. Previously persisted CatalogItems and the matched CatalogItems of approved reviews are loaded and passed into the downstream stages.
- Rejected candidate reviews do not add their matched CatalogItem to the continuation set.

A workflow paused for another reason, such as an empty research result or a final content review, cannot be resumed through this Candidate Review continuation method.

## 5. Quality decision handling

The Quality Agent assessment is translated through `decide_quality_outcome`. The resulting action, human-review requirement, routes and directives are included in the persisted Quality Agent execution output.

Current behavior:
- PASS proceeds to Human Review; it does not approve publication.
- REVIEW proceeds to Human Review.
- FAIL stops the workflow, records a failed terminal state and requests human review.
- REWORK routes targeting only Content Agent are executed with the structured feedback included in the generation prompt. The new draft is persisted as a new version and reassessed by Quality Agent.
- Rework is bounded by max_iterations. When the limit is reached, the workflow is escalated to Human Review.
- Routes targeting Research or other unsupported agents are not blindly replayed; they are escalated to Human Review. Research Agent is a one-shot discovery operation and is not rerun as a correction shortcut.

## 6. Human review and publication safety

ContentDraft records remain `pending_review`. A successful quality assessment does not change their status. Image copyright recommendations do not authorize publication. All WorkflowResult instances retain `publication_allowed=False`.

## 7. Tests

The Orchestrator test suite covers:
- stage sequencing and safe stopping after Research failure;
- unexpected Orchestrator exceptions being logged and quarantined with the last checkpoint preserved;
- empty research and failed content handling;
- multiple CatalogItems and specialist failures;
- Image Agent run identity, status, counter and candidate metadata validation before Copyright Agent receives any result;
- Content Agent source-ID type, positivity and uniqueness validation;
- image evidence-package transfer to Copyright Agent;
- pending Candidate Review blocking downstream agents;
- durable workflow snapshot creation;
- resume rejection while reviews remain pending;
- continuation after all reviews are resolved;
- rejection of a resume request associated with another DiscoveryRun;
- no Research rerun during continuation;
- ContentDraft remaining pending review;
- a real-agent end-to-end path from source collection through candidate/evidence persistence, content generation and deterministic quality assessment;
- Quality FAIL stopping the workflow;
- Content-targeted REWORK generating a new draft and triggering reassessment.

Run the focused tests:

```bash
python manage.py test apps.catalog.services.test_api_retry apps.catalog.services.test_orchestrator apps.catalog.services.test_orchestrator_integration apps.catalog.services.test_orchestrator_candidate_review apps.catalog.services.test_orchestrator_resume apps.catalog.services.test_orchestrator_quality_integration apps.catalog.services.test_orchestrator_quality_routing apps.catalog.services.test_orchestrator_workflow_recovery apps.catalog.services.test_orchestrator_end_to_end
```

Then run the full catalog suite:

```bash
python manage.py test apps.catalog
```

A successful local test run is required before treating a new implementation commit as verified.

---

# PART 2 — TÜRKÇE

## 1. Amaç ve sınırlar

Orchestrator; mevcut Research, Content, Image, Copyright ve Quality ajanlarının sırasını ve iş akışı güvenlik kapılarını yönetir. Ajanların kendi alanlarındaki iş mantığı ilgili uzman ajanda kalır.

Orchestrator:
- insan yerine aday eşleşmesi onaylamaz;
- ContentDraft kayıtlarını onaylamaz;
- görseller için yayın hakkı vermez;
- içerik yayınlamaz;
- desteklenmeyen uzman ajan rotalarını otomatik olarak tekrar çalıştırmaz.

WorkflowResult sözleşmesinde yayın izni daima `False` değerindedir.

## 2. Güncel çalışma sırası

Destinasyon keşfi için güncel akış:

1. Research Agent
2. Candidate Review onay kapısı
3. Content Agent
4. İsteğe bağlı Image Agent
5. Kanıt paketi bulunan görsel adayları için Copyright Agent
6. Quality Agent
7. Human Review

DiscoveryRun kapsamındaki tek bir Candidate Review bile PENDING durumundaysa Orchestrator Content, Image ve Quality aşamalarına geçmez. Aynı araştırmada başka adaylar başarıyla oluşturulmuş olsa bile bu kapı tüm iş akışına uygulanır.

`include_images=False` ise görsel aşaması atlanır. Copyright Agent yalnızca kanıt paketi bulunan görsel adayları için çağrılır. Kanıt paketi eksik adaylar ve uzman ajan hataları başarısız ajan çalışması olarak kaydedilir.

## 3. Kalıcı workflow durumu

Her Orchestrator çalışması veritabanında bir `OrchestratorWorkflow` kaydı oluşturur. Bu kayıt şunları saklar:

- sabit workflow UUID ve DiscoveryRun ilişkisi;
- isteği başlatan kişi ve workflow ayarları;
- durum, mevcut aşama, yineleme ve yineleme sınırı;
- işleme alınan CatalogItem kimlikleri;
- serileştirilmiş ajan sonuçları ve aşama geçişleri;
- insan inceleme isteği ve son hata;
- başlangıç, güncelleme ve bitiş zamanları.

Research tamamlandığında, aşama sınırlarında, her Content çalışmasından sonra, her Image/Copyright öğesinden sonra ve her Quality değerlendirmesinden sonra workflow checkpoint'i veritabanına yazılır. Böylece süreç kesilirse son tamamlanan ajan sonuçları ve bilinen son aşama korunur. Beklenmeyen çalışma zamanı hataları, aktif workflow kaydı mevcutsa son checkpoint ve geçmiş korunarak `WAITING_FOR_REVIEW` durumuna aktarılır. Candidate Review nedeniyle duraklayan workflow da aynı şekilde saklanır.

Tavily Search ve Extract çağrıları ortak ve sınırlı bir yeniden deneme politikası kullanır: ilk çağrı dahil en fazla üç deneme, 0,5 ve 1,0 saniyelik artan beklemeler; yalnızca tanınan geçici bağlantı, zaman aşımı, hız sınırı ve sunucu hataları yeniden denenir. Kalıcı istemci/doğrulama hataları tekrarlanmaz. OpenAI SDK için ayrıca `max_retries=2` ve 45 saniyelik istek zaman aşımı yapılandırılmıştır. Yeniden deneme tek API çağrısı sınırındadır; ajan veya workflow bütünü otomatik tekrarlanmaz.

Worker sürecinin artık çalışmadığı doğrulandıktan sonra `recover_stale_workflows(stale_before=..., batch_size=...)` ile eski `RUNNING` kayıtları güvenli biçimde `WAITING_FOR_REVIEW` durumuna alınabilir. Uzun süren ancak sağlıklı bir ajan çağrısı da eski görünebileceğinden bu kontrol aktif worker'lar üzerinde çalıştırılmamalıdır. Son checkpoint korunur ve önceki gerçek aşama ile kesinti nedeni insan incelemesi için kaydedilir. Bu işlem ajanları otomatik yeniden çalıştırmaz. Çünkü harici bir yan etki gerçekleşip sonucu kaydedilmeden kesinti yaşanmış olabilir; körlemesine tekrar Research, görsel araması veya içerik taslağı kopyaları oluşturabilir. Bu mekanizma otomatik crash-resume değil, güvenli karantinaya almadır.

Genel workflow'lar için onaylama, reddetme, yeniden başlatma veya kaldığı yerden devam ettirme API'si yoktur; insan incelemesi olası yan etkilerin manuel uzlaştırılmasını gerektirir. Yalnızca Candidate Review kapısı için özel devam metodu vardır. Sistem genelinde mükerrer çalıştırmayı engelleyen global bir idempotency garantisi verilmez.

## 4. Candidate Review sonrasında devam

Candidate Review kapısında bekleyen workflow'u devam ettirmek için:

`Orchestrator.resume_after_candidate_reviews(workflow_id, request)`

kurumsal olmayan servis API'si kullanılır.

Devam koşulları:

- Workflow kaydı bulunmalı ve istekteki DiscoveryRun ile aynı olmalıdır.
- Kayıt `WAITING_FOR_REVIEW` durumunda olmalı ve insan inceleme nedeni Candidate Review kapısını göstermelidir.
- İlgili DiscoveryRun kapsamındaki bütün Candidate Review kayıtları sonuçlanmış olmalıdır. Tek bir PENDING kayıt bile devamı engeller.
- İstekteki `max_iterations` ve `include_images` değerleri ilk çalıştırmadaki ayarlarla aynı olmalıdır.
- Workflow koşullu durum güncellemesiyle sahiplenilir; aynı bekleyen workflow ikinci kez eşzamanlı devam ettirilemez.
- Research yeniden çalıştırılmaz. Önceden kaydedilen CatalogItem kayıtları ve onaylanan eşleşmelerin CatalogItem kayıtları yüklenerek sonraki aşamalara aktarılır.
- Reddedilen incelemelerin eşleşen CatalogItem kayıtları devam setine eklenmez.

Boş araştırma sonucu veya son içerik incelemesi gibi başka bir nedenle bekleyen workflow bu Candidate Review devam metodu ile başlatılamaz.

## 5. Quality kararlarının işlenmesi

Quality Agent değerlendirmesi `decide_quality_outcome` üzerinden Orchestrator kararına çevrilir. Karar aksiyonu, insan incelemesi gereksinimi, rotalar ve direktifler Quality Agent çalışma çıktısına kaydedilir.

Güncel davranış:

- PASS sonucu Human Review aşamasına gider; yayın onayı değildir.
- REVIEW sonucu Human Review aşamasına gider.
- FAIL iş akışını durdurur, başarısız terminal durumunu kaydeder ve insan incelemesi ister.
- Yalnızca Content Agent'ı hedefleyen REWORK rotaları yapılandırılmış geri bildirimle çalıştırılır. Yeni taslak yeni bir sürüm olarak kaydedilir ve Quality Agent tarafından yeniden değerlendirilir.
- Yeniden çalışma max_iterations ile sınırlandırılır. Sınır dolduğunda süreç Human Review aşamasına bırakılır.
- Research veya henüz desteklenmeyen diğer ajanları hedefleyen rotalar körlemesine yeniden çalıştırılmaz; Human Review aşamasına aktarılır. Research Agent tek seferlik keşif yaptığı için düzeltme amacıyla tekrar başlatılmaz.

## 6. İnsan incelemesi ve yayın güvenliği

ContentDraft kayıtları `pending_review` durumunda kalır. Başarılı Quality değerlendirmesi taslak durumunu değiştirmez. Copyright önerileri yayın izni oluşturmaz. Bütün WorkflowResult nesnelerinde `publication_allowed=False` korunur.

## 7. Testler

Orchestrator testleri şu alanları kapsar:
- aşama sıralaması ve Research hatasında güvenli duruş;
- boş araştırma ve başarısız içerik üretimi;
- birden fazla CatalogItem ve uzman ajan hataları;
- Image Agent çalışma kimliği, durum, sayaç ve aday metadata doğrulaması;
- Content Agent kaynak kimliklerinin tür, pozitiflik ve benzersizlik doğrulaması;
- Image kanıt paketinin Copyright Agent'a aktarılması;
- PENDING Candidate Review durumunda sonraki ajanların durdurulması;
- her ajan aşamasından sonra kalıcı checkpoint kaydı;
- beklenmeyen workflow hatalarının son checkpoint ve geçmiş korunarak insan incelemesine aktarılması;
- yarım kalan RUNNING workflow kayıtlarının güvenli biçimde insan incelemesine alınması, geçmişin korunması ve tekrar kurtarma çağrısının mükerrer geçiş oluşturmaması;
- incelemeler beklerken devam isteğinin reddedilmesi;
- tüm incelemeler sonuçlandıktan sonra devam;
- başka bir DiscoveryRun'a ait devam isteğinin reddedilmesi;
- devam sırasında Research Agent'ın yeniden çalıştırılmaması;
- ContentDraft durumunun inceleme bekliyor olarak kalması;
- kaynak toplama sınırından aday/kanıt kayıtlarına, içerik üretimine ve deterministik kalite değerlendirmesine kadar gerçek ajanlarla çalışan uçtan uca senaryo.

Odaklı testler:

```bash
python manage.py test apps.catalog.services.test_orchestrator apps.catalog.services.test_orchestrator_integration apps.catalog.services.test_orchestrator_candidate_review apps.catalog.services.test_orchestrator_resume apps.catalog.services.test_orchestrator_quality_integration apps.catalog.services.test_orchestrator_quality_routing apps.catalog.services.test_orchestrator_workflow_recovery apps.catalog.services.test_orchestrator_end_to_end
```

Eski RUNNING kayıtlarını örneğin 30 dakikalık eşikle güvenli incelemeye almak için:

```bash
python manage.py shell -c "from datetime import timedelta; from django.utils import timezone; from apps.catalog.services.orchestrator_workflow_store import recover_stale_workflows; print(recover_stale_workflows(stale_before=timezone.now() - timedelta(minutes=30)))"
```

Ardından tüm catalog testleri:

```bash
python manage.py test apps.catalog
```

Yeni bir uygulama commit'i ancak yerel testler başarıyla tamamlandıktan sonra doğrulanmış kabul edilmelidir.


# Project Progress Report

**Document Version:** 1.0.0  
**Last Updated:** 11 December 2026  
**Project:** Travel Content AI Agent  
**Status:** Specialist agents and destination Orchestrator implemented; documentation and public-release audit in progress

---

## 1. Project Overview

Travel Content AI Agent is an independent, provider-agnostic and extensible AI-assisted system designed to research travel destinations, generate evidence-based travel content, discover images, evaluate image-rights evidence and assess content quality.

The project follows a modular multi-agent architecture. Each specialist agent has a defined responsibility and communicates with other components through structured contracts.

The initial development scope focuses on Türkiye, with Istanbul serving as the pilot destination.

The system is designed with the following principles:

- Evidence-based research and content generation.
- Traceability of source information.
- Image-rights evidence collection and integrity verification.
- Conservative decisions when evidence is insufficient.
- Human review and approval gates.
- Separation of deterministic validation and AI-assisted operations.
- Provider independence and extensibility.
- Cost-conscious execution and controlled processing.

The public-facing travel product, Seyahat Ajandası, is a separate project and is not the same application as this agent system.

## 2. Overall Development Status

| Component | Status | Notes |
|---|---|---|
| Research / Search Agent | Implemented | Destination and source research |
| Discovery Module | Implemented | Supporting source discovery and evaluation |
| Content Agent | Implemented | Evidence-based content generation |
| Image Agent | Implemented | Image discovery and rights-evidence handoff |
| Copyright Agent | Implemented | Structured copyright risk assessment |
| Quality Agent | Implemented | Destination content quality assessment |
| Orchestrator Agent | Implemented | Durable checkpoints, unexpected-error quarantine, stale-workflow recovery, Candidate Review continuation, bounded Content rework and human-review routing |
| End-to-End Workflow | Implemented and tested | Real-agent destination path; latest user-reported full-suite run: 789 tests passed on 11 December 2026; rerun required on final release candidate |
| Creator / Photographer Registry | Future phase | Creator attribution and visibility |

**Current milestone:** Core agent and destination Orchestrator implementation is complete. The remaining milestone is release preparation: documentation consistency, complete repository/security review, final test execution, and deployment-readiness clarification.

## 3. Implemented Components

### 3.1 Research / Search Agent

The research pipeline discovers and collects information about travel destinations.

Its responsibilities include:

- Discovering potentially relevant sources.
- Collecting source information.
- Classifying source types.
- Evaluating source relevance and reliability.
- Maintaining source records and evaluation details.
- Providing research evidence for downstream content generation.

Source discovery tools are treated as discovery mechanisms, not as authoritative sources of truth.

### 3.2 Discovery Module

The Discovery Module supports the research pipeline.

It provides a structured approach to:

- Destination discovery.
- Source result management.
- Candidate evaluation.
- Duplicate-aware catalog management.
- Discovery evidence tracking.

The module is a supporting component, not a separate specialist agent.

### 3.3 Content Agent

The Content Agent generates structured travel content using collected research evidence.

Its responsibilities include:

- Consuming evaluated research sources.
- Generating destination content.
- Maintaining references to supporting sources.
- Checking evidence quotations against source content.
- Creating drafts for human review.

Generated content is not automatically approved or published.

The current content structure includes:

- Story
- Legends
- Why Visit
- Visitor Tips

### 3.4 Image Agent

The Image Agent coordinates the image discovery and evidence preparation workflow.

Its responsibilities include:

- Discovering image candidates.
- Persisting image candidate records.
- Coordinating image-rights evidence collection.
- Triggering the rights verification process.
- Preparing structured evidence packages.
- Handing validated package data to the Copyright Agent.

The Image Agent coordinates specialized services rather than duplicating their responsibilities.

The current implementation uses Wikimedia Commons as the supported image discovery source in the implemented workflow.

### 3.5 Image Rights Evidence Pipeline

The image-rights pipeline collects and evaluates evidence associated with image candidates.

Implemented capabilities include:

- Provider metadata collection.
- Source-page evidence collection.
- Evidence content integrity checks.
- SHA-256 evidence hashing.
- Evidence snapshot tracking.
- Rights verification.
- Conservative handling of missing or conflicting evidence.

Automatic legal approval is not part of the pipeline.

An ACCEPT decision in a technical verification context must not be interpreted as proof of legal ownership or permission to publish. The current policy intentionally avoids automatic approval.

### 3.6 Copyright Agent

The Copyright Agent consumes the structured evidence package prepared by the Image Agent.

Its responsibilities include:

- Validating evidence package consistency.
- Checking evidence integrity.
- Evaluating evidence completeness.
- Identifying missing or conflicting information.
- Evaluating license and attribution consistency.
- Producing structured copyright assessment results.
- Preserving the requirement for human review.

The Copyright Agent performs a technical risk assessment. It does not provide a legal opinion, establish ownership or independently authorize publication.

The current implementation keeps publication disabled and review required.

### 3.7 Quality Agent

The Quality Agent evaluates destination content through a structured assessment process.

Its current responsibilities include:

- Checking destination content structure.
- Checking the relationship between content and its discovery run.
- Evaluating source processing status.
- Checking content draft status.
- Validating content sections.
- Checking source references and evidence quotations.
- Identifying quality findings.
- Producing structured feedback for a target agent.

The current implemented evaluation scope is destination content.

Although the quality contracts define broader categories, image and complete workflow quality evaluation are not yet implemented.

The Quality Agent does not:

- Invoke other agents.
- Route feedback.
- Manage workflow state.
- Execute retries.
- Control iteration limits.
- Authorize publication.

These responsibilities are handled at workflow level by the implemented Orchestrator. The Quality Agent remains limited to assessment and feedback.

## 4. Implemented Orchestrator

The Orchestrator coordinates the existing Research, Content, Image, Copyright, and Quality Agents without duplicating their domain logic.

Implemented behavior:

- Creates and persists an `OrchestratorWorkflow` record.
- Coordinates destination Research, Content, optional Image, Copyright, and Quality stages.
- Stops downstream agents when any Candidate Review remains pending.
- Continues a Candidate Review-paused workflow after all reviews are resolved, without rerunning Research.
- Routes Quality feedback to Content Agent only when the route is supported.
- Bounds Content rework by the configured iteration limit.
- Stops on critical Quality FAIL and escalates the outcome for human review.
- Persists agent results, transitions, current stage, iteration, item IDs, and human-review details through checkpoints.
- Quarantines stale RUNNING records for human review without automatically replaying agents.

The current recovery helper is deliberately conservative. It must only be invoked after confirming that the original worker is no longer active. It is not automatic crash-resume.

All successful paths still end at human review. ContentDraft remains `pending_review`; image-rights assessment does not grant publication rights; `publication_allowed=False` is preserved.

### Current execution path

1. Research Agent
2. Candidate Review gate
3. Content Agent
4. Optional Image Agent
5. Copyright Agent for candidates with evidence packages
6. Quality Agent
7. Human Review

Quality-driven rework currently supports Content Agent only. Research, Image, Copyright, and mixed routes are escalated rather than blindly replayed.

## 5. Test and Validation Record

The following results are based on test runs reported during development. They are historical verification records, not a claim that every test has been rerun against the current documentation branch.

| Component / Test Group | Reported Result |
|---|---:|
| Pre-image-rights catalog test suite | 251 tests passed |
| Image Agent unit tests | 22 tests passed |
| Image Agent integration test | 1 test passed |
| Copyright assessment combined test run | 69 tests passed |
| Quality Agent contracts | 19 tests passed |
| Quality assessment engine | 14 tests passed |
| Quality assessment service | 8 tests passed |
| Quality Agent | 9 tests passed |
| Quality Agent combined test run | 50 tests passed |

Additional checks reported during development:

- Django system check completed without issues.
- Migration checks completed successfully at the relevant development checkpoints.
- Python compilation checks completed successfully at the relevant checkpoints.
- Git working tree was reported clean after the Quality Agent implementation commit.

**Important:** These test counts belong to different development checkpoints and must not be added together to represent a current full-suite test count.

**Latest full-suite result reported during development (11 December 2026):** the user reported that `python manage.py test` completed with 789 tests passing. This result predates the current documentation-only release-preparation branch and must not be presented as verification of this branch. Re-run the full suite, focused Orchestrator tests, `python manage.py check`, and `python manage.py makemigrations --check --dry-run` against the final release candidate.

## 6. Current Limitations

The following limitations are intentional and should remain explicit:

1. Research and Orchestrator workflows currently support destinations, not every DiscoveryRun item type.
2. Quality assessment currently focuses on destination content; image-candidate and whole-workflow quality engines are not implemented.
3. Stale workflow recovery is a human-review quarantine, not automatic crash-resume.
4. A process interruption between an external side effect and its checkpoint may require manual reconciliation.
5. Only Content-targeted Quality REWORK is automatically supported; other routes require human review.
6. Image-rights assessments are technical evidence assessments, not legal advice or proof of ownership.
7. Human review remains mandatory; automatic publication is disabled.
8. Creator / Photographer Registry is a future phase.
9. Production deployment still requires environment-specific database, storage, HTTPS, host, and operational configuration.

## 7. Final Audit and Release Milestones

### Milestone 1 — Comprehensive Final Audit

- Review all agent boundaries and Orchestrator contracts.
- Review workflow persistence, recovery behavior, and duplicate-execution risks.
- Verify human-review and no-publication invariants.
- Review image-rights evidence handling and conservative decisions.
- Review provider configuration, secrets, dependencies, and operational settings.
- Reconcile architecture, workflow, agent, and progress documentation.
- Re-run the full test suite and Django checks after any changes.

### Milestone 2 — Release Preparation

- Complete the root README and reproducible setup instructions.
- Review licensing and dependency notices.
- Add CI checks where appropriate.
- Prepare a repeatable Istanbul pilot demonstration.
- Review the repository for secrets, generated files, and release artifacts.

### Milestone 3 — Creator / Photographer Registry

A later development phase will introduce a registry for image creators and photographers. It is not part of the current first-version scope.

## 8. Release Readiness

The project is still under active development.

The completion of individual specialist agents does not mean that the complete multi-agent workflow is production-ready.

Before a public release, the project requires completion of the current final audit, documentation reconciliation, security and dependency review, licensing decision, and release preparation. The repository remains private until those steps are complete and an explicit release decision is made.

## 9. Current Project Direction

The immediate priority is to complete the final audit and reconcile the repository documentation with the verified implementation.

The project aims to demonstrate more than the use of AI models. It focuses on the engineering practices required to build a reliable AI-assisted system:

- Multi-agent architecture.
- Clear component boundaries.
- Structured contracts.
- Evidence provenance.
- Deterministic validation.
- Conservative rights assessment.
- Human-in-the-loop control.
- Automated testing.
- Controlled execution and cost awareness.

---

# Proje İlerleme Raporu

**Doküman Versiyonu:** 1.0.0  
**Son Güncelleme:** 11 Aralık 2026  
**Proje:** Travel Content AI Agent  
**Durum:** Uzman ajanlar ve destinasyon Orchestrator geliştirildi; sistem doğrulama, entegrasyon testleri, güvenilirlik denetimi ve yayına hazırlık sürüyor

---

## 1. Proje Genel Bakışı

Travel Content AI Agent; seyahat destinasyonlarını araştırmak, kanıta dayalı seyahat içerikleri üretmek, görsel adayları keşfetmek, görsel kullanım haklarına ilişkin kanıtları değerlendirmek ve içerik kalitesini ölçmek amacıyla geliştirilen bağımsız, sağlayıcıdan bağımsız ve genişletilebilir bir yapay zekâ destekli sistemdir.

Proje modüler çoklu ajan mimarisini takip eder. Her uzman ajanın tanımlanmış bir sorumluluğu vardır ve bileşenler yapılandırılmış sözleşmeler üzerinden iletişim kurar.

İlk geliştirme kapsamı Türkiye'ye odaklanır. İstanbul, pilot destinasyon olarak belirlenmiştir.

Sistemin temel prensipleri:

- Kanıta dayalı araştırma ve içerik üretimi.
- Kaynak bilgilerinin izlenebilirliği.
- Görsel kullanım haklarına ilişkin kanıtların toplanması ve bütünlüğünün doğrulanması.
- Kanıt yetersiz olduğunda temkinli karar verilmesi.
- İnsan incelemesi ve onay aşamaları.
- Deterministik doğrulama ile yapay zekâ destekli işlemlerin ayrılması.
- Sağlayıcı bağımsızlığı ve genişletilebilirlik.
- Maliyet bilinci ve kontrollü işlem yürütme.

Kullanıcıya yönelik seyahat ürünü Seyahat Ajandası ayrı bir projedir. Bu ajan sistemiyle aynı uygulama değildir.

## 2. Genel Geliştirme Durumu

| Bileşen | Durum | Açıklama |
|---|---|---|
| Research / Search Agent | Tamamlandı | Destinasyon ve kaynak araştırması |
| Discovery Module | Tamamlandı | Kaynak keşfi ve değerlendirmeyi destekler |
| Content Agent | Tamamlandı | Kanıta dayalı içerik üretimi |
| Image Agent | Tamamlandı | Görsel keşfi ve hak kanıtlarının aktarımı |
| Copyright Agent | Tamamlandı | Yapılandırılmış telif riski değerlendirmesi |
| Quality Agent | Tamamlandı | Destinasyon içeriği kalite değerlendirmesi |
| Orchestrator Agent | Geliştirildi | Kalıcı checkpoint'ler, beklenmeyen hata karantinası, stale workflow kurtarma, Candidate Review sonrası devam, sınırlı Content düzeltmesi ve insan incelemesine yönlendirme |
| Uçtan Uca İş Akışı | Geliştirildi ve test edildi | Gerçek ajanlarla destinasyon akışı; 11 Aralık 2026 tarihinde kullanıcı tarafından 789 tam testin başarılı olduğu bildirildi; son release adayı üzerinde tekrar doğrulanmalı |
| Creator / Photographer Registry | Gelecek aşama | Üretici katkılarının ve atıfların görünür kılınması |

**Mevcut kilometre taşı:** Temel ajanlar ve destinasyon Orchestrator uygulaması tamamlandı. Kalan aşama; dokümantasyon tutarlılığı, depo/güvenlik denetimi, son testlerin çalıştırılması ve dağıtım hazırlığının netleştirilmesidir.

## 3. Tamamlanan Bileşenler

### 3.1 Research / Search Agent

Araştırma hattı, seyahat destinasyonları hakkında bilgi ve kaynak keşfi gerçekleştirir.

Sorumlulukları:

- İlgili olabilecek kaynakları keşfetmek.
- Kaynak bilgilerini toplamak.
- Kaynak türlerini sınıflandırmak.
- Kaynak ilgililiğini ve güvenilirliğini değerlendirmek.
- Kaynak kayıtlarını ve değerlendirme ayrıntılarını saklamak.
- İçerik üretiminde kullanılacak araştırma kanıtlarını sağlamak.

Kaynak keşif araçları, kesin doğruluk sağlayan otoriteler olarak değil, kaynak keşfetme mekanizmaları olarak ele alınır.

### 3.2 Discovery Module

Discovery Module, araştırma hattını destekleyen yardımcı modüldür.

Temel yetenekleri:

- Destinasyon keşfi.
- Kaynak sonuçlarının yönetimi.
- Aday değerlendirmesi.
- Yinelenen kayıtları dikkate alan katalog yönetimi.
- Keşif kanıtlarının izlenmesi.

Bu modül ayrı bir uzman ajan değildir.

### 3.3 Content Agent

Content Agent, toplanan araştırma kanıtlarını kullanarak yapılandırılmış seyahat içerikleri üretir.

Sorumlulukları:

- Değerlendirilmiş araştırma kaynaklarını kullanmak.
- Destinasyon içerikleri oluşturmak.
- Destekleyici kaynak referanslarını korumak.
- Kanıt alıntılarını kaynak içerikleriyle karşılaştırmak.
- İnsan incelemesi için taslak oluşturmak.

Üretilen içerikler otomatik olarak onaylanmaz veya yayımlanmaz.

Mevcut içerik yapısı:

- Story
- Legends
- Why Visit
- Visitor Tips

### 3.4 Image Agent

Image Agent, görsel keşfi ve kanıt hazırlama iş akışını koordine eder.

Sorumlulukları:

- Görsel adaylarını keşfetmek.
- Görsel aday kayıtlarını oluşturmak.
- Görsel haklarına ilişkin kanıt toplama sürecini koordine etmek.
- Hak doğrulama sürecini başlatmak.
- Yapılandırılmış kanıt paketleri hazırlamak.
- Doğrulanmış paket verilerini Copyright Agent'a aktarmak.

Image Agent, uzman servislerin sorumluluklarını tekrar etmek yerine bu servisleri koordine eder.

Mevcut uygulanan görsel keşif akışında desteklenen kaynak Wikimedia Commons'tır.

### 3.5 Image Rights Evidence Pipeline

Görsel hakları kanıt hattı, görsel adaylarıyla ilişkili kanıtları toplar ve değerlendirir.

Uygulanan yetenekler:

- Sağlayıcı metadata bilgilerinin toplanması.
- Kaynak sayfası kanıtlarının toplanması.
- Kanıt içeriğinin bütünlük kontrolleri.
- SHA-256 kanıt hash değerlerinin oluşturulması.
- Kanıt snapshot takibi.
- Hak doğrulaması.
- Eksik veya çelişkili kanıtlara temkinli yaklaşılması.

Otomatik hukuki onay bu hattın bir parçası değildir.

Teknik doğrulama bağlamındaki ACCEPT kararı, yasal sahipliğin veya yayınlama izninin kanıtı olarak yorumlanmamalıdır. Mevcut politika otomatik onayı bilinçli olarak devre dışı bırakır.

### 3.6 Copyright Agent

Copyright Agent, Image Agent tarafından hazırlanan yapılandırılmış kanıt paketini tüketir.

Sorumlulukları:

- Kanıt paketinin tutarlılığını doğrulamak.
- Kanıt bütünlüğünü kontrol etmek.
- Kanıtların yeterliliğini değerlendirmek.
- Eksik veya çelişkili bilgileri belirlemek.
- Lisans ve atıf tutarlılığını değerlendirmek.
- Yapılandırılmış telif değerlendirme sonuçları üretmek.
- İnsan incelemesi gerekliliğini korumak.

Copyright Agent teknik risk değerlendirmesi gerçekleştirir. Hukuki görüş sunmaz, sahipliği kanıtlamaz ve bağımsız olarak yayınlama yetkisi vermez.

Mevcut uygulamada yayınlama kapalı, insan incelemesi zorunludur.

### 3.7 Quality Agent

Quality Agent, destinasyon içeriklerini yapılandırılmış bir değerlendirme süreciyle inceler.

Mevcut sorumlulukları:

- Destinasyon içerik yapısını kontrol etmek.
- İçerik ile ilişkili discovery run arasındaki bağlantıyı kontrol etmek.
- Kaynakların işlenme durumlarını değerlendirmek.
- İçerik taslağının durumunu kontrol etmek.
- İçerik bölümlerini doğrulamak.
- Kaynak referanslarını ve kanıt alıntılarını kontrol etmek.
- Kalite bulgularını belirlemek.
- Hedef ajana yönelik yapılandırılmış geri bildirim üretmek.

Mevcut uygulamanın değerlendirme kapsamı destinasyon içeriğidir.

Quality sözleşmeleri daha geniş kategoriler tanımlasa da görsel ve tüm iş akışına yönelik kalite değerlendirmeleri henüz uygulanmamıştır.

Quality Agent:

- Diğer ajanları çalıştırmaz.
- Geri bildirim yönlendirmez.
- İş akışı durumunu yönetmez.
- Yeniden deneme gerçekleştirmez.
- İterasyon sınırlarını kontrol etmez.
- Yayınlama onayı vermez.

Bu sorumluluklar geliştirilmiş Orchestrator tarafından iş akışı seviyesinde yönetilir. Quality Agent yalnızca değerlendirme ve geri bildirim üretir.

## 4. Geliştirilen Orchestrator

Orchestrator; mevcut Research, Content, Image, Copyright ve Quality ajanlarını kendi alan mantıklarını tekrar etmeden koordine eder.

Geliştirilen davranışlar:

- Veritabanında `OrchestratorWorkflow` kaydı oluşturur ve saklar.
- Destinasyon Research, Content, isteğe bağlı Image, Copyright ve Quality aşamalarını koordine eder.
- Tek bir Candidate Review bile bekliyorsa sonraki ajanları durdurur.
- Bütün incelemeler sonuçlandığında Research'ü tekrar çalıştırmadan workflow'u devam ettirir.
- Quality geri bildirimini yalnızca desteklenen Content Agent rotasına yönlendirir.
- Content düzeltmesini tanımlı iterasyon sınırıyla kısıtlar.
- Kritik Quality FAIL kararında iş akışını durdurur ve insan incelemesine aktarır.
- Ajan sonuçlarını, geçişleri, mevcut aşamayı, iterasyonu, katalog kimliklerini ve insan inceleme ayrıntılarını checkpoint olarak saklar.
- Eski RUNNING kayıtlarını ajanları otomatik tekrar çalıştırmadan insan incelemesine alır.

Eski workflow kurtarma mekanizması bilinçli olarak temkinlidir. Yalnızca ilk worker sürecinin artık çalışmadığı doğrulandıktan sonra çağrılmalıdır. Otomatik crash-resume değildir.

Başarılı tüm yollar insan incelemesinde sonlanır. ContentDraft `pending_review` durumunda kalır; görsel hakları değerlendirmesi yayın izni vermez; `publication_allowed=False` korunur.

### Güncel yürütme sırası

1. Research Agent
2. Candidate Review onay kapısı
3. Content Agent
4. İsteğe bağlı Image Agent
5. Kanıt paketi bulunan adaylar için Copyright Agent
6. Quality Agent
7. Human Review

Quality kaynaklı otomatik düzeltme şu anda yalnızca Content Agent için desteklenir. Research, Image, Copyright ve karma rotalar körlemesine tekrar çalıştırılmaz; insan incelemesine aktarılır.

## 5. Test ve Doğrulama Kayıtları

Aşağıdaki sonuçlar geliştirme sürecinde bildirilen test çalıştırmalarına dayanmaktadır. Bunlar geçmiş doğrulama kayıtlarıdır; tüm testlerin mevcut dokümantasyon branch'i üzerinde yeniden çalıştırıldığı anlamına gelmez.

| Bileşen / Test Grubu | Bildirilen Sonuç |
|---|---:|
| Görsel hakları öncesi catalog test paketi | 251 test başarılı |
| Image Agent birim testleri | 22 test başarılı |
| Image Agent entegrasyon testi | 1 test başarılı |
| Copyright assessment birleşik test çalıştırması | 69 test başarılı |
| Quality Agent contracts | 19 test başarılı |
| Quality assessment engine | 14 test başarılı |
| Quality assessment service | 8 test başarılı |
| Quality Agent | 9 test başarılı |
| Quality Agent birleşik test çalıştırması | 50 test başarılı |

Geliştirme sırasında ayrıca bildirilen kontroller:

- Django sistem kontrolü hatasız tamamlandı.
- İlgili geliştirme kontrol noktalarında migration kontrolleri başarılı oldu.
- İlgili kontrol noktalarında Python derleme kontrolleri başarılı oldu.
- Quality Agent uygulama commit'inden sonra Git çalışma ağacının temiz olduğu bildirildi.

**Önemli:** Bu test sayıları farklı geliştirme kontrol noktalarına aittir. Güncel tam test paketi sonucu gibi değerlendirilmemeli ve birleştirilerek tek bir toplam test sayısı olarak sunulmamalıdır.

**Geliştirme sırasında bildirilen son tam test sonucu (11 Aralık 2026):** kullanıcı, `python manage.py test` komutunun 789 test ile başarılı tamamlandığını bildirdi. Bu sonuç, mevcut dokümantasyon güncelleme dalından önce alınmıştır; bu dalın doğrulaması olarak sunulmamalıdır. Son release adayı üzerinde tam test paketi, odaklı Orchestrator testleri, `python manage.py check` ve `python manage.py makemigrations --check --dry-run` yeniden çalıştırılmalıdır.

## 6. Mevcut Sınırlamalar

Aşağıdaki kısıtlamalar bilinçli olarak korunur ve açıkça belirtilmelidir:

1. Research ve Orchestrator iş akışları şu anda tüm DiscoveryRun türlerini değil, destinasyonları destekler.
2. Quality değerlendirmesi destinasyon içeriğine odaklanır; görsel adayı ve tüm workflow için ayrı kalite motorları geliştirilmemiştir.
3. Eski workflow kurtarma otomatik crash-resume değil, insan incelemesi için karantinaya almadır.
4. Harici yan etki ile checkpoint kaydı arasındaki süreç kesintisi manuel uzlaştırma gerektirebilir.
5. Otomatik Quality REWORK yalnızca Content hedefli rotalarda desteklenir; diğer rotalar insan incelemesine aktarılır.
6. Görsel hakları değerlendirmeleri teknik kanıt değerlendirmesidir; hukuki görüş veya sahiplik kanıtı değildir.
7. İnsan incelemesi zorunludur; otomatik yayınlama kapalıdır.
8. Creator / Photographer Registry sonraki geliştirme aşamasıdır.
9. Üretim dağıtımı için ortama özel veritabanı, dosya depolama, HTTPS, host ve operasyon yapılandırması gerekir.

## 7. Son Denetim ve Yayın Kilometre Taşları

### Kilometre Taşı 1 — Kapsamlı Son Denetim

- Tüm ajan sınırlarını ve Orchestrator sözleşmelerini incelemek.
- Workflow kalıcılığını, kurtarma davranışını ve yinelenen çalıştırma risklerini incelemek.
- İnsan incelemesi ve yayın yasağı değişmezlerini doğrulamak.
- Görsel hakları kanıtlarının temkinli işlenmesini incelemek.
- Sağlayıcı yapılandırmasını, gizli anahtarları, bağımlılıkları ve operasyon ayarlarını incelemek.
- Mimari, workflow, ajan ve ilerleme dokümanlarını uygulamayla tutarlı hâle getirmek.
- Değişikliklerden sonra tam test paketini ve Django kontrollerini yeniden çalıştırmak.

### Kilometre Taşı 2 — Yayına Hazırlık

- Ana README ve tekrarlanabilir kurulum yönergelerini tamamlamak.
- Lisans ve bağımlılık bildirimlerini incelemek.
- Uygun olduğunda CI kontrolleri eklemek.
- Tekrarlanabilir bir İstanbul pilot demosu hazırlamak.
- Depoyu gizli anahtarlar, üretilmiş dosyalar ve yayın artıkları açısından incelemek.

### Kilometre Taşı 3 — Creator / Photographer Registry

Daha sonraki bir geliştirme aşamasında görsel üreticileri ve fotoğrafçılar için kayıt sistemi geliştirilecektir. İlk sürümün mevcut kapsamına dahil değildir.

## 8. Yayına Hazırlık Durumu

Proje hâlen aktif geliştirme aşamasındadır.

Uzman ajanların tek tek tamamlanması, çoklu ajan iş akışının üretim ortamına hazır olduğu anlamına gelmez.

Herkese açık yayın öncesinde mevcut son denetimin, dokümantasyon uyumunun, güvenlik ve bağımlılık incelemesinin, lisans kararının ve yayın hazırlığının tamamlanması gerekir. Bu adımlar ve açık yayın kararı tamamlanana kadar depo private kalacaktır.

## 9. Projenin Mevcut Yönü

Öncelik, son denetimi tamamlamak ve depo dokümantasyonunu doğrulanmış uygulamayla tutarlı hâle getirmektir.

Proje yalnızca yapay zekâ modellerinin kullanımını göstermeyi hedeflememektedir. Güvenilir bir yapay zekâ destekli sistem oluşturmak için gereken mühendislik pratiklerine odaklanmaktadır:

- Çoklu ajan mimarisi.
- Açık bileşen sınırları.
- Yapılandırılmış sözleşmeler.
- Kanıtların izlenebilirliği.
- Deterministik doğrulama.
- Temkinli telif değerlendirmesi.
- Human-in-the-loop kontrolü.
- Otomatik test.
- Kontrollü yürütme ve maliyet farkındalığı.

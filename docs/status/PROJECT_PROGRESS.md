
# Project Progress Report

**Document Version:** 1.0.0  
**Last Updated:** 6 December 2026  
**Project:** Travel Content AI Agent  
**Status:** Specialist agents implemented; Orchestrator pending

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
| Orchestrator Agent | Planned | Workflow coordination and feedback routing |
| End-to-End Workflow | Pending | Planned after Orchestrator implementation |
| Creator / Photographer Registry | Future phase | Creator attribution and visibility |

**Current milestone:** Specialist agent development has reached the Quality Agent stage. The next major engineering milestone is the Orchestrator Agent.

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

These responsibilities are planned for the Orchestrator.

## 4. Orchestrator: Planned Development

The Orchestrator Agent is the next major component.

It will coordinate specialist agents and manage the overall workflow.

### Planned responsibilities

- Starting and coordinating agent execution.
- Managing workflow state and transitions.
- Routing structured feedback to the relevant agent.
- Enforcing bounded retries and iteration limits.
- Handling agent execution failures.
- Applying workflow stop conditions.
- Managing human approval gates.
- Providing workflow-level execution traceability.

### Planned feedback loop

```mermaid
flowchart TD
    A[Start Workflow] --> B[Execute Specialist Agent]
    B --> C[Quality Assessment]
    C --> D{Quality Decision}

    D -->|PASS| E[Human Review]
    D -->|REWORK| F{Iteration Limit Reached?}
    F -->|No| G[Route Structured Feedback]
    G --> B
    F -->|Yes| H[Stop and Escalate]

    D -->|REVIEW| E
    D -->|FAIL| H

    E --> I{Human Decision}
    I -->|Approved| J[Continue to Next Workflow Stage]
    I -->|Revision Required| G
    I -->|Rejected| H
```

This diagram represents the planned workflow. It does not describe an already implemented Orchestrator.

The Orchestrator will coordinate decisions made by specialist agents. It will not replace their domain-specific responsibilities.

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

A complete integration and end-to-end test run remains pending until the Orchestrator is implemented.

## 6. Current Limitations

The following limitations are known and intentional at this stage:

1. The Orchestrator Agent has not yet been implemented.
2. Specialist agents are not yet coordinated by a complete automated workflow.
3. Quality Agent evaluation currently focuses on destination content.
4. Quality feedback routing and retry management are not implemented.
5. Full workflow integration and end-to-end tests are pending.
6. Image-rights assessments do not constitute legal advice or proof of ownership.
7. Human review remains necessary; automatic publication is not enabled.
8. Creator / Photographer Registry is not implemented.

These limitations define the remaining development scope and should not be presented as completed capabilities.

## 7. Next Development Milestones

### Milestone 1 — Documentation Completion

- Complete architecture documentation.
- Complete agent documentation.
- Document security and image-rights policies.
- Record current implementation status and limitations.
- Review consistency between documentation and implementation.

### Milestone 2 — Orchestrator Agent

- Define Orchestrator contracts.
- Design workflow context and state management.
- Implement agent execution coordination.
- Implement structured feedback routing.
- Implement bounded retries and iteration limits.
- Implement stop conditions and error handling.
- Preserve human approval gates.

### Milestone 3 — Orchestrator Testing

- Contract tests.
- Workflow state transition tests.
- Agent routing tests.
- Feedback mapping tests.
- Retry and iteration limit tests.
- Failure recovery tests.
- Human approval gate tests.

### Milestone 4 — Integration and End-to-End Validation

- Integrate the specialist agents through the Orchestrator.
- Validate the complete destination research and content workflow.
- Validate image discovery and copyright assessment handoff.
- Validate Quality Agent feedback routing.
- Run the complete relevant test suite.
- Recheck Django configuration and migrations.

### Milestone 5 — Release Preparation

- Prepare the main project README.
- Prepare Turkish project documentation.
- Review licensing and dependency information.
- Add CI checks where appropriate.
- Review security and operational requirements.
- Prepare a reproducible Istanbul pilot demonstration.

### Milestone 6 — Creator / Photographer Registry

A later development phase will introduce a registry for image creators and photographers.

The planned purpose is to:

- Preserve creator and photographer information.
- Store original source references.
- Support attribution visibility.
- Make creator contributions discoverable.
- Provide a foundation for future creator-focused features.

This feature is not part of the current implemented scope.

## 8. Release Readiness

The project is still under active development.

The completion of individual specialist agents does not mean that the complete multi-agent workflow is production-ready.

Before a public release, the project still requires:

- Orchestrator implementation.
- Full workflow integration.
- End-to-end validation.
- Documentation and repository review.
- Security and dependency review.
- Release and licensing preparation.

Public release and project promotion should follow successful validation and an explicit release decision.

## 9. Current Project Direction

The immediate priority is to complete the Orchestrator Agent and validate the complete workflow.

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
**Son Güncelleme:** 6 Aralık 2026  
**Proje:** Travel Content AI Agent  
**Durum:** Uzman ajanlar geliştirildi; Orchestrator bekleniyor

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
| Orchestrator Agent | Planlandı | İş akışı koordinasyonu ve geri bildirim yönlendirme |
| Uçtan Uca İş Akışı | Beklemede | Orchestrator sonrasında planlanıyor |
| Creator / Photographer Registry | Gelecek aşama | Üretici katkılarının ve atıfların görünür kılınması |

**Mevcut kilometre taşı:** Uzman ajan geliştirme süreci Quality Agent aşamasına ulaşmıştır. Sıradaki ana mühendislik kilometre taşı Orchestrator Agent geliştirmesidir.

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

Bu sorumluluklar Orchestrator için planlanmıştır.

## 4. Orchestrator: Planlanan Geliştirme

Orchestrator Agent, sıradaki ana bileşendir.

Uzman ajanları koordine edecek ve genel iş akışını yönetecektir.

### Planlanan sorumluluklar

- Ajan çalıştırmalarını başlatmak ve koordine etmek.
- İş akışı durumunu ve geçişlerini yönetmek.
- Yapılandırılmış geri bildirimi ilgili ajana yönlendirmek.
- Sınırlı yeniden deneme ve iterasyon kurallarını uygulamak.
- Ajan çalıştırma hatalarını ele almak.
- İş akışı durdurma koşullarını uygulamak.
- İnsan onay aşamalarını yönetmek.
- İş akışı seviyesinde yürütme izlenebilirliği sağlamak.

### Planlanan geri bildirim döngüsü

```mermaid
flowchart TD
    A[İş Akışını Başlat] --> B[Uzman Ajanı Çalıştır]
    B --> C[Kalite Değerlendirmesi]
    C --> D{Kalite Kararı}

    D -->|PASS| E[İnsan İncelemesi]
    D -->|REWORK| F{İterasyon Sınırına Ulaşıldı mı?}
    F -->|Hayır| G[Yapılandırılmış Geri Bildirimi Yönlendir]
    G --> B
    F -->|Evet| H[Durdur ve Üst İncelemeye Aktar]

    D -->|REVIEW| E
    D -->|FAIL| H

    E --> I{İnsan Kararı}
    I -->|Onaylandı| J[Sonraki İş Akışı Aşamasına Geç]
    I -->|Düzeltme Gerekli| G
    I -->|Reddedildi| H
```

Bu diyagram planlanan iş akışını temsil eder. Henüz uygulanmış bir Orchestrator'ı tanımlamaz.

Orchestrator, uzman ajanların verdiği kararları koordine edecektir. Ajanların kendi alanlarına ait sorumluluklarını devralmayacaktır.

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

Orchestrator uygulanana kadar tam entegrasyon ve uçtan uca test çalıştırması beklemededir.

## 6. Mevcut Sınırlamalar

Mevcut aşamada bilinen ve bilinçli olarak korunan sınırlamalar:

1. Orchestrator Agent henüz uygulanmamıştır.
2. Uzman ajanlar henüz tam otomatik bir iş akışı tarafından koordine edilmemektedir.
3. Quality Agent değerlendirmesi şu anda destinasyon içeriğine odaklanmaktadır.
4. Quality geri bildiriminin yönlendirilmesi ve yeniden deneme yönetimi uygulanmamıştır.
5. Tam iş akışı entegrasyonu ve uçtan uca testler beklemededir.
6. Görsel hakları değerlendirmeleri hukuki görüş veya sahiplik kanıtı değildir.
7. İnsan incelemesi gereklidir; otomatik yayınlama etkin değildir.
8. Creator / Photographer Registry henüz uygulanmamıştır.

Bu sınırlamalar kalan geliştirme kapsamını tanımlar ve tamamlanmış özellikler gibi sunulmamalıdır.

## 7. Sonraki Geliştirme Kilometre Taşları

### Kilometre Taşı 1 — Dokümantasyonun Tamamlanması

- Mimari dokümantasyonunu tamamlamak.
- Ajan dokümantasyonlarını tamamlamak.
- Güvenlik ve görsel hakları politikalarını belgelemek.
- Mevcut uygulama durumunu ve sınırlamaları kaydetmek.
- Dokümantasyon ile uygulama arasındaki tutarlılığı gözden geçirmek.

### Kilometre Taşı 2 — Orchestrator Agent

- Orchestrator sözleşmelerini tanımlamak.
- Workflow context ve state yönetimini tasarlamak.
- Ajan çalıştırma koordinasyonunu uygulamak.
- Yapılandırılmış geri bildirim yönlendirmesini uygulamak.
- Sınırlı yeniden deneme ve iterasyon kurallarını uygulamak.
- Durdurma koşullarını ve hata yönetimini uygulamak.
- İnsan onay aşamalarını korumak.

### Kilometre Taşı 3 — Orchestrator Testleri

- Sözleşme testleri.
- İş akışı durum geçişi testleri.
- Ajan yönlendirme testleri.
- Geri bildirim eşleştirme testleri.
- Yeniden deneme ve iterasyon sınırı testleri.
- Hata kurtarma testleri.
- İnsan onay aşaması testleri.

### Kilometre Taşı 4 — Entegrasyon ve Uçtan Uca Doğrulama

- Uzman ajanları Orchestrator üzerinden entegre etmek.
- Tam destinasyon araştırma ve içerik iş akışını doğrulamak.
- Görsel keşfi ve telif değerlendirmesi aktarımını doğrulamak.
- Quality Agent geri bildirim yönlendirmesini doğrulamak.
- İlgili tam test paketini çalıştırmak.
- Django yapılandırmasını ve migration durumunu yeniden kontrol etmek.

### Kilometre Taşı 5 — Yayına Hazırlık

- Ana proje README dosyasını hazırlamak.
- Türkçe proje dokümantasyonunu hazırlamak.
- Lisans ve bağımlılık bilgilerini gözden geçirmek.
- Uygun olduğunda CI kontrolleri eklemek.
- Güvenlik ve operasyonel gereksinimleri incelemek.
- Tekrarlanabilir bir İstanbul pilot demosu hazırlamak.

### Kilometre Taşı 6 — Creator / Photographer Registry

Daha sonraki bir geliştirme aşamasında görsel üreticileri ve fotoğrafçılar için bir kayıt sistemi geliştirilecektir.

Planlanan amaçları:

- Görsel üreticisi ve fotoğrafçı bilgilerini korumak.
- Orijinal kaynak referanslarını saklamak.
- Atıf bilgilerinin görünürlüğünü desteklemek.
- Üretici katkılarının keşfedilebilir olmasını sağlamak.
- Gelecekteki üretici odaklı özellikler için temel oluşturmak.

Bu özellik mevcut uygulama kapsamına dahil değildir.

## 8. Yayına Hazırlık Durumu

Proje hâlen aktif geliştirme aşamasındadır.

Uzman ajanların tek tek tamamlanması, çoklu ajan iş akışının üretim ortamına hazır olduğu anlamına gelmez.

Herkese açık bir sürümden önce aşağıdaki çalışmalar gereklidir:

- Orchestrator geliştirmesi.
- Tam iş akışı entegrasyonu.
- Uçtan uca doğrulama.
- Dokümantasyon ve depo incelemesi.
- Güvenlik ve bağımlılık incelemesi.
- Yayın ve lisans hazırlığı.

Herkese açık yayın ve proje tanıtımı, başarılı doğrulama ve açık bir yayın kararı sonrasında gerçekleştirilmelidir.

## 9. Projenin Mevcut Yönü

Öncelik, Orchestrator Agent geliştirmesini tamamlamak ve tüm iş akışını doğrulamaktır.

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

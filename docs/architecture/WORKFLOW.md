
# Workflow and Agent Interaction

**Project:** Travel Content AI Agent  
**Document Version:** 1.0.0  
**Last Updated:** 2026-12-06  
**Status:** Workflow Documentation

---

# PART I — ENGLISH

## 1. Purpose

This document describes the workflows, interactions, and data handoffs between the components of Travel Content AI Agent.

It distinguishes between:

- Currently implemented processing flows
- Individual agent responsibilities
- Implemented Orchestrator-based coordination
- Human review and approval points

The purpose is to make the execution logic, responsibility boundaries, and future integration strategy explicit.

**Implementation status:** The destination Orchestrator workflow is implemented and tested. The document distinguishes implemented routing from remaining limitations.

## 2. Workflow Design Principles

The workflow follows these principles:

1. Each agent performs a clearly defined task.
2. Agents exchange structured and validated data.
3. Evidence is preserved throughout processing.
4. Deterministic validation is preferred when possible.
5. LLM-generated content must be validated.
6. Quality assessment is separated from workflow orchestration.
7. Critical decisions remain subject to human review.
8. Retries and repeated processing must have explicit limits.
9. A discovery result is not automatically considered verified information.
10. A quality decision is not equivalent to publication approval.

## 3. Main Processing Areas

The system contains three main processing areas.

### 3.1 Destination Discovery and Content Processing

This area covers:

- Destination discovery
- Candidate management
- Research source collection
- Source evaluation
- Content generation
- Content quality assessment

### 3.2 Image Discovery and Copyright Assessment

This area covers:

- Image discovery
- Candidate persistence
- Rights-evidence collection
- Evidence extraction
- Evidence integrity verification
- Image-rights verification
- Copyright assessment

### 3.3 Workflow Quality and Human Oversight

This area covers:

- Structured quality assessments
- Quality findings
- Feedback generation
- Human review
- Orchestrator-based workflow coordination

These areas are coordinated by the implemented destination Orchestrator, with optional image processing and mandatory human-review gates.

## 4. Destination Discovery and Content Workflow

### 4.1 Discovery

The Discovery Module identifies potential destinations and creates or updates catalog records.

Its output provides the destination information needed by subsequent research operations.

Discovery records and evidence are maintained separately so that repeated discovery operations do not require creating duplicate catalog entries.

### 4.2 Research

The Research Agent collects and evaluates sources related to a destination.

The research process includes:

- Source discovery
- Source collection
- Source relevance evaluation
- Source reliability evaluation
- Source result persistence

The resulting source records provide the research material used by the Content Agent.

Research evaluation belongs to the Research Agent and should not be duplicated by downstream agents.

### 4.3 Content Generation

The Content Agent uses evaluated research material to generate structured destination content.

The current content structure includes:

- Story
- Legends
- Why Visit
- Visitor Tips

The generated content maintains source references.

Evidence quotations are checked against the corresponding source content. This helps detect unsupported or incorrectly referenced statements.

Generated drafts are stored for human review rather than being automatically published.

### 4.4 Destination Content Quality Assessment

The Quality Agent currently supports destination content assessment.

It evaluates relevant conditions such as:

- Content structure
- Required sections
- Discovery run consistency
- Research source status
- Source references
- Evidence quotation matches
- Content draft status

The assessment produces a structured result containing:

- Decision
- Risk level
- Checks
- Findings
- Feedback
- Review requirement

Current decisions are:

- PASS
- REWORK
- REVIEW
- FAIL

The Quality Agent only returns its assessment and feedback. The Orchestrator routes supported Content-only REWORK feedback within a bounded iteration limit.

### 4.5 Current Destination Processing Flow

The following diagram represents the logical processing capabilities currently available. It does not imply that every step is executed by a single automated workflow controller.

```mermaid
flowchart TD
    A["Destination Discovery"]
    B["Catalog Candidate"]
    C["Research Operations"]
    D["Source Evaluation"]
    E["Evaluated Research Material"]
    F["Content Generation"]
    G["Content Draft"]
    H["Quality Assessment"]
    I{"Quality Decision"}
    J["Human Review"]
    K["Further Revision"]
    L["Stop or Reject"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> I

    I -->|PASS| J
    I -->|REVIEW| J
    I -->|REWORK| K
    I -->|FAIL| L

    K -.->|"Manual or future coordinated rework"| F
```

**Implementation note:** Quality assessment is implemented for destination content. The Orchestrator automatically routes only supported Content-targeted REWORK; other routes are escalated to human review.

## 5. Image Discovery and Copyright Workflow

Image processing is separated into discovery, evidence collection, verification, and assessment.

### 5.1 Image Discovery

The Image Agent coordinates image discovery through supported providers.

The current Wikimedia workflow includes:

- Image search
- Candidate persistence
- Rights-evidence collection
- Rights verification
- Evidence package construction

A discovered image is a candidate, not an automatically approved asset.

### 5.2 Evidence Collection

Evidence collection retrieves relevant information from supported sources.

Evidence categories may include:

- Provider metadata
- Source page
- Revision history
- Author profile
- Original publication
- Explicit permission
- License terms
- Other relevant evidence

Collected evidence is stored with integrity-related information.

Failed evidence collection must not be treated as successful or usable evidence.

### 5.3 Evidence Verification

The verification process evaluates the collected evidence and its consistency.

It considers:

- Evidence availability
- Evidence integrity
- Evidence usability
- Source consistency
- Creator information
- License information
- Conflicting claims
- Missing information

The verification process is conservative. Provider metadata and extracted claims do not automatically establish permission to use an image.

### 5.4 Evidence Package Handoff

The Image Agent builds a structured ImageEvidencePackage from persisted image and rights-verification records.

The package is the formal handoff to the Copyright Agent.

It contains structured information about the image, source, creator, license, permission claims, evidence records, and integrity information.

The package does not itself establish legal ownership or publication permission.

### 5.5 Copyright Assessment

The Copyright Agent consumes the validated evidence package and produces a structured CopyrightAssessment.

The assessment evaluates:

- Evidence integrity
- Evidence completeness
- Evidence collection status
- Source and creator consistency
- License compatibility
- Permission consistency
- Attribution information
- Preliminary verification information

The assessment can identify missing, unknown, failed, or conflicting conditions.

The current implementation keeps human review required and publication permission disabled.

### 5.6 Current Image and Copyright Flow

```mermaid
flowchart TD
    A["Image Search"]
    B["Image Candidate Persistence"]
    C["Rights Evidence Collection"]
    D["Evidence Extraction"]
    E["Evidence Integrity Verification"]
    F["Image Rights Verification"]
    G["Image Evidence Package"]
    H["Copyright Agent"]
    I["Copyright Assessment"]
    J["Human Review"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> I
    I --> J
```

**Important:** A successful technical assessment does not constitute legal approval. Human review remains necessary.

## 6. Quality Assessment and Feedback

### 6.1 Quality Agent Responsibilities

The Quality Agent is an evaluator, not a workflow controller.

It is responsible for:

- Evaluating supported subjects
- Running defined quality checks
- Producing findings
- Producing structured feedback
- Assigning a decision
- Assigning a risk level
- Indicating whether human review is required

Its current assessment engine supports destination content only.

### 6.2 Quality Decisions

| Decision | Meaning |
|---|---|
| PASS | The evaluated subject passed the implemented checks. |
| REWORK | Important findings require correction. |
| REVIEW | Human review or further assessment is required. |
| FAIL | The evaluated subject failed the defined assessment conditions. |

A PASS result does not guarantee universal correctness, factual completeness, legal validity, or publication readiness.

### 6.3 Structured Feedback

When rework is required, the Quality Agent can return structured feedback.

Feedback can identify:

- Target agent
- Required instruction
- Reason for the instruction
- Related finding codes
- Priority

The feedback is intended to make corrections specific and traceable.

The Quality Agent does not execute the correction itself.

### 6.4 Separation Between Evaluation and Orchestration

The responsibility boundary is:

| Activity | Responsible Component |
|---|---|
| Evaluate output | Quality Agent |
| Identify quality problems | Quality Agent |
| Produce findings | Quality Agent |
| Produce correction instructions | Quality Agent |
| Select the next agent | Orchestrator |
| Decide whether to retry | Orchestrator |
| Enforce iteration limits | Orchestrator |
| Manage workflow state | Orchestrator |
| Request human review | Orchestrator |
| Approve publication | Authorized human process |

This separation prevents the Quality Agent from becoming responsible for both evaluation and execution control.

## 7. Implemented Orchestrator Workflow

The Orchestrator connects the existing specialist agents for destination workflows. It owns stage sequencing, persisted workflow state, supported quality routing, and human-review escalation. Domain-specific logic remains inside each specialist agent.

Implemented responsibilities include:

1. Creating or initializing a workflow.
2. Selecting the next required processing step.
3. Invoking the appropriate agent.
4. Validating and recording agent outputs.
5. Passing structured outputs to the next component.
6. Sending supported outputs to the Quality Agent.
7. Interpreting quality decisions and feedback.
8. Managing rework and iteration limits.
9. Directing uncertain cases to human review.
10. Recording workflow history and final state.

### 7.1 Implemented Feedback Loop

```mermaid
flowchart TD
    A["Orchestrator"]
    B["Content Agent (supported rework target)"]
    C["Agent Output"]
    D["Quality Agent"]
    E{"Assessment Decision"}
    F["Structured Feedback"]
    G["Content-only route and iteration check"]
    H["Human Review"]
    I["Manual checkpoint and side-effect reconciliation"]
    J["No generic workflow resume or restart API"]

    A --> B
    B --> C
    C --> D
    D --> E

    E -->|PASS| H
    E -->|REWORK| F
    F --> G
    G -->|Within iteration limit| B
    G -->|Limit Reached| H

    E -->|REVIEW| H
    E -->|FAIL| H

    H --> I
    I --> J
```

This diagram describes the implemented feedback loop. Automatic rework is supported only for Content-targeted feedback within the iteration limit; unsupported routes are escalated. The Human Review node is an operational review gate, not a generic approve/reject/continue API. Only the separate Candidate Review continuation path is implemented.

### 7.2 Iteration and Retry Controls

The Orchestrator enforces:

- Maximum iteration count
- Maximum retry count
- Clear stop conditions
- Error classification
- Atomic claiming of a pending DiscoveryRun and Candidate Review continuation
- No global idempotency guarantee across all workflow stages
- Workflow state consistency
- Human escalation rules

Repeated execution should not continue indefinitely.

A failed operation, a quality finding, and a human-review requirement should be treated as different workflow conditions.

## 8. Human Review and Approval

Human review is a deliberate control point.

It is particularly important when:

- Evidence is incomplete
- Evidence sources conflict
- Copyright or licensing information is uncertain
- Content requires editorial judgment
- Quality results require human interpretation
- A final publication decision is needed

The system preserves the latest persisted checkpoint, agent results, and transition history so that reviewers can inspect the last known state. A process interruption between an external side effect and its checkpoint may require manual reconciliation.

There is no generic human decision API to approve, reject, restart, or resume every interrupted workflow. The implemented continuation method is limited to workflows paused at the Candidate Review gate. Stale recovery is a quarantine operation and must only be invoked after confirming that the worker is no longer active.

A technical assessment must not be presented as legal approval.

## 9. Error Handling and Failure Scenarios

The workflow should handle failures explicitly.

Examples include:

| Scenario | Expected Handling |
|---|---|
| Source collection fails | Record failure; do not treat the source as successfully collected. |
| Source evaluation is incomplete | Do not pass unsupported research as verified material. |
| Content generation fails | Preserve the failure state and avoid creating a false successful draft. |
| Evidence collection fails | Keep failed evidence separate from usable evidence. |
| Evidence integrity check fails | Do not treat the affected evidence as valid. |
| Evidence is conflicting | Record the conflict and require further assessment or review. |
| Contract validation fails | Reject invalid structured data at the boundary. |
| Quality assessment fails | Record the assessment failure separately from a quality decision. |
| Retry limit is reached | Stop automated retries and escalate where appropriate. |
| Human review rejects an output | Do not proceed as though approval was granted. |

Error handling should preserve traceability and avoid silently converting failures into successful outcomes.

## 10. Workflow Observability

The persisted workflow makes processing history understandable.

Useful information includes:

- Workflow identifier
- Destination or asset identifier
- Agent name and version
- Processing stage
- Input and output references
- Assessment identifier
- Iteration number
- Decision and risk level
- Error details
- Human-review result
- Timestamps

Observability will help with debugging, auditability, cost analysis, and future workflow optimization.

## 11. Current vs. Planned Capabilities

| Capability | Current Status |
|---|---|
| Destination discovery | Implemented |
| Research source collection and evaluation | Implemented |
| Destination content generation | Implemented |
| Image discovery and evidence collection | Implemented |
| Image-rights verification | Implemented |
| Copyright assessment | Implemented |
| Destination content quality assessment | Implemented |
| Quality assessment for image candidates | Not implemented |
| Quality assessment for complete workflows | Not implemented |
| Destination Orchestrator | Implemented |
| Quality-feedback rework | Partially implemented — Content-only, bounded |
| Persistent workflow state management | Implemented |
| Destination end-to-end orchestrated execution | Implemented |

## 12. Conclusion

The workflow architecture separates discovery, research, content generation, image processing, copyright assessment, and quality evaluation.

Each component has a defined responsibility and communicates through structured data.

The current implementation connects specialist capabilities through a persisted destination Orchestrator workflow. Remaining work is the final audit, documentation and deployment review, and release preparation.

Human oversight and evidence traceability will remain essential throughout this process.

---

# BÖLÜM II — TÜRKÇE

## 1. Amaç

Bu doküman, Travel Content AI Agent bileşenleri arasındaki iş akışlarını, etkileşimleri ve veri aktarımlarını açıklar.

Doküman şu konuları birbirinden ayırır:

- Mevcut durumda geliştirilmiş işlem akışları
- Her ajanın sorumlulukları
- Orchestrator tabanlı geliştirilmiş koordinasyon
- İnsan incelemesi ve onay noktaları

Amaç; yürütme mantığını, sorumluluk sınırlarını ve gelecekteki entegrasyon stratejisini açıkça tanımlamaktır.

**Uygulama durumu:** Destinasyon Orchestrator iş akışı geliştirilmiş ve test edilmiştir. Doküman, uygulanan yönlendirme davranışlarını kalan kısıtlamalardan ayırır.

## 2. İş Akışı Tasarım İlkeleri

İş akışı aşağıdaki ilkelere dayanır:

1. Her ajan açıkça tanımlanmış bir görevi yerine getirir.
2. Ajanlar yapılandırılmış ve doğrulanmış veriler aktarır.
3. Kanıtlar işlem süresince korunur.
4. Mümkün olduğunda deterministik doğrulama tercih edilir.
5. LLM tarafından üretilen içerik doğrulanmalıdır.
6. Kalite değerlendirmesi ile iş akışı koordinasyonu birbirinden ayrıdır.
7. Kritik kararlar insan incelemesine tabidir.
8. Tekrar denemeleri ve yeniden işleme işlemleri açık sınırlara sahip olmalıdır.
9. Keşif sonucu otomatik olarak doğrulanmış bilgi kabul edilmez.
10. Kalite kararı, yayın onayıyla aynı şey değildir.

## 3. Ana İşlem Alanları

Sistem üç ana işlem alanından oluşur.

### 3.1 Destinasyon Keşfi ve İçerik İşleme

Bu alan aşağıdaki süreçleri kapsar:

- Destinasyon keşfi
- Aday yönetimi
- Araştırma kaynaklarının toplanması
- Kaynak değerlendirmesi
- İçerik üretimi
- İçerik kalite değerlendirmesi

### 3.2 Görsel Keşfi ve Telif Hakkı Değerlendirmesi

Bu alan aşağıdaki süreçleri kapsar:

- Görsel keşfi
- Aday kayıtlarının oluşturulması
- Kullanım hakkı kanıtlarının toplanması
- Kanıt bilgilerinin çıkarılması
- Kanıt bütünlüğünün doğrulanması
- Görsel kullanım hakkı doğrulaması
- Telif hakkı değerlendirmesi

### 3.3 İş Akışı Kalitesi ve İnsan Denetimi

Bu alan aşağıdaki süreçleri kapsar:

- Yapılandırılmış kalite değerlendirmeleri
- Kalite bulguları
- Geri bildirim üretimi
- İnsan incelemesi
- Orchestrator tabanlı iş akışı koordinasyonu

Bu alanlar, isteğe bağlı görsel işleme ve zorunlu insan incelemesi kapılarıyla geliştirilmiş destinasyon Orchestrator'ı tarafından koordine edilir.

## 4. Destinasyon Keşfi ve İçerik İş Akışı

### 4.1 Keşif

Discovery Module, potansiyel destinasyonları belirler ve katalog kayıtlarını oluşturur veya günceller.

Çıktısı, sonraki araştırma işlemleri için gerekli destinasyon bilgilerini sağlar.

Keşif kayıtları ve kanıtları ayrı şekilde tutulur. Böylece tekrarlanan keşif işlemlerinin katalogda yinelenen destinasyon kayıtları oluşturması önlenir.

### 4.2 Araştırma

Research Agent, bir destinasyonla ilgili kaynakları toplar ve değerlendirir.

Araştırma süreci şu aşamaları içerir:

- Kaynak keşfi
- Kaynakların toplanması
- Kaynak ilgililik değerlendirmesi
- Kaynak güvenilirlik değerlendirmesi
- Kaynak sonuçlarının kaydedilmesi

Ortaya çıkan kaynak kayıtları, Content Agent tarafından kullanılan araştırma materyalini sağlar.

Araştırma değerlendirmesi Research Agent'ın sorumluluğundadır ve sonraki ajanlar tarafından tekrar edilmemelidir.

### 4.3 İçerik Üretimi

Content Agent, değerlendirilmiş araştırma materyallerini kullanarak yapılandırılmış destinasyon içerikleri üretir.

Mevcut içerik yapısı şu bölümlerden oluşur:

- Story
- Legends
- Why Visit
- Visitor Tips

Üretilen içerik kaynak referanslarını korur.

Kanıt alıntıları ilgili kaynak içeriğiyle karşılaştırılarak kontrol edilir. Bu işlem, desteklenmeyen veya yanlış referans verilen ifadelerin tespit edilmesine yardımcı olur.

Üretilen taslaklar otomatik olarak yayınlanmaz; insan incelemesi için kaydedilir.

### 4.4 Destinasyon İçeriği Kalite Değerlendirmesi

Quality Agent şu anda destinasyon içeriği değerlendirmesini destekler.

Aşağıdaki koşulları değerlendirir:

- İçerik yapısı
- Zorunlu bölümler
- Discovery Run tutarlılığı
- Araştırma kaynaklarının durumu
- Kaynak referansları
- Kanıt alıntılarının eşleşmesi
- İçerik taslağının durumu

Değerlendirme aşağıdaki bilgileri içeren yapılandırılmış bir sonuç üretir:

- Karar
- Risk seviyesi
- Kontroller
- Bulgular
- Geri bildirim
- İnceleme gereksinimi

Mevcut kararlar:

- PASS
- REWORK
- REVIEW
- FAIL

Quality Agent, Content Agent'ı otomatik olarak yeniden çalıştırmaz. Yalnızca değerlendirme sonucunu ve geri bildirimini döndürür.

### 4.5 Mevcut Destinasyon İşleme Akışı

Aşağıdaki diyagram mevcut mantıksal işlem yeteneklerini gösterir. Her adımın tek bir otomatik iş akışı yöneticisi tarafından yürütüldüğü anlamına gelmez.

```mermaid
flowchart TD
    A["Destinasyon Keşfi"]
    B["Katalog Adayı"]
    C["Araştırma İşlemleri"]
    D["Kaynak Değerlendirmesi"]
    E["Değerlendirilmiş Araştırma Materyali"]
    F["İçerik Üretimi"]
    G["İçerik Taslağı"]
    H["Kalite Değerlendirmesi"]
    I{"Kalite Kararı"}
    J["İnsan İncelemesi"]
    K["Content Agent için sınırlı otomatik düzeltme"]
    L["Durdur veya Reddet"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> I

    I -->|PASS| J
    I -->|REVIEW| J
    I -->|REWORK| K
    I -->|FAIL| L

    K -->|"İterasyon sınırı içinde"| F
```

**Uygulama notu:** Quality Agent yalnızca değerlendirme ve geri bildirim üretir. Orchestrator, yalnızca Content Agent'ı hedefleyen REWORK kararlarını tanımlı iterasyon sınırı içinde yeniden içerik üretimine yönlendirir. Research, Image, Copyright veya karma rotalar otomatik tekrar çalıştırılmaz; insan incelemesine aktarılır.

## 5. Görsel Keşfi ve Telif Hakkı İş Akışı

Görsel işleme; keşif, kanıt toplama, doğrulama ve değerlendirme aşamalarına ayrılmıştır.

### 5.1 Görsel Keşfi

Image Agent, desteklenen sağlayıcılar aracılığıyla görsel keşfini koordine eder.

Mevcut Wikimedia iş akışı şu işlemleri içerir:

- Görsel arama
- Aday kayıtlarının oluşturulması
- Kullanım hakkı kanıtlarının toplanması
- Hak doğrulaması
- Kanıt paketinin oluşturulması

Keşfedilen bir görsel, otomatik olarak onaylanmış bir varlık değil, bir adaydır.

### 5.2 Kanıt Toplama

Kanıt toplama işlemi, desteklenen kaynaklardan ilgili bilgileri elde eder.

Kanıt kategorileri şunları içerebilir:

- Sağlayıcı metadata bilgileri
- Kaynak sayfası
- Revizyon geçmişi
- Yazar profili
- Orijinal yayın
- Açık izin
- Lisans koşulları
- Diğer ilgili kanıtlar

Toplanan kanıtlar bütünlük bilgileriyle birlikte saklanır.

Başarısız kanıt toplama işlemleri başarılı veya kullanılabilir kanıt olarak değerlendirilmemelidir.

### 5.3 Kanıt Doğrulaması

Doğrulama süreci, toplanan kanıtları ve bunların tutarlılığını değerlendirir.

Şu konuları dikkate alır:

- Kanıtın mevcut olması
- Kanıt bütünlüğü
- Kanıtın kullanılabilirliği
- Kaynak tutarlılığı
- İçerik üreticisi bilgileri
- Lisans bilgileri
- Çelişkili iddialar
- Eksik bilgiler

Doğrulama süreci temkinli çalışır. Sağlayıcı metadata bilgileri ve çıkarılmış iddialar, bir görseli kullanma iznini otomatik olarak kanıtlamaz.

### 5.4 Kanıt Paketi Aktarımı

Image Agent, kaydedilmiş görsel ve hak doğrulama kayıtlarından yapılandırılmış bir ImageEvidencePackage oluşturur.

Bu paket, Copyright Agent'a yapılan resmi veri aktarımını oluşturur.

Görsel, kaynak, içerik üreticisi, lisans, izin beyanları, kanıt kayıtları ve bütünlük bilgilerine ilişkin yapılandırılmış veriler içerir.

Paket tek başına hukuki sahipliği veya yayın iznini kanıtlamaz.

### 5.5 Telif Hakkı Değerlendirmesi

Copyright Agent, doğrulanmış kanıt paketini kullanarak yapılandırılmış bir CopyrightAssessment üretir.

Değerlendirme şu konuları inceler:

- Kanıt bütünlüğü
- Kanıtların yeterliliği
- Kanıt toplama durumu
- Kaynak ve içerik üreticisi tutarlılığı
- Lisans uyumluluğu
- İzin tutarlılığı
- Atıf bilgileri
- Ön doğrulama bilgileri

Değerlendirme; eksik, bilinmeyen, başarısız veya çelişkili koşulları belirleyebilir.

Mevcut uygulama insan incelemesini zorunlu tutar ve yayın iznini devre dışı bırakır.

### 5.6 Mevcut Görsel ve Telif Hakkı Akışı

```mermaid
flowchart TD
    A["Görsel Arama"]
    B["Görsel Adayının Kaydedilmesi"]
    C["Hak Kanıtlarının Toplanması"]
    D["Kanıt Bilgilerinin Çıkarılması"]
    E["Kanıt Bütünlüğünün Doğrulanması"]
    F["Görsel Kullanım Hakkı Doğrulaması"]
    G["Görsel Kanıt Paketi"]
    H["Copyright Agent"]
    I["Telif Hakkı Değerlendirmesi"]
    J["İnsan İncelemesi"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> I
    I --> J
```

**Önemli:** Başarılı bir teknik değerlendirme hukuki onay anlamına gelmez. İnsan incelemesi gerekliliği devam eder.

## 6. Kalite Değerlendirmesi ve Geri Bildirim

### 6.1 Quality Agent'ın Sorumlulukları

Quality Agent bir değerlendiricidir; iş akışı yöneticisi değildir.

Sorumlulukları:

- Desteklenen nesneleri değerlendirmek
- Tanımlanmış kalite kontrollerini çalıştırmak
- Bulgular üretmek
- Yapılandırılmış geri bildirim oluşturmak
- Karar belirlemek
- Risk seviyesi belirlemek
- İnsan incelemesi gerekip gerekmediğini belirtmek

Mevcut değerlendirme motoru yalnızca destinasyon içeriğini destekler.

### 6.2 Kalite Kararları

| Karar | Anlamı |
|---|---|
| PASS | Değerlendirilen nesne, uygulanmış kontrolleri geçti. |
| REWORK | Önemli bulgular düzeltme gerektiriyor. |
| REVIEW | İnsan incelemesi veya ek değerlendirme gerekiyor. |
| FAIL | Değerlendirilen nesne tanımlanmış değerlendirme koşullarını karşılamadı. |

PASS sonucu evrensel doğruluğu, bilgilerin eksiksizliğini, hukuki geçerliliği veya yayın için hazır olmayı garanti etmez.

### 6.3 Yapılandırılmış Geri Bildirim

Yeniden çalışma gerektiğinde Quality Agent yapılandırılmış geri bildirim döndürebilir.

Geri bildirim şu bilgileri belirleyebilir:

- Hedef ajan
- Gerekli talimat
- Talimatın nedeni
- İlgili bulgu kodları
- Öncelik

Geri bildirimin amacı düzeltmeleri belirli ve izlenebilir hâle getirmektir.

Quality Agent düzeltmeyi kendisi gerçekleştirmez.

### 6.4 Değerlendirme ve Orkestrasyonun Ayrılması

Sorumluluk sınırları şöyledir:

| İşlem | Sorumlu Bileşen |
|---|---|
| Çıktıyı değerlendirmek | Quality Agent |
| Kalite sorunlarını belirlemek | Quality Agent |
| Bulguları üretmek | Quality Agent |
| Düzeltme talimatlarını oluşturmak | Quality Agent |
| Sıradaki ajanı seçmek | Orchestrator |
| Yeniden deneme kararını vermek | Orchestrator |
| İterasyon sınırlarını uygulamak | Orchestrator |
| İş akışı durumunu yönetmek | Orchestrator |
| İnsan incelemesi istemek | Orchestrator |
| Yayını onaylamak | Yetkili insan süreci |

Bu ayrım, Quality Agent'ın hem değerlendirme hem de yürütme kontrolünden sorumlu hâle gelmesini önler.

## 7. Geliştirilmiş Orchestrator İş Akışı

Orchestrator, destinasyon iş akışları için mevcut uzman ajanları birbirine bağlar. Aşama sıralamasından, kalıcı workflow durumundan, desteklenen kalite yönlendirmesinden ve insan incelemesine aktarımdan sorumludur. Alan uzmanlığına ait mantık ilgili ajanda kalır.

Geliştirilmiş sorumluluklar:

1. Bir iş akışı oluşturmak veya başlatmak.
2. Sıradaki gerekli işlem adımını seçmek.
3. Uygun ajanı çalıştırmak.
4. Ajan çıktılarını doğrulamak ve kaydetmek.
5. Yapılandırılmış çıktıları sonraki bileşene aktarmak.
6. Desteklenen çıktıları Quality Agent'a göndermek.
7. Kalite kararlarını ve geri bildirimleri yorumlamak.
8. Düzeltme ve iterasyon sınırlarını yönetmek.
9. Belirsiz durumları insan incelemesine yönlendirmek.
10. İş akışı geçmişini ve son durumunu kaydetmek.

### 7.1 Geliştirilmiş Geri Bildirim Döngüsü

```mermaid
flowchart TD
    A["Orchestrator"]
    B["Content Agent (desteklenen düzeltme hedefi)"]
    C["Ajan Çıktısı"]
    D["Quality Agent"]
    E{"Değerlendirme Kararı"}
    F["Yapılandırılmış Geri Bildirim"]
    G["Yalnızca Content rotası ve iterasyon kontrolü"]
    H["İnsan İncelemesi"]
    I["İş Akışına Devam"]
    J["İş Akışını Durdur"]

    A --> B
    B --> C
    C --> D
    D --> E

    E -->|PASS| H
    E -->|REWORK| F
    F --> G
    G -->|İterasyon sınırı içinde| B
    G -->|Sınıra Ulaşıldı| H

    E -->|REVIEW| H
    E -->|FAIL| H

    H -->|Onaylandı| I
    H -->|Reddedildi| J
```

Bu diyagram geliştirilmiş geri bildirim döngüsünü gösterir. Otomatik düzeltme yalnızca iterasyon sınırı içinde Content hedefli geri bildirimler için desteklenir; desteklenmeyen rotalar insan incelemesine aktarılır.

### 7.2 İterasyon ve Tekrar Kontrolleri

Orchestrator aşağıdaki kontrolleri uygular:

- Maksimum iterasyon sayısı
- Maksimum tekrar deneme sayısı
- Açık durdurma koşulları
- Hata sınıflandırması
- Yinelenen çalıştırmaların önlenmesi
- İş akışı durumu tutarlılığı
- İnsan incelemesine yönlendirme kuralları

Tekrarlanan işlemler sonsuza kadar devam etmemelidir.

Başarısız bir işlem, kalite bulgusu ve insan incelemesi gereksinimi birbirinden farklı iş akışı koşulları olarak ele alınmalıdır.

## 8. İnsan İncelemesi ve Onay

İnsan incelemesi bilinçli olarak tasarlanmış bir kontrol noktasıdır.

Özellikle şu durumlarda önemlidir:

- Kanıtlar eksik olduğunda
- Kanıt kaynakları çeliştiğinde
- Telif hakkı veya lisans bilgileri belirsiz olduğunda
- İçerik editoryal değerlendirme gerektirdiğinde
- Kalite sonuçlarının insan tarafından yorumlanması gerektiğinde
- Nihai yayın kararı gerektiğinde

İnceleme yapan kişilerin bir kararın neden verildiğini anlayabilmesi için sistem değerlendirme ve kanıt geçmişini korumalıdır.

Teknik bir değerlendirme hukuki onay olarak sunulmamalıdır.

## 9. Hata Yönetimi ve Başarısızlık Senaryoları

İş akışı hataları açıkça ele almalıdır.

Örnekler:

| Senaryo | Beklenen Davranış |
|---|---|
| Kaynak toplama başarısız | Başarısızlık kaydedilir; kaynak başarıyla toplanmış gibi değerlendirilmez. |
| Kaynak değerlendirmesi eksik | Desteklenmeyen araştırma doğrulanmış materyal olarak aktarılmaz. |
| İçerik üretimi başarısız | Hata durumu korunur; sahte bir başarılı taslak oluşturulmaz. |
| Kanıt toplama başarısız | Başarısız kanıt kullanılabilir kanıttan ayrı tutulur. |
| Kanıt bütünlük kontrolü başarısız | İlgili kanıt geçerli kabul edilmez. |
| Kanıtlar çelişkili | Çelişki kaydedilir ve ek değerlendirme veya inceleme istenir. |
| Veri sözleşmesi doğrulaması başarısız | Geçersiz yapılandırılmış veri ilgili sınırda reddedilir. |
| Kalite değerlendirmesi başarısız | Değerlendirme hatası kalite kararından ayrı kaydedilir. |
| Tekrar sınırına ulaşıldı | Otomatik tekrar durdurulur ve gerektiğinde insan incelemesine yönlendirilir. |
| İnsan incelemesi çıktıyı reddetti | Onay verilmiş gibi işleme devam edilmez. |

Hata yönetimi izlenebilirliği korumalı ve başarısızlıkların sessizce başarılı sonuçlara dönüştürülmesini önlemelidir.

## 10. İş Akışı İzlenebilirliği

Kalıcı workflow kayıtları işlem geçmişinin anlaşılabilir olmasını sağlar.

Yararlı bilgiler şunlardır:

- İş akışı kimliği
- Destinasyon veya varlık kimliği
- Ajan adı ve sürümü
- İşlem aşaması
- Girdi ve çıktı referansları
- Değerlendirme kimliği
- İterasyon numarası
- Karar ve risk seviyesi
- Hata ayrıntıları
- İnsan incelemesi sonucu
- Zaman damgaları

İzlenebilirlik; hata ayıklama, denetlenebilirlik, maliyet analizi ve gelecekteki iş akışı iyileştirmelerine yardımcı olacaktır.

## 11. Mevcut ve Planlanan Yetenekler

| Yetenek | Mevcut Durum |
|---|---|
| Destinasyon keşfi | Geliştirildi |
| Araştırma kaynağı toplama ve değerlendirme | Geliştirildi |
| Destinasyon içerik üretimi | Geliştirildi |
| Görsel keşfi ve kanıt toplama | Geliştirildi |
| Görsel kullanım hakkı doğrulaması | Geliştirildi |
| Telif hakkı değerlendirmesi | Geliştirildi |
| Destinasyon içeriği kalite değerlendirmesi | Geliştirildi |
| Görsel adayları için kalite değerlendirmesi | Geliştirilmedi |
| Tam iş akışları için kalite değerlendirmesi | Geliştirilmedi |
| Destinasyon Orchestrator | Geliştirildi |
| Quality geri bildirimiyle düzeltme | Kısmen geliştirildi — yalnızca sınırlı Content rotası |
| Kalıcı iş akışı durumu yönetimi | Geliştirildi |
| Orchestrator ile destinasyon uçtan uca yürütme | Geliştirildi |

## 12. Sonuç

İş akışı mimarisi; keşif, araştırma, içerik üretimi, görsel işleme, telif hakkı değerlendirmesi ve kalite kontrolünü birbirinden ayrı süreçler olarak ele alır.

Her bileşenin tanımlanmış bir sorumluluğu vardır ve bileşenler yapılandırılmış veriler aracılığıyla iletişim kurar.

Mevcut uygulama uzman ajan yeteneklerini kalıcı bir destinasyon Orchestrator iş akışı üzerinden birbirine bağlar. Kalan çalışma son denetim, dokümantasyon ve dağıtım incelemesi ile yayına hazırlıktır.

İnsan denetimi ve kanıtların izlenebilirliği bu süreç boyunca temel önemini koruyacaktır.

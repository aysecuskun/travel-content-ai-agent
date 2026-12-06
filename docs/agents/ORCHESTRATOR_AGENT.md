
# Orchestrator Agent

**Document Version:** 1.0.0  
**Status:** Planned / Not Implemented  
**Component:** Orchestrator Agent  
**Project:** Travel Content AI Agent

---

# PART 1 — ENGLISH

## 1. Overview

The Orchestrator Agent is a planned central coordination component responsible for managing the execution flow of the specialized agents within the Travel Content AI Agent system.

Its primary purpose is to coordinate agent execution, manage workflow state, route structured feedback, control iteration limits, and enforce workflow-level approval gates.

The Orchestrator will not replace the responsibilities of specialized agents. Each specialist will remain responsible for its own domain-specific operations and decisions.

**Implementation status:** The Orchestrator Agent has not been implemented yet. This document describes the intended architecture and responsibilities.

## 2. Architectural Position

The Orchestrator is planned as the central workflow coordination layer.

It will coordinate the following components:

- Research Agent
- Content Agent
- Image Agent
- Copyright Agent
- Quality Agent

The Discovery Module will continue to provide research and discovery capabilities as a supporting module rather than operating as a separate agent.

```mermaid
flowchart TD
    A[Orchestrator Agent] --> B[Research Agent]
    B --> C[Content Agent]
    C --> D[Image Agent]
    D --> E[Copyright Agent]

    B --> F[Quality Agent]
    C --> F
    D --> F
    E --> F

    F --> G{Quality Decision}

    G -->|PASS| H[Human Review Gate]
    G -->|REWORK| I[Feedback Routing]
    G -->|REVIEW| H
    G -->|FAIL| J[Stop or Escalate]

    I --> A
    H --> K[Workflow Completion]
```

The diagram represents the planned workflow. It does not describe an already implemented execution pipeline.

## 3. Core Responsibilities

### 3.1 Workflow Coordination

The Orchestrator will:

- Initiate workflows.
- Determine which specialist agent should execute next.
- Coordinate the execution order of agents.
- Manage transitions between workflow stages.
- Track workflow completion and failure states.

It will coordinate execution without duplicating the internal responsibilities of individual agents.

### 3.2 Workflow State Management

The Orchestrator is expected to maintain workflow-level information, including:

- Workflow identifier.
- Current workflow stage.
- Execution status.
- Agent execution history.
- Current iteration.
- Maximum permitted iterations.
- Quality assessment results.
- Pending human approval requirements.
- Workflow errors and termination reasons.

The exact persistence model and state representation will be determined during implementation.

### 3.3 Feedback Routing

The Quality Agent evaluates results and produces structured feedback.

The Orchestrator will be responsible for interpreting the routing information and forwarding feedback to the appropriate specialist agent.

For example:

- Research-related feedback → Research Agent
- Content-related feedback → Content Agent
- Image-related feedback → Image Agent
- Copyright-related feedback → Copyright Agent

The Orchestrator will not independently rewrite or reinterpret specialist evaluation results.

### 3.4 Iteration and Retry Management

The Orchestrator will manage controlled workflow iterations.

Planned controls include:

- Maximum iteration limits.
- Bounded retry attempts.
- Prevention of infinite feedback loops.
- Tracking previous attempts.
- Stopping workflows when limits are reached.
- Handling recoverable and non-recoverable failures.

Retries must be controlled and must not cause unnecessary API calls or duplicated operations.

### 3.5 Human Approval Gates

Human oversight is a core architectural requirement.

The Orchestrator will enforce approval gates at designated workflow stages.

Examples include:

- Research result approval.
- Content draft approval.
- Copyright review.
- Final quality review.
- Publication authorization.

A successful technical assessment must not automatically be interpreted as legal approval or publication permission.

The system will not publish content automatically without the required human authorization.

### 3.6 Error Handling and Recovery

The Orchestrator is expected to manage workflow-level errors.

Planned responsibilities:

- Detect agent execution failures.
- Record error context.
- Determine whether an operation can be retried.
- Prevent uncontrolled retries.
- Stop or suspend workflows when necessary.
- Preserve execution history for troubleshooting.

Domain-specific errors will remain the responsibility of the relevant specialist components.

## 4. Responsibilities and Boundaries

| Component | Responsibility |
|---|---|
| Research Agent | Source discovery, collection, relevance and reliability evaluation |
| Content Agent | Evidence-based travel content generation |
| Image Agent | Image discovery, persistence, rights evidence collection and packaging |
| Copyright Agent | Structured copyright risk assessment |
| Quality Agent | Independent quality evaluation and structured feedback |
| Orchestrator Agent | Workflow coordination, state management, feedback routing and iteration control |

The Orchestrator must not:

- Perform source reliability evaluation.
- Generate travel content.
- Collect image-rights evidence.
- Repeat image-rights verification.
- Make copyright assessments independently.
- Replace the Quality Agent's evaluation logic.
- Grant legal approval.
- Authorize publication without the required human approval.

This separation keeps responsibilities explicit and reduces duplicated logic.

## 5. Planned Quality Feedback Loop

The planned feedback loop will work as follows:

1. The Orchestrator starts or resumes a workflow.
2. The appropriate specialist agent executes its task.
3. The Quality Agent evaluates the resulting output.
4. The Orchestrator receives the structured assessment.
5. The Orchestrator applies the corresponding workflow transition.

### Decision handling

| Quality Decision | Planned Orchestrator Action |
|---|---|
| PASS | Move to the required human review gate |
| REWORK | Check iteration limits and route feedback to the target agent |
| REVIEW | Suspend progression and request human review |
| FAIL | Stop or escalate the workflow |

For a REWORK decision:

1. Check whether the maximum iteration limit has been reached.
2. Identify the target agent from the structured feedback.
3. Forward the relevant findings and instructions.
4. Execute the required correction.
5. Request a new quality assessment.

If the iteration limit is reached, the workflow must stop or be escalated rather than entering an endless loop.

## 6. Planned Input and Output Contracts

The following structures are architectural proposals. They are not implemented contracts or existing Python classes.

### Potential workflow input

A future workflow request may contain:

- Workflow ID.
- Destination or subject information.
- Requested operations.
- Selected workflow configuration.
- Approval requirements.
- Execution limits.

### Potential workflow state

A future workflow state may contain:

- Workflow ID.
- Current stage.
- Current status.
- Current iteration.
- Maximum iterations.
- Agent execution records.
- Quality assessment references.
- Pending approvals.
- Error information.

### Potential workflow result

A future workflow result may provide:

- Workflow ID.
- Final workflow status.
- Completed stages.
- Agent execution summary.
- Quality assessment summary.
- Human approval status.
- Failure or termination details.

The final schemas will be designed when Orchestrator implementation begins.

## 7. Reliability and Safety Principles

The Orchestrator design will follow these principles:

- Explicit workflow transitions.
- Bounded retries and iterations.
- No uncontrolled execution loops.
- Clear separation of agent responsibilities.
- Human approval for sensitive decisions.
- No automatic publication.
- Traceable execution history.
- Controlled API usage and cost awareness.
- Safe handling of partial failures.
- No assumption that a successful agent execution guarantees a correct result.

## 8. Planned Testing Strategy

The Orchestrator will require dedicated unit, integration, and end-to-end tests.

Planned test areas:

| Test Area | Expected Verification |
|---|---|
| Workflow initialization | Workflow starts with the correct state |
| Agent routing | The correct specialist agent is invoked |
| State transitions | Workflow moves through valid states |
| Feedback routing | Quality feedback reaches the correct agent |
| Iteration limits | Maximum iterations are enforced |
| Retry handling | Retries remain bounded |
| PASS handling | Human approval gate is enforced |
| REVIEW handling | Workflow waits for human review |
| FAIL handling | Workflow stops or escalates |
| Error recovery | Failures are handled safely |
| Execution history | Workflow events remain traceable |
| Idempotency | Repeated operations do not create unintended duplicate effects |

End-to-end testing will be performed after the Orchestrator and its required agent integrations have been implemented.

## 9. Implementation Roadmap

The planned implementation sequence is:

1. Define workflow contracts.
2. Design workflow state management.
3. Implement workflow initialization and execution coordination.
4. Integrate specialist agents.
5. Integrate Quality Agent assessments.
6. Implement structured feedback routing.
7. Implement bounded iteration and retry controls.
8. Implement human approval gates.
9. Add workflow-level error handling.
10. Implement unit and integration tests.
11. Perform end-to-end workflow validation.

## 10. Current Status

**Status: Planned / Not Implemented**

The specialist agent components are being developed and documented independently.

The Orchestrator will be implemented after the responsibilities and contracts of the specialist agents have been established.

No functionality described in this document should be considered available in the current implementation until supported by code and tests.

---

# PART 2 — TÜRKÇE

## 1. Genel Bakış

Orchestrator Agent, Travel Content AI Agent sistemi içerisindeki uzmanlaşmış ajanların çalışma akışını yönetmek için planlanan merkezi koordinasyon bileşenidir.

Temel amacı; ajanların çalışmasını koordine etmek, iş akışının durumunu yönetmek, yapılandırılmış geri bildirimleri doğru ajanlara yönlendirmek, iterasyon sınırlarını kontrol etmek ve iş akışı seviyesindeki insan onay kapılarını uygulamaktır.

Orchestrator, uzmanlaşmış ajanların sorumluluklarını devralmayacaktır. Her uzman ajan kendi alanındaki işlemlerden ve değerlendirmelerden sorumlu olmaya devam edecektir.

**Geliştirme durumu:** Orchestrator Agent henüz geliştirilmemiştir. Bu doküman, planlanan mimariyi ve sorumlulukları açıklamaktadır.

## 2. Mimari Konumu

Orchestrator, sistemin merkezi iş akışı koordinasyon katmanı olarak tasarlanmaktadır.

Aşağıdaki bileşenlerin çalışmasını koordine edecektir:

- Research Agent
- Content Agent
- Image Agent
- Copyright Agent
- Quality Agent

Discovery Module ise ayrı bir ajan olarak değil, araştırma ve keşif yetenekleri sağlayan destekleyici bir modül olarak çalışmaya devam edecektir.

```mermaid
flowchart TD
    A[Orchestrator Agent] --> B[Research Agent]
    B --> C[Content Agent]
    C --> D[Image Agent]
    D --> E[Copyright Agent]

    B --> F[Quality Agent]
    C --> F
    D --> F
    E --> F

    F --> G{Quality Kararı}

    G -->|PASS| H[İnsan İnceleme Kapısı]
    G -->|REWORK| I[Geri Bildirim Yönlendirme]
    G -->|REVIEW| H
    G -->|FAIL| J[İş Akışını Durdur veya Üst Seviyeye Taşı]

    I --> A
    H --> K[İş Akışının Tamamlanması]
```

Bu şema planlanan iş akışını temsil etmektedir. Henüz geliştirilmiş bir çalışma hattını göstermemektedir.

## 3. Temel Sorumluluklar

### 3.1 İş Akışı Koordinasyonu

Orchestrator'ın sorumlulukları şunlar olacaktır:

- İş akışlarını başlatmak.
- Sıradaki görevi gerçekleştirecek uzman ajanı belirlemek.
- Ajanların çalışma sırasını koordine etmek.
- İş akışı aşamaları arasındaki geçişleri yönetmek.
- İş akışının tamamlanma ve başarısızlık durumlarını takip etmek.

Orchestrator, ajanların kendi iç sorumluluklarını tekrar uygulamadan yalnızca yürütme koordinasyonunu sağlayacaktır.

### 3.2 İş Akışı Durum Yönetimi

Orchestrator'ın aşağıdaki iş akışı bilgilerini yönetmesi planlanmaktadır:

- İş akışı kimliği.
- Mevcut iş akışı aşaması.
- Yürütme durumu.
- Ajan çalışma geçmişi.
- Mevcut iterasyon.
- İzin verilen maksimum iterasyon sayısı.
- Quality Agent değerlendirme sonuçları.
- Bekleyen insan onayları.
- İş akışı hataları ve durdurulma nedenleri.

Verilerin nasıl saklanacağı ve durum modelinin nasıl oluşturulacağı geliştirme aşamasında belirlenecektir.

### 3.3 Geri Bildirim Yönlendirme

Quality Agent, üretilen sonuçları değerlendirir ve yapılandırılmış geri bildirim oluşturur.

Orchestrator ise bu geri bildirimin doğru uzman ajana iletilmesinden sorumlu olacaktır.

Örnek yönlendirmeler:

- Research ile ilgili geri bildirim → Research Agent
- Content ile ilgili geri bildirim → Content Agent
- Image ile ilgili geri bildirim → Image Agent
- Copyright ile ilgili geri bildirim → Copyright Agent

Orchestrator, uzman ajanların değerlendirme sonuçlarını bağımsız olarak yeniden yazmayacak veya değiştirmeyecektir.

### 3.4 İterasyon ve Yeniden Deneme Yönetimi

Orchestrator, kontrollü iş akışı iterasyonlarını yönetecektir.

Planlanan kontroller:

- Maksimum iterasyon sınırı.
- Sınırlı yeniden deneme sayısı.
- Sonsuz geri bildirim döngülerinin engellenmesi.
- Önceki denemelerin takip edilmesi.
- Sınıra ulaşıldığında iş akışının durdurulması.
- Kurtarılabilir ve kurtarılamaz hataların yönetilmesi.

Yeniden denemeler kontrollü olmalı; gereksiz API çağrılarına veya yinelenen işlemlere neden olmamalıdır.

### 3.5 İnsan Onay Kapıları

İnsan denetimi sistem mimarisinin temel gereksinimlerinden biridir.

Orchestrator, belirlenmiş iş akışı aşamalarında insan onay kapılarını uygulayacaktır.

Örnekler:

- Araştırma sonuçlarının onaylanması.
- İçerik taslağının onaylanması.
- Telif hakkı incelemesi.
- Son kalite incelemesi.
- Yayınlama yetkilendirmesi.

Teknik bir değerlendirmenin başarılı olması, otomatik olarak hukuki onay veya yayınlama izni anlamına gelmemelidir.

Gerekli insan yetkilendirmesi olmadan sistem otomatik yayınlama yapmayacaktır.

### 3.6 Hata Yönetimi ve Kurtarma

Orchestrator'ın iş akışı seviyesindeki hataları yönetmesi planlanmaktadır.

Planlanan sorumluluklar:

- Ajan yürütme hatalarını tespit etmek.
- Hata bağlamını kaydetmek.
- Bir işlemin yeniden denenebilir olup olmadığını belirlemek.
- Kontrolsüz yeniden denemeleri engellemek.
- Gerektiğinde iş akışını durdurmak veya askıya almak.
- Sorun giderme için yürütme geçmişini korumak.

Alanlara özgü hatalar ilgili uzman bileşenlerin sorumluluğunda kalacaktır.

## 4. Sorumluluklar ve Sınırlar

| Bileşen | Sorumluluk |
|---|---|
| Research Agent | Kaynak keşfi, veri toplama, alaka düzeyi ve güvenilirlik değerlendirmesi |
| Content Agent | Kanıta dayalı seyahat içeriği üretimi |
| Image Agent | Görsel keşfi, kayıt, hak kanıtlarının toplanması ve paketlenmesi |
| Copyright Agent | Yapılandırılmış telif hakkı risk değerlendirmesi |
| Quality Agent | Bağımsız kalite değerlendirmesi ve yapılandırılmış geri bildirim |
| Orchestrator Agent | İş akışı koordinasyonu, durum yönetimi, geri bildirim yönlendirme ve iterasyon kontrolü |

Orchestrator aşağıdaki işlemleri yapmamalıdır:

- Kaynak güvenilirliğini değerlendirmek.
- Seyahat içeriği üretmek.
- Görsel haklarına ilişkin kanıt toplamak.
- Görsel hak doğrulamasını tekrar gerçekleştirmek.
- Bağımsız olarak telif hakkı değerlendirmesi yapmak.
- Quality Agent'ın değerlendirme mantığını yeniden uygulamak.
- Hukuki onay vermek.
- Gerekli insan onayı olmadan yayınlama yetkisi vermek.

Bu sorumluluk ayrımı, bileşenlerin görevlerini netleştirir ve aynı iş mantığının birden fazla yerde uygulanmasını önler.

## 5. Planlanan Quality Geri Bildirim Döngüsü

Planlanan geri bildirim döngüsü şu şekilde çalışacaktır:

1. Orchestrator bir iş akışını başlatır veya devam ettirir.
2. İlgili uzman ajan görevini gerçekleştirir.
3. Quality Agent ortaya çıkan sonucu değerlendirir.
4. Orchestrator yapılandırılmış değerlendirme sonucunu alır.
5. Orchestrator ilgili iş akışı geçişini uygular.

### Kararların yönetimi

| Quality Kararı | Planlanan Orchestrator İşlemi |
|---|---|
| PASS | Gerekli insan inceleme aşamasına geç |
| REWORK | İterasyon sınırını kontrol et ve geri bildirimi hedef ajana yönlendir |
| REVIEW | İş akışını beklet ve insan incelemesi talep et |
| FAIL | İş akışını durdur veya üst seviyeye taşı |

REWORK kararı alındığında:

1. Maksimum iterasyon sınırına ulaşılıp ulaşılmadığını kontrol et.
2. Yapılandırılmış geri bildirimdeki hedef ajanı belirle.
3. İlgili bulguları ve talimatları ajana ilet.
4. Gerekli düzeltmenin gerçekleştirilmesini sağla.
5. Yeni bir kalite değerlendirmesi talep et.

İterasyon sınırına ulaşıldığında sonsuz bir döngüye girilmemeli; iş akışı durdurulmalı veya incelemeye yönlendirilmelidir.

## 6. Planlanan Girdi ve Çıktı Sözleşmeleri

Aşağıdaki yapılar mimari önerilerdir. Henüz uygulanmış sözleşmeler veya mevcut Python sınıfları değildir.

### Olası iş akışı girdisi

Gelecekte bir iş akışı isteği şu bilgileri içerebilir:

- İş akışı kimliği.
- Destinasyon veya konu bilgileri.
- Talep edilen işlemler.
- Seçilen iş akışı yapılandırması.
- Onay gereksinimleri.
- Yürütme sınırları.

### Olası iş akışı durumu

Gelecekteki iş akışı durumu şu bilgileri içerebilir:

- İş akışı kimliği.
- Mevcut aşama.
- Mevcut durum.
- Mevcut iterasyon.
- Maksimum iterasyon sayısı.
- Ajan yürütme kayıtları.
- Kalite değerlendirme referansları.
- Bekleyen onaylar.
- Hata bilgileri.

### Olası iş akışı sonucu

Gelecekteki iş akışı sonucu şu bilgileri sağlayabilir:

- İş akışı kimliği.
- Nihai iş akışı durumu.
- Tamamlanan aşamalar.
- Ajan yürütme özeti.
- Kalite değerlendirme özeti.
- İnsan onay durumu.
- Hata veya durdurulma ayrıntıları.

Nihai şemalar Orchestrator geliştirmesi başladığında tasarlanacaktır.

## 7. Güvenilirlik ve Güvenlik İlkeleri

Orchestrator tasarımı aşağıdaki ilkeleri izleyecektir:

- Açık ve tanımlı iş akışı geçişleri.
- Sınırlı yeniden deneme ve iterasyon sayısı.
- Kontrolsüz yürütme döngülerinin engellenmesi.
- Ajan sorumluluklarının açık biçimde ayrılması.
- Hassas kararlar için insan onayı.
- Otomatik yayınlama yapılmaması.
- İzlenebilir yürütme geçmişi.
- Kontrollü API kullanımı ve maliyet farkındalığı.
- Kısmi başarısızlıkların güvenli yönetimi.
- Bir ajanın başarılı çalışmasının sonucun doğru olduğunu garanti ettiği varsayımından kaçınılması.

## 8. Planlanan Test Stratejisi

Orchestrator için özel birim, entegrasyon ve uçtan uca testler hazırlanacaktır.

Planlanan test alanları:

| Test Alanı | Doğrulanması Beklenen Davranış |
|---|---|
| İş akışı başlatma | İş akışının doğru durumla başlaması |
| Ajan yönlendirme | Doğru uzman ajanın çağrılması |
| Durum geçişleri | İş akışının geçerli durumlar arasında ilerlemesi |
| Geri bildirim yönlendirme | Quality geri bildiriminin doğru ajana ulaşması |
| İterasyon sınırları | Maksimum iterasyon sayısının uygulanması |
| Yeniden deneme yönetimi | Yeniden denemelerin sınırlandırılması |
| PASS yönetimi | İnsan onay kapısının uygulanması |
| REVIEW yönetimi | İş akışının insan incelemesini beklemesi |
| FAIL yönetimi | İş akışının durdurulması veya üst seviyeye taşınması |
| Hata kurtarma | Hataların güvenli biçimde yönetilmesi |
| Yürütme geçmişi | İş akışı olaylarının izlenebilir olması |
| Idempotency | Tekrarlanan işlemlerin istenmeyen mükerrer etkilere neden olmaması |

Uçtan uca testler, Orchestrator ve gerekli ajan entegrasyonları tamamlandıktan sonra gerçekleştirilecektir.

## 9. Geliştirme Yol Haritası

Planlanan geliştirme sırası:

1. İş akışı sözleşmelerinin tanımlanması.
2. İş akışı durum yönetiminin tasarlanması.
3. İş akışı başlatma ve yürütme koordinasyonunun geliştirilmesi.
4. Uzman ajanların entegre edilmesi.
5. Quality Agent değerlendirmelerinin entegre edilmesi.
6. Yapılandırılmış geri bildirim yönlendirmesinin geliştirilmesi.
7. Sınırlı iterasyon ve yeniden deneme kontrollerinin eklenmesi.
8. İnsan onay kapılarının uygulanması.
9. İş akışı seviyesinde hata yönetiminin geliştirilmesi.
10. Birim ve entegrasyon testlerinin yazılması.
11. Uçtan uca iş akışı doğrulamasının gerçekleştirilmesi.

## 10. Mevcut Durum

**Durum: Planlandı / Henüz Geliştirilmedi**

Uzmanlaşmış ajan bileşenleri birbirinden bağımsız olarak geliştirilmekte ve dokümante edilmektedir.

Orchestrator, uzman ajanların sorumlulukları ve sözleşmeleri netleştirildikten sonra geliştirilecektir.

Kod ve testlerle doğrulanmadığı sürece bu dokümanda açıklanan hiçbir özellik mevcut sistemde uygulanmış kabul edilmemelidir.

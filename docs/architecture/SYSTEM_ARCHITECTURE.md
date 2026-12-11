
# System Architecture

**Project:** Travel Content AI Agent  
**Document Version:** 1.0.0  
**Last Updated:** 2026-12-11  
**Status:** Architecture Documentation

---

# PART I — ENGLISH

## 1. Overview

Travel Content AI Agent is a modular, evidence-oriented AI agent system designed to research travel destinations, generate destination content, discover images, assess image-rights evidence, and evaluate output quality.

The system aims to provide a reliable and extensible foundation for travel content production through clearly separated responsibilities, structured data contracts, deterministic validation, AI-assisted generation, and human oversight.

The initial implementation focuses on destinations in Türkiye, with Istanbul as the pilot area. The architecture is designed to support future expansion to multiple countries, languages, destination categories, and external service providers.

## 2. Architectural Principles

### 2.1 Separation of Responsibilities

Each specialist agent has a clearly defined responsibility and operates within its own boundaries.

An agent should consume validated outputs from other components instead of repeating their responsibilities.

- **Research Agent:** Evaluates research sources.
- **Content Agent:** Generates destination content.
- **Image Agent:** Coordinates image discovery and rights-evidence collection.
- **Copyright Agent:** Assesses image-rights evidence.
- **Quality Agent:** Evaluates supported outputs and produces structured findings.
- **Orchestrator Agent:** Coordinates specialist-agent execution, workflow state, supported quality-feedback routing, checkpoints, and human-review escalation.

### 2.2 Evidence Before Decisions

Important system decisions should be traceable to their supporting evidence.

The system distinguishes between:

- Source discovery
- Source evaluation
- Content generation
- Image discovery
- Rights-evidence collection
- Evidence integrity verification
- Copyright assessment
- Quality assessment
- Human review

Finding a source or receiving provider metadata does not automatically make the information trustworthy.

### 2.3 Deterministic and LLM-Based Processing

The architecture uses different processing approaches depending on the task.

**LLM-based processing** is suitable for:

- Generating destination stories
- Transforming research material into readable content
- Producing multilingual text
- Assisting with language-based tasks

**Deterministic processing** is suitable for:

- Validating structured data
- Checking required fields
- Verifying evidence references
- Checking exact quotation matches
- Validating evidence hashes
- Enforcing policy rules
- Validating agent contracts

LLM output is not considered automatically correct. It must pass the relevant validation and review processes.

### 2.4 Human Oversight

The system is designed to keep critical decisions under human control.

Human review is particularly important for:

- Destination content approval
- Copyright and licensing concerns
- Missing or conflicting evidence
- Uncertain assessment results
- Final publication decisions

No agent in the current implementation independently authorizes public publication.

### 2.5 Provider Independence and Cost Awareness

The architecture aims to avoid unnecessary dependency on a single AI model or external data provider.

External services should be replaceable through well-defined interfaces.

The system also aims to reduce unnecessary API calls by:

- Reusing persisted results
- Avoiding repeated evaluations
- Separating discovery from verification
- Using deterministic checks when an LLM is not necessary
- Applying explicit limits to processing and generation

## 3. High-Level Architecture

The following diagram represents the implemented destination workflow at a high level. Optional image processing and human-review gates depend on the request and agent outcomes.

The Discovery Module is a supporting system component, not a sixth specialist agent.

```mermaid
flowchart TD
    USER["Human Operator"]
    DISCOVERY["Discovery Module"]
    ORCHESTRATOR["Orchestrator Agent<br/>(Implemented)"]

    RESEARCH["Research Agent"]
    CONTENT["Content Agent"]
    IMAGE["Image Agent"]
    COPYRIGHT["Copyright Agent"]
    QUALITY["Quality Agent"]

    REVIEW["Human Review and Approval"]
    OUTPUT["Approved Outputs"]

    USER --> DISCOVERY
    DISCOVERY --> ORCHESTRATOR

    ORCHESTRATOR --> RESEARCH
    RESEARCH --> ORCHESTRATOR

    ORCHESTRATOR --> CONTENT
    CONTENT --> ORCHESTRATOR

    ORCHESTRATOR --> IMAGE
    IMAGE --> ORCHESTRATOR

    ORCHESTRATOR --> COPYRIGHT
    COPYRIGHT --> ORCHESTRATOR

    ORCHESTRATOR --> QUALITY
    QUALITY --> ORCHESTRATOR

    ORCHESTRATOR --> REVIEW
    REVIEW --> OUTPUT
```

**Implementation note:** The destination workflow is implemented and covered by integration and end-to-end tests. Candidate Review can pause the workflow; Content-only rework is bounded; stale recovery quarantines records rather than automatically replaying agents. Publication still requires human review.

## 4. System Components

### 4.1 Discovery Module

**Status:** Implemented

The Discovery Module identifies potential travel destinations and stores discovery results.

Responsibilities:

- Running destination discovery operations
- Collecting destination candidates
- Avoiding duplicate catalog entries
- Recording discovery evidence
- Supporting candidate evaluation and selection

The module separates destination discovery from subsequent research and content-generation processes.

### 4.2 Research Agent

**Status:** Implemented

The Research Agent is responsible for collecting and evaluating information about travel destinations.

Responsibilities:

- Working with discovered destinations
- Collecting relevant source information
- Evaluating source relevance
- Evaluating source reliability
- Recording source evidence
- Providing research material for content generation

Research evaluation belongs to this agent and its supporting services.

Other agents should not independently recalculate the Research Agent's relevance and reliability scores.

### 4.3 Content Agent

**Status:** Implemented

The Content Agent transforms evaluated research material into structured destination content.

Responsibilities:

- Preparing content-generation input
- Using an LLM to generate destination content
- Producing structured content sections
- Maintaining source references
- Validating evidence quotations
- Saving generated content for human review

The current content structure includes:

- Story
- Legends
- Why Visit
- Visitor Tips

Generated content is not automatically approved for publication.

### 4.4 Image Agent

**Status:** Implemented

The Image Agent coordinates image discovery and the collection of image-rights evidence.

Responsibilities:

- Discovering image candidates
- Persisting image candidates
- Collecting provider and source-page evidence
- Coordinating image-rights verification
- Building a structured image evidence package
- Handing the package to the Copyright Agent

The Image Agent does not independently make a legal determination that an image is safe to publish.

Image discovery and copyright assessment are separate responsibilities.

### 4.5 Copyright Agent

**Status:** Implemented

The Copyright Agent assesses the image-rights evidence package received from the Image Agent.

Responsibilities:

- Validating the evidence package
- Checking evidence integrity
- Evaluating evidence completeness
- Identifying missing or conflicting information
- Checking license and attribution consistency
- Producing a structured copyright assessment
- Persisting assessment results

The Copyright Agent does not establish legal ownership or provide legal approval.

Its assessment is a technical and policy-based evaluation of the available evidence.

The current implementation deliberately does not authorize automatic publication.

### 4.6 Quality Agent

**Status:** Implemented — Destination Content Scope

The Quality Agent evaluates supported outputs and produces structured quality assessments.

Its currently implemented assessment scope is destination content.

Responsibilities:

- Checking destination content structure
- Checking required content sections
- Validating source references
- Checking evidence quotations
- Checking relevant research and workflow conditions
- Producing structured findings and feedback
- Assigning a quality decision and risk level

Current quality decisions:

- PASS
- REWORK
- REVIEW
- FAIL

The Quality Agent does not:

- Invoke other agents
- Retry failed operations
- Route workflow execution
- Persist overall workflow state
- Authorize publication

The Quality Agent evaluates and reports. Workflow sequencing and supported feedback routing belong to the implemented Orchestrator.

Although quality contracts define additional subject types such as image candidates and workflows, assessment engines for those subject types have not yet been implemented.

### 4.7 Orchestrator Agent

**Status:** Implemented — destination workflow orchestration

The Orchestrator coordinates the existing Research, Content, Image, Copyright, and Quality Agents. Specialist agents retain their own domain logic.

Implemented responsibilities:

- Determining which agent should execute next
- Passing validated outputs between agents
- Managing workflow state
- Managing iteration and retry limits
- Processing structured quality feedback
- Deciding whether rework is required
- Managing workflow stop conditions
- Directing uncertain cases to human review
- Maintaining workflow history

The Orchestrator will not replace specialist agents' internal responsibilities.

For example, it will not independently repeat source reliability evaluation or image-rights evidence verification.

## 5. Implemented Destination Workflow

The implemented workflow is a controlled process with structured feedback and explicit human-review and publication-safety gates.

The Orchestrator coordinates execution, while specialist agents perform their own tasks.

The Quality Agent evaluates supported outputs and returns structured findings.

The Orchestrator interprets those findings and decides whether to continue, request supported Content rework, direct the case to human review, or stop the workflow.

```mermaid
flowchart TD
    START["Start"]
    DISCOVERY["Destination Discovery"]
    RESEARCH["Research Agent"]
    CONTENT["Content Agent"]
    IMAGE["Image Agent"]
    COPYRIGHT["Copyright Agent"]
    QUALITY["Quality Agent"]
    DECISION{"Quality Decision"}
    REWORK["Content Agent Rework with Feedback"]
    HUMAN["Human Review"]
    APPROVAL{"Human Decision"}
    END["Approved for Next Stage"]
    STOP["Stop or Reject"]

    START --> DISCOVERY
    DISCOVERY --> RESEARCH
    RESEARCH --> CONTENT
    CONTENT --> IMAGE
    IMAGE --> COPYRIGHT
    COPYRIGHT --> QUALITY
    QUALITY --> DECISION

    DECISION -->|REWORK| REWORK
    REWORK --> CONTENT

    DECISION -->|REVIEW| HUMAN
    DECISION -->|PASS| HUMAN
    DECISION -->|FAIL| HUMAN

    HUMAN --> APPROVAL
    APPROVAL -->|Approved| END
    APPROVAL -->|Rejected| STOP
```

**Implementation note:** Research, Candidate Review, Content, optional Image/Copyright, Quality, and Human Review are coordinated by the implemented Orchestrator. Only Content-targeted REWORK is automatically supported; unsupported routes are escalated.

The diagram does not imply that every destination must always pass through every agent. Current routing is defined by the implemented Orchestrator and its request options.

## 6. Agent Communication and Data Contracts

Agents should communicate through explicit and validated data structures rather than implicit assumptions.

The project uses structured contracts to define:

- Input data
- Output data
- Decision values
- Evidence references
- Assessment findings
- Feedback instructions
- Risk levels
- Agent identity and version information

Pydantic models are used for contract validation.

Strict validation helps prevent unexpected fields, invalid values, and incompatible data from silently passing between components.

### 6.1 Quality Assessment Contract

The Quality Agent uses structured assessment contracts.

The current contract includes:

- Assessment identity
- Workflow and subject information
- Iteration number
- Quality decision
- Risk level
- Quality checks
- Findings
- Feedback
- Human-review requirement
- Publication-safety constraint
- Agent and policy version information

The contract supports multiple subject types, but the assessment engine currently evaluates destination content only.

### 6.2 Image Evidence Package

The Image Agent produces a structured evidence package for the Copyright Agent.

The package can contain information about:

- Image identity
- Source information
- Creator and attribution
- License information
- Permission claims
- Evidence records
- Evidence integrity
- Preliminary assessment

The package represents collected and structured evidence. It does not itself establish legal ownership or grant publication permission.

### 6.3 Copyright Assessment Contract

The Copyright Agent produces a structured assessment based on the image evidence package.

The assessment records:

- Assessment checks
- Findings
- Risk level
- Decision
- Evidence references
- Review requirements
- Publication restrictions

The current implementation keeps human review required and publication permission disabled.

## 7. Evidence and Trust Architecture

Evidence provenance and integrity are fundamental to the system.

### 7.1 Research Evidence

Research evidence records the sources used to support destination information.

The system evaluates source relevance and reliability during the research process.

The Content Agent uses the resulting research material and maintains references to supporting sources.

The Quality Agent checks supported source references and evidence quotations. It does not replace the Research Agent's source evaluation process.

### 7.2 Image Rights Evidence

Image-rights evidence is collected and evaluated through separate stages.

The current design distinguishes:

1. Image discovery
2. Candidate persistence
3. Evidence collection
4. Evidence extraction
5. Evidence integrity verification
6. Rights verification
7. Evidence package construction
8. Copyright assessment

Evidence records can include provider metadata, source pages, revision history, author profiles, original publication information, explicit permission, and license terms.

### 7.3 Integrity Verification

The image-rights pipeline uses SHA-256 hashes to support integrity checks.

A valid hash can help detect whether stored evidence content has changed.

However, integrity verification does not prove that the original claim is true, that a person owns an image, or that a license is legally applicable.

### 7.4 Discovery Is Not Verification

External discovery providers help locate information and candidate resources.

Discovery results are not treated as authoritative proof.

For example, a search result or provider metadata may identify an image, but the system still needs source evidence and rights assessment.

Tavily is treated as a discovery provider, not as a source of truth.

## 8. Quality and Feedback Architecture

Quality assessment is separated from workflow orchestration.

The Quality Agent is responsible for evaluating supported outputs and returning structured results.

The implemented Orchestrator is responsible for interpreting those results and controlling supported workflow execution.

The intended separation is:

| Responsibility | Component |
|---|---|
| Evaluate output | Quality Agent |
| Produce findings | Quality Agent |
| Produce structured feedback | Quality Agent |
| Decide whether to rework | Orchestrator |
| Select the next agent | Orchestrator |
| Enforce retry and iteration limits | Orchestrator |
| Request human review | Orchestrator |
| Approve publication | Authorized human process |

A quality decision is not a publication authorization.

A PASS result indicates that the evaluated output passed the checks implemented for that assessment scope. It does not establish universal correctness or legal approval.

## 9. Data and Persistence Architecture

The application uses Django and a relational database to manage catalog records, discovery results, source evidence, content drafts, image candidates, rights evidence, and assessments.

Persistence supports:

- Tracking discovery operations
- Maintaining destination catalog records
- Recording source information
- Storing generated content drafts
- Maintaining image candidate records
- Preserving image-rights evidence
- Recording verification history
- Persisting copyright assessments

Historical evidence and assessment records are important for traceability.

The system should avoid silently overwriting important decision history.

## 10. Security and Safety Boundaries

The architecture follows conservative processing principles.

Key boundaries include:

- External provider metadata is not automatically trusted.
- Evidence integrity is not equivalent to factual or legal validity.
- Missing or conflicting evidence must not be treated as proof of permission.
- LLM output must be validated.
- Structured agent contracts must be enforced.
- Copyright assessment is not legal advice.
- Quality assessment does not authorize publication.
- Human approval remains necessary for critical decisions.

The system should prefer REVIEW or REJECT outcomes when evidence is insufficient rather than making unsupported positive assumptions.

## 11. Testing Strategy

Testing is an essential part of the architecture.

The project uses multiple levels of testing:

- Contract validation tests
- Deterministic engine unit tests
- Service-layer tests
- Agent-level tests
- Integration tests
- Django system checks
- Migration checks

The goal is to verify not only successful outputs but also failure conditions, invalid inputs, missing evidence, conflicting evidence, and safety constraints.

Agent-specific test results should be documented in their corresponding agent documentation and project progress records.

## 12. Current Implementation Status

The following table distinguishes implemented components from planned work.

| Component | Status | Current Scope |
|---|---|---|
| Discovery Module | Implemented | Destination discovery and candidate management |
| Research Agent | Implemented | Source collection and evaluation |
| Content Agent | Implemented | Structured destination content generation |
| Image Agent | Implemented | Image discovery and evidence packaging |
| Copyright Agent | Implemented | Image-rights evidence assessment |
| Quality Agent | Implemented | Destination content assessment |
| Orchestrator Agent | Implemented | Durable destination workflow coordination and human-review routing |
| Quality feedback loop | Partially implemented | Bounded Content-only rework; other routes escalated |
| Quality assessment for images | Planned | Not implemented |
| Quality assessment for workflows | Planned | Not implemented |
| Creator / Photographer Registry | Planned | Creator attribution and visibility |
| End-to-end orchestrated workflow | Implemented | Destination workflow integration and E2E coverage |

## 13. Future Architecture Considerations

Potential future improvements include:

- Expanding quality assessment to additional subject types
- Introducing creator and photographer attribution records
- Supporting additional image providers
- Expanding multilingual and multi-country capabilities
- Improving observability and cost tracking

These items are future considerations and should not be interpreted as completed functionality.

## 14. Conclusion

Travel Content AI Agent is being developed as an evidence-oriented, modular agent system.

Its architecture separates research, generation, image discovery, copyright assessment, and quality evaluation into distinct responsibilities.

Deterministic validation, structured contracts, evidence traceability, conservative rights assessment, and human oversight are central design principles.

The destination Orchestrator now connects the specialist capabilities into a controlled and tested workflow. The current engineering milestone is the final audit, documentation reconciliation, and release preparation.

---

# BÖLÜM II — TÜRKÇE

## 1. Genel Bakış

Travel Content AI Agent; seyahat destinasyonlarını araştırmak, destinasyon içerikleri üretmek, görseller keşfetmek, görsel kullanım haklarına ilişkin kanıtları değerlendirmek ve çıktı kalitesini kontrol etmek amacıyla tasarlanmış modüler, kanıt odaklı bir yapay zekâ ajan sistemidir.

Sistem; sorumlulukların ayrıştırılması, yapılandırılmış veri sözleşmeleri, deterministik doğrulama, yapay zekâ destekli içerik üretimi ve insan denetimi aracılığıyla güvenilir ve genişletilebilir bir seyahat içeriği üretim altyapısı oluşturmayı hedefler.

İlk uygulama kapsamı Türkiye'deki destinasyonlara odaklanır. İstanbul pilot bölge olarak belirlenmiştir. Mimari; gelecekte farklı ülkelerin, dillerin, destinasyon kategorilerinin ve harici servis sağlayıcılarının desteklenebileceği şekilde tasarlanmıştır.

## 2. Mimari İlkeler

### 2.1 Sorumlulukların Ayrıştırılması

Her uzman ajan açıkça tanımlanmış bir sorumluluğa sahiptir ve kendi görev sınırları içerisinde çalışır.

Bir ajan, diğer bileşenlerin sorumluluklarını tekrar etmek yerine onların doğrulanmış çıktılarını kullanmalıdır.

- **Research Agent:** Araştırma kaynaklarını değerlendirir.
- **Content Agent:** Destinasyon içeriklerini üretir.
- **Image Agent:** Görsel keşfini ve kullanım hakkı kanıtlarının toplanmasını koordine eder.
- **Copyright Agent:** Görsel kullanım haklarına ilişkin kanıtları değerlendirir.
- **Quality Agent:** Desteklenen çıktıları değerlendirir ve yapılandırılmış bulgular üretir.
- **Orchestrator Agent:** Uzman ajanların çalışmasını, workflow durumunu, desteklenen kalite geri bildirimlerini, checkpoint kayıtlarını ve insan incelemesine yönlendirmeyi koordine eder.

### 2.2 Kararlardan Önce Kanıt

Sistemde alınan önemli kararlar, bu kararları destekleyen kanıtlara kadar izlenebilir olmalıdır.

Sistem aşağıdaki süreçleri birbirinden ayırır:

- Kaynak keşfi
- Kaynak değerlendirmesi
- İçerik üretimi
- Görsel keşfi
- Kullanım hakkı kanıtlarının toplanması
- Kanıt bütünlüğünün doğrulanması
- Telif hakkı değerlendirmesi
- Kalite değerlendirmesi
- İnsan incelemesi

Bir kaynağın bulunması veya sağlayıcıdan metadata alınması, elde edilen bilginin otomatik olarak güvenilir olduğu anlamına gelmez.

### 2.3 Deterministik ve LLM Tabanlı İşleme

Mimari, yapılacak görevin niteliğine göre farklı işleme yöntemleri kullanır.

**LLM tabanlı işlemler** aşağıdaki görevler için uygundur:

- Destinasyon hikâyeleri üretmek
- Araştırma materyallerini okunabilir içeriklere dönüştürmek
- Çok dilli metinler üretmek
- Dil tabanlı görevlerde yardımcı olmak

**Deterministik işlemler** ise aşağıdaki görevler için uygundur:

- Yapılandırılmış verileri doğrulamak
- Zorunlu alanları kontrol etmek
- Kanıt referanslarını doğrulamak
- Alıntıların kaynak metinle birebir eşleşmesini kontrol etmek
- Kanıt hash değerlerini kontrol etmek
- Politika kurallarını uygulamak
- Ajan veri sözleşmelerini doğrulamak

LLM tarafından üretilen çıktı otomatik olarak doğru kabul edilmez. İlgili doğrulama ve inceleme süreçlerinden geçmelidir.

### 2.4 İnsan Denetimi

Sistem, kritik kararların insan kontrolünde kalmasını sağlayacak şekilde tasarlanmıştır.

İnsan incelemesi özellikle şu konularda önemlidir:

- Destinasyon içeriğinin onaylanması
- Telif hakkı ve lisans konuları
- Eksik veya çelişkili kanıtlar
- Belirsiz değerlendirme sonuçları
- Nihai yayın kararları

Mevcut uygulamada hiçbir ajan tek başına herkese açık yayın izni vermez.

### 2.5 Sağlayıcı Bağımsızlığı ve Maliyet Bilinci

Mimari, tek bir yapay zekâ modeline veya harici veri sağlayıcısına gereksiz bağımlılık oluşturmamayı hedefler.

Harici servisler, açıkça tanımlanmış arayüzler aracılığıyla değiştirilebilir olmalıdır.

Sistem ayrıca gereksiz API çağrılarını azaltmayı hedefler:

- Kaydedilmiş sonuçları yeniden kullanmak
- Tekrarlanan değerlendirmelerden kaçınmak
- Keşif ve doğrulama süreçlerini ayırmak
- LLM gerekmeyen durumlarda deterministik kontroller kullanmak
- İşleme ve içerik üretimi için açık sınırlar belirlemek

## 3. Üst Düzey Mimari

Aşağıdaki diyagram geliştirilmiş destinasyon iş akışını üst düzeyde göstermektedir. İsteğe bağlı görsel işleme ve insan incelemesi, isteğe ve ajan sonuçlarına bağlıdır.

Discovery Module, sistemi destekleyen bir modüldür; altıncı bir uzman ajan değildir.

```mermaid
flowchart TD
    USER["İnsan Operatör"]
    DISCOVERY["Discovery Module / Keşif Modülü"]
    ORCHESTRATOR["Orchestrator Agent<br/>(Geliştirildi)"]

    RESEARCH["Research Agent"]
    CONTENT["Content Agent"]
    IMAGE["Image Agent"]
    COPYRIGHT["Copyright Agent"]
    QUALITY["Quality Agent"]

    REVIEW["İnsan İncelemesi ve Onayı"]
    OUTPUT["Onaylanmış Çıktılar"]

    USER --> DISCOVERY
    DISCOVERY --> ORCHESTRATOR

    ORCHESTRATOR --> RESEARCH
    RESEARCH --> ORCHESTRATOR

    ORCHESTRATOR --> CONTENT
    CONTENT --> ORCHESTRATOR

    ORCHESTRATOR --> IMAGE
    IMAGE --> ORCHESTRATOR

    ORCHESTRATOR --> COPYRIGHT
    COPYRIGHT --> ORCHESTRATOR

    ORCHESTRATOR --> QUALITY
    QUALITY --> ORCHESTRATOR

    ORCHESTRATOR --> REVIEW
    REVIEW --> OUTPUT
```

**Uygulama notu:** Destinasyon iş akışı geliştirilmiş ve entegrasyon/uçtan uca testlerle doğrulanmıştır. Candidate Review süreci duraklatabilir; Content düzeltmesi sınırlıdır; eski workflow kayıtları ajanları otomatik tekrar çalıştırmak yerine insan incelemesine alınır. Yayın için insan onayı gerekir.

## 4. Sistem Bileşenleri

### 4.1 Discovery Module — Keşif Modülü

**Durum:** Geliştirildi

Discovery Module, potansiyel seyahat destinasyonlarını belirler ve keşif sonuçlarını kaydeder.

Sorumlulukları:

- Destinasyon keşif işlemlerini yürütmek
- Destinasyon adaylarını toplamak
- Katalogda yinelenen kayıtları önlemek
- Keşif kanıtlarını kaydetmek
- Aday değerlendirme ve seçim süreçlerini desteklemek

Bu modül, destinasyon keşfini daha sonra gerçekleştirilecek araştırma ve içerik üretimi süreçlerinden ayırır.

### 4.2 Research Agent — Araştırma Ajanı

**Durum:** Geliştirildi

Research Agent, seyahat destinasyonları hakkında bilgi toplamak ve bu bilgileri değerlendirmekten sorumludur.

Sorumlulukları:

- Keşfedilmiş destinasyonlar üzerinde çalışmak
- İlgili kaynak bilgilerini toplamak
- Kaynakların ilgililik düzeyini değerlendirmek
- Kaynakların güvenilirliğini değerlendirmek
- Kaynak kanıtlarını kaydetmek
- İçerik üretimi için araştırma materyali sağlamak

Araştırma değerlendirmesi bu ajanın ve onu destekleyen servislerin sorumluluğundadır.

Diğer ajanlar, Research Agent tarafından hesaplanan ilgililik ve güvenilirlik puanlarını bağımsız olarak yeniden hesaplamamalıdır.

### 4.3 Content Agent — İçerik Ajanı

**Durum:** Geliştirildi

Content Agent, değerlendirilmiş araştırma materyallerini yapılandırılmış destinasyon içeriklerine dönüştürür.

Sorumlulukları:

- İçerik üretimi için gerekli girdileri hazırlamak
- Destinasyon içeriği üretmek amacıyla LLM kullanmak
- Yapılandırılmış içerik bölümleri oluşturmak
- Kaynak referanslarını korumak
- Kanıt alıntılarını doğrulamak
- Üretilen içeriği insan incelemesi için kaydetmek

Mevcut içerik yapısı şu bölümlerden oluşur:

- Story
- Legends
- Why Visit
- Visitor Tips

Üretilen içerik otomatik olarak yayınlanmak üzere onaylanmaz.

### 4.4 Image Agent — Görsel Ajanı

**Durum:** Geliştirildi

Image Agent, görsel keşfini ve görsel kullanım haklarına ilişkin kanıtların toplanmasını koordine eder.

Sorumlulukları:

- Görsel adaylarını keşfetmek
- Görsel adaylarını veritabanına kaydetmek
- Sağlayıcı ve kaynak sayfası kanıtlarını toplamak
- Görsel kullanım haklarının doğrulanması sürecini koordine etmek
- Yapılandırılmış bir görsel kanıt paketi oluşturmak
- Kanıt paketini Copyright Agent'a aktarmak

Image Agent, bir görselin yayınlanmasının hukuken güvenli olduğuna dair bağımsız bir karar vermez.

Görsel keşfi ve telif hakkı değerlendirmesi birbirinden ayrı sorumluluklardır.

### 4.5 Copyright Agent — Telif Hakkı Ajanı

**Durum:** Geliştirildi

Copyright Agent, Image Agent tarafından iletilen görsel kullanım hakları kanıt paketini değerlendirir.

Sorumlulukları:

- Kanıt paketini doğrulamak
- Kanıt bütünlüğünü kontrol etmek
- Kanıtların yeterliliğini değerlendirmek
- Eksik veya çelişkili bilgileri belirlemek
- Lisans ve atıf bilgilerinin tutarlılığını kontrol etmek
- Yapılandırılmış telif hakkı değerlendirmesi üretmek
- Değerlendirme sonuçlarını kaydetmek

Copyright Agent hukuki sahipliği kanıtlamaz ve hukuki onay vermez.

Değerlendirmesi, mevcut kanıtların teknik ve politika kuralları çerçevesinde incelenmesidir.

Mevcut uygulama, otomatik yayın iznini özellikle devre dışı bırakır.

### 4.6 Quality Agent — Kalite Ajanı

**Durum:** Geliştirildi — Destinasyon İçeriği Kapsamı

Quality Agent, desteklenen çıktıları değerlendirir ve yapılandırılmış kalite değerlendirmeleri üretir.

Şu anda geliştirilmiş değerlendirme kapsamı destinasyon içerikleridir.

Sorumlulukları:

- Destinasyon içeriğinin yapısını kontrol etmek
- Zorunlu içerik bölümlerini kontrol etmek
- Kaynak referanslarını doğrulamak
- Kanıt alıntılarını kontrol etmek
- İlgili araştırma ve iş akışı koşullarını kontrol etmek
- Yapılandırılmış bulgular ve geri bildirimler üretmek
- Kalite kararı ve risk seviyesi belirlemek

Mevcut kalite kararları:

- PASS
- REWORK
- REVIEW
- FAIL

Quality Agent aşağıdaki işlemleri yapmaz:

- Diğer ajanları çalıştırmaz
- Başarısız işlemleri yeniden denemez
- İş akışını yönlendirmez
- Genel iş akışı durumunu kaydetmez
- Yayın izni vermez

Quality Agent değerlendirme yapar ve rapor üretir. İş akışının sıralanması ve desteklenen geri bildirim yönlendirmesi geliştirilmiş Orchestrator'ın sorumluluğundadır.

Quality Agent sözleşmeleri görsel adayları ve iş akışları gibi ek değerlendirme türlerini tanımlasa da bu türler için değerlendirme motorları henüz geliştirilmemiştir.

### 4.7 Orchestrator Agent — Koordinatör Ajan

**Durum:** Geliştirildi — destinasyon iş akışı koordinasyonu

Orchestrator; mevcut Research, Content, Image, Copyright ve Quality ajanlarını koordine eder. Uzman ajanlar kendi alan mantıklarını korur.

Geliştirilen sorumluluklar:

- Sıradaki çalıştırılacak ajanı belirlemek
- Doğrulanmış çıktıları ajanlar arasında aktarmak
- İş akışı durumunu yönetmek
- Tekrar ve iterasyon sınırlarını yönetmek
- Yapılandırılmış kalite geri bildirimlerini işlemek
- Yeniden çalışma gerekip gerekmediğine karar vermek
- İş akışının durdurulma koşullarını yönetmek
- Belirsiz durumları insan incelemesine yönlendirmek
- İş akışı geçmişini tutmak

Orchestrator, uzman ajanların kendi sorumluluklarını devralmayacaktır.

Örneğin, kaynak güvenilirliği değerlendirmesini veya görsel kullanım hakkı kanıtlarının doğrulanmasını bağımsız olarak tekrarlamayacaktır.

## 5. Geliştirilmiş Destinasyon İş Akışı

Geliştirilmiş iş akışı, yapılandırılmış geri bildirim ile açık insan incelemesi ve yayın güvenliği kapıları içeren kontrollü bir süreçtir.

Orchestrator yürütme sürecini koordine ederken uzman ajanlar kendi görevlerini yerine getirir.

Quality Agent desteklenen çıktıları değerlendirerek yapılandırılmış bulgular üretir.

Orchestrator bu bulguları yorumlayarak sürecin devam etmesine, desteklenen Content düzeltmesine, insan incelemesine yönlendirilmesine veya durdurulmasına karar verir.

```mermaid
flowchart TD
    START["Başlangıç"]
    DISCOVERY["Destinasyon Keşfi"]
    RESEARCH["Research Agent"]
    CONTENT["Content Agent"]
    IMAGE["Image Agent"]
    COPYRIGHT["Copyright Agent"]
    QUALITY["Quality Agent"]
    DECISION{"Kalite Kararı"}
    REWORK["Geri Bildirimle Content Agent Düzeltmesi"]
    HUMAN["İnsan İncelemesi"]
    APPROVAL{"İnsan Kararı"}
    END["Sonraki Aşama İçin Onay"]
    STOP["Durdur veya Reddet"]

    START --> DISCOVERY
    DISCOVERY --> RESEARCH
    RESEARCH --> CONTENT
    CONTENT --> IMAGE
    IMAGE --> COPYRIGHT
    COPYRIGHT --> QUALITY
    QUALITY --> DECISION

    DECISION -->|REWORK| REWORK
    REWORK --> CONTENT

    DECISION -->|REVIEW| HUMAN
    DECISION -->|PASS| HUMAN
    DECISION -->|FAIL| HUMAN

    HUMAN --> APPROVAL
    APPROVAL -->|Onaylandı| END
    APPROVAL -->|Reddedildi| STOP
```

**Uygulama notu:** Research, Candidate Review, Content, isteğe bağlı Image/Copyright, Quality ve Human Review aşamaları geliştirilmiş Orchestrator tarafından koordine edilir. Otomatik olarak yalnızca Content hedefli REWORK desteklenir; desteklenmeyen rotalar insan incelemesine aktarılır.

Diyagram, her destinasyonun mutlaka bütün ajanlardan geçmesi gerektiği anlamına da gelmez. Güncel yönlendirme kuralları geliştirilmiş Orchestrator ve istek seçenekleri tarafından belirlenir.

## 6. Ajanlar Arası İletişim ve Veri Sözleşmeleri

Ajanlar, örtük varsayımlar yerine açıkça tanımlanmış ve doğrulanmış veri yapıları aracılığıyla iletişim kurmalıdır.

Projede aşağıdaki bilgileri tanımlamak için yapılandırılmış veri sözleşmeleri kullanılır:

- Girdi verileri
- Çıktı verileri
- Karar değerleri
- Kanıt referansları
- Değerlendirme bulguları
- Geri bildirim talimatları
- Risk seviyeleri
- Ajan kimliği ve sürüm bilgileri

Veri sözleşmelerinin doğrulanması için Pydantic modelleri kullanılır.

Katı doğrulama; beklenmeyen alanların, geçersiz değerlerin ve uyumsuz verilerin bileşenler arasında fark edilmeden aktarılmasını önlemeye yardımcı olur.

### 6.1 Quality Assessment Contract — Kalite Değerlendirme Sözleşmesi

Quality Agent yapılandırılmış değerlendirme sözleşmelerini kullanır.

Mevcut sözleşme şu bilgileri içerir:

- Değerlendirme kimliği
- İş akışı ve değerlendirilen nesne bilgileri
- İterasyon numarası
- Kalite kararı
- Risk seviyesi
- Kalite kontrolleri
- Bulgular
- Geri bildirim
- İnsan incelemesi gereksinimi
- Yayın güvenliği kısıtı
- Ajan ve politika sürüm bilgileri

Sözleşme birden fazla değerlendirme türünü destekler; ancak mevcut değerlendirme motoru yalnızca destinasyon içeriklerini değerlendirir.

### 6.2 Image Evidence Package — Görsel Kanıt Paketi

Image Agent, Copyright Agent için yapılandırılmış bir kanıt paketi oluşturur.

Paket aşağıdaki bilgileri içerebilir:

- Görsel kimliği
- Kaynak bilgileri
- İçerik üreticisi ve atıf bilgileri
- Lisans bilgileri
- İzin beyanları
- Kanıt kayıtları
- Kanıt bütünlüğü
- Ön değerlendirme

Paket, toplanmış ve yapılandırılmış kanıtları temsil eder. Tek başına hukuki sahipliği kanıtlamaz veya yayın izni vermez.

### 6.3 Copyright Assessment Contract — Telif Hakkı Değerlendirme Sözleşmesi

Copyright Agent, görsel kanıt paketine dayanarak yapılandırılmış bir değerlendirme üretir.

Değerlendirme şu bilgileri kaydeder:

- Değerlendirme kontrolleri
- Bulgular
- Risk seviyesi
- Karar
- Kanıt referansları
- İnceleme gereksinimleri
- Yayın kısıtları

Mevcut uygulama insan incelemesini zorunlu tutar ve yayın iznini devre dışı bırakır.

## 7. Kanıt ve Güven Mimarisi

Kanıtların kaynağının izlenebilir olması ve bütünlüğünün korunması sistemin temel ilkelerindendir.

### 7.1 Research Evidence — Araştırma Kanıtları

Araştırma kanıtları, destinasyon bilgilerini desteklemek için kullanılan kaynakları kaydeder.

Sistem, araştırma sürecinde kaynakların ilgililik ve güvenilirlik düzeylerini değerlendirir.

Content Agent, ortaya çıkan araştırma materyalini kullanır ve destekleyici kaynaklara ait referansları korur.

Quality Agent, desteklenen kaynak referanslarını ve kanıt alıntılarını kontrol eder. Research Agent'ın kaynak değerlendirme sürecinin yerine geçmez.

### 7.2 Image Rights Evidence — Görsel Kullanım Hakkı Kanıtları

Görsel kullanım hakkı kanıtları ayrı aşamalarda toplanır ve değerlendirilir.

Mevcut tasarım şu aşamaları birbirinden ayırır:

1. Görsel keşfi
2. Adayın kaydedilmesi
3. Kanıt toplama
4. Kanıt çıkarımı
5. Kanıt bütünlüğünün doğrulanması
6. Kullanım hakkı doğrulaması
7. Kanıt paketinin oluşturulması
8. Telif hakkı değerlendirmesi

Kanıt kayıtları sağlayıcı metadata bilgilerini, kaynak sayfalarını, revizyon geçmişini, yazar profillerini, orijinal yayın bilgilerini, açık izinleri ve lisans koşullarını içerebilir.

### 7.3 Integrity Verification — Bütünlük Doğrulaması

Görsel kullanım hakkı pipeline'ı bütünlük kontrollerini desteklemek için SHA-256 hash değerlerini kullanır.

Geçerli bir hash, saklanan kanıt içeriğinin değişip değişmediğini tespit etmeye yardımcı olabilir.

Ancak bütünlük doğrulaması; ilk iddianın doğru olduğunu, bir kişinin görselin sahibi olduğunu veya bir lisansın hukuken geçerli olduğunu kanıtlamaz.

### 7.4 Discovery Is Not Verification — Keşif, Doğrulama Değildir

Harici keşif sağlayıcıları bilgi ve aday kaynakları bulmaya yardımcı olur.

Keşif sonuçları kesin ve yetkili kanıt olarak kabul edilmez.

Örneğin bir arama sonucu veya sağlayıcı metadata bilgisi bir görseli tanımlayabilir; ancak sistemin yine de kaynak kanıtlarına ve kullanım hakkı değerlendirmesine ihtiyacı vardır.

Tavily, gerçeğin kaynağı olarak değil, keşif sağlayıcısı olarak değerlendirilir.

## 8. Quality and Feedback Architecture — Kalite ve Geri Bildirim Mimarisi

Kalite değerlendirmesi ile iş akışı koordinasyonu birbirinden ayrılmıştır.

Quality Agent, desteklenen çıktıları değerlendirmekten ve yapılandırılmış sonuçlar üretmekten sorumludur.

Geliştirilmiş Orchestrator ise bu sonuçları yorumlamak ve iş akışını yönetmekten sorumludur.

Hedeflenen sorumluluk ayrımı:

| Sorumluluk | Bileşen |
|---|---|
| Çıktıyı değerlendirmek | Quality Agent |
| Bulguları üretmek | Quality Agent |
| Yapılandırılmış geri bildirim üretmek | Quality Agent |
| Yeniden çalışma kararını vermek | Orchestrator |
| Sıradaki ajanı seçmek | Orchestrator |
| Tekrar ve iterasyon sınırlarını uygulamak | Orchestrator |
| İnsan incelemesi istemek | Orchestrator |
| Yayını onaylamak | Yetkili insan süreci |

Kalite kararı, yayın izni anlamına gelmez.

PASS sonucu, değerlendirilen çıktının ilgili değerlendirme kapsamı için uygulanmış kontrolleri geçtiğini gösterir. Evrensel doğruluk veya hukuki onay anlamına gelmez.

## 9. Veri ve Kalıcılık Mimarisi

Uygulama; katalog kayıtlarını, keşif sonuçlarını, kaynak kanıtlarını, içerik taslaklarını, görsel adaylarını, kullanım hakkı kanıtlarını ve değerlendirmeleri yönetmek için Django ve ilişkisel veritabanı kullanır.

Veritabanı kalıcılığı şu işlemleri destekler:

- Keşif operasyonlarını takip etmek
- Destinasyon katalog kayıtlarını yönetmek
- Kaynak bilgilerini kaydetmek
- Üretilen içerik taslaklarını saklamak
- Görsel aday kayıtlarını yönetmek
- Görsel kullanım hakkı kanıtlarını korumak
- Doğrulama geçmişini kaydetmek
- Telif hakkı değerlendirmelerini saklamak

Geçmiş kanıt ve değerlendirme kayıtları izlenebilirlik açısından önemlidir.

Sistem, önemli karar geçmişinin sessizce üzerine yazılmasından kaçınmalıdır.

## 10. Güvenlik ve Emniyet Sınırları

Mimari, temkinli işleme ilkelerini takip eder.

Temel sınırlar:

- Harici sağlayıcı metadata bilgileri otomatik olarak güvenilir kabul edilmez.
- Kanıt bütünlüğü, bilginin doğruluğuyla veya hukuki geçerlilikle aynı şey değildir.
- Eksik veya çelişkili kanıtlar izin verildiğinin kanıtı olarak değerlendirilmez.
- LLM çıktıları doğrulanmalıdır.
- Yapılandırılmış ajan sözleşmeleri uygulanmalıdır.
- Telif hakkı değerlendirmesi hukuki danışmanlık değildir.
- Kalite değerlendirmesi yayın izni vermez.
- Kritik kararlar için insan onayı gereklidir.

Kanıtın yetersiz olduğu durumlarda sistem, dayanaksız olumlu varsayımlar yapmak yerine REVIEW veya REJECT sonuçlarını tercih etmelidir.

## 11. Test Stratejisi

Testler mimarinin temel parçalarından biridir.

Projede birden fazla test seviyesi kullanılır:

- Veri sözleşmesi doğrulama testleri
- Deterministik motor birim testleri
- Servis katmanı testleri
- Ajan seviyesi testleri
- Entegrasyon testleri
- Django sistem kontrolleri
- Migration kontrolleri

Amaç yalnızca başarılı çıktıları değil; hata koşullarını, geçersiz girdileri, eksik kanıtları, çelişkili kanıtları ve güvenlik kısıtlarını da doğrulamaktır.

Ajanlara özel test sonuçları, ilgili ajan dokümantasyonunda ve proje ilerleme kayıtlarında tutulmalıdır.

## 12. Mevcut Geliştirme Durumu

Aşağıdaki tablo, geliştirilmiş bileşenlerle planlanan çalışmaları birbirinden ayırır.

| Bileşen | Durum | Mevcut Kapsam |
|---|---|---|
| Discovery Module | Geliştirildi | Destinasyon keşfi ve aday yönetimi |
| Research Agent | Geliştirildi | Kaynak toplama ve değerlendirme |
| Content Agent | Geliştirildi | Yapılandırılmış destinasyon içeriği üretimi |
| Image Agent | Geliştirildi | Görsel keşfi ve kanıt paketi oluşturma |
| Copyright Agent | Geliştirildi | Görsel kullanım hakkı kanıtlarının değerlendirilmesi |
| Quality Agent | Geliştirildi | Destinasyon içeriği değerlendirmesi |
| Orchestrator Agent | Geliştirildi | Kalıcı destinasyon workflow koordinasyonu ve insan incelemesine yönlendirme |
| Quality geri bildirim döngüsü | Kısmen geliştirildi | Sınırlı Content-only düzeltmesi; diğer rotalar insan incelemesine aktarılır |
| Görseller için kalite değerlendirmesi | Planlandı | Henüz geliştirilmedi |
| İş akışları için kalite değerlendirmesi | Planlandı | Henüz geliştirilmedi |
| Creator / Photographer Registry | Planlandı | İçerik üreticisi atfı ve görünürlüğü |
| Orchestrator ile uçtan uca iş akışı | Geliştirildi | Destinasyon iş akışı entegrasyonu ve E2E testleri |

## 13. Gelecek Mimari İyileştirmeleri

Gelecekte ele alınabilecek geliştirmeler:

- Kalıcı iş akışı durumunun tanımlanması
- Kontrollü tekrar ve iterasyon sınırlarının eklenmesi
- Quality Agent'ın yapılandırılmış geri bildirimlerinin hedefli düzeltme sürecine bağlanması
- Kalite değerlendirmesinin farklı nesne türlerine genişletilmesi
- İçerik üreticisi ve fotoğrafçı atıf kayıtlarının oluşturulması
- Ek görsel sağlayıcılarının desteklenmesi
- Çok dilli ve çok ülkeli yeteneklerin genişletilmesi
- Kapsamlı uçtan uca iş akışı testlerinin eklenmesi
- İzlenebilirlik ve maliyet takibinin iyileştirilmesi

Bu maddeler geleceğe yönelik değerlendirmelerdir; tamamlanmış işlevler olarak yorumlanmamalıdır.

## 14. Sonuç

Travel Content AI Agent, kanıt odaklı ve modüler bir ajan sistemi olarak geliştirilmektedir.

Mimari; araştırma, içerik üretimi, görsel keşfi, telif hakkı değerlendirmesi ve kalite kontrolünü birbirinden ayrı sorumluluklar olarak ele alır.

Deterministik doğrulama, yapılandırılmış veri sözleşmeleri, kanıt izlenebilirliği, temkinli kullanım hakkı değerlendirmesi ve insan denetimi temel tasarım ilkeleridir.

Destinasyon Orchestrator'ı uzman ajan yeteneklerini kontrollü ve test edilmiş bir iş akışında birleştirmektedir. Mevcut mühendislik aşaması son denetim, dokümantasyon uyumu ve yayına hazırlıktır.

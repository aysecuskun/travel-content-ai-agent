
# Travel Content AI Agent — Documentation

**Documentation Version:** 1.0.0  
**Project:** Travel Content AI Agent  
**Last Updated:** December 2026

---

# PART 1 — ENGLISH

## 1. About This Documentation

This directory contains the technical documentation of the Travel Content AI Agent project.

The documentation describes the system architecture, agent responsibilities, supporting modules, security principles, development progress, and testing approach.

The project is designed as a modular, provider-agnostic, evidence-based AI agent system for travel research and content generation.

The documentation distinguishes between:

- Implemented functionality.
- Planned architecture.
- Known limitations.
- Future development objectives.

A feature must not be considered implemented merely because it is described in a design document. Implementation status should be supported by source code and tests.

## 2. Documentation Structure

```text
docs/
├── README.md
│
├── architecture/
│   ├── SYSTEM_ARCHITECTURE.md
│   ├── WORKFLOW.md
│   └── AI_ASSISTED_DEVELOPMENT.md
│
├── agents/
│   ├── RESEARCH_AGENT.md
│   ├── CONTENT_AGENT.md
│   ├── IMAGE_AGENT.md
│   ├── COPYRIGHT_AGENT.md
│   ├── QUALITY_AGENT.md
│   └── ORCHESTRATOR_AGENT.md
│
├── modules/
│   └── DISCOVERY_MODULE.md
│
├── concepts/
│   └── AI_GLOSSARY.md
│
├── policies/
│   ├── IMAGE_RIGHTS_AND_SECURITY_POLICY.md
│   └── HUMAN_REVIEW_AND_PUBLICATION_SAFETY.md
│
└── status/
    └── PROJECT_PROGRESS.md
```

## 3. Architecture Documentation

| Document | Description |
|---|---|
| [System Architecture](architecture/SYSTEM_ARCHITECTURE.md) | Overall system architecture, components, and responsibilities |
| [Workflow](architecture/WORKFLOW.md) | Planned and implemented workflow relationships and data flow |
| [AI-Assisted Development](architecture/AI_ASSISTED_DEVELOPMENT.md) | Architecture design, architecture-based implementation, validation, and AI evaluation principles |

## 4. Agent Documentation

Each agent has a separate document describing its purpose, responsibilities, boundaries, inputs, outputs, and testing approach.

| Agent | Documentation | Status |
|---|---|---|
| Research Agent | [RESEARCH_AGENT.md](agents/RESEARCH_AGENT.md) | Implemented |
| Content Agent | [CONTENT_AGENT.md](agents/CONTENT_AGENT.md) | Implemented |
| Image Agent | [IMAGE_AGENT.md](agents/IMAGE_AGENT.md) | Implemented |
| Copyright Agent | [COPYRIGHT_AGENT.md](agents/COPYRIGHT_AGENT.md) | Implemented |
| Quality Agent | [QUALITY_AGENT.md](agents/QUALITY_AGENT.md) | Implemented |
| Orchestrator Agent | [ORCHESTRATOR_AGENT.md](agents/ORCHESTRATOR_AGENT.md) | Implemented — durable checkpoints, Candidate Review continuation, bounded Content rework, human-review routing |

**Note:** The Orchestrator supports bounded Content-only quality rework and Candidate Review continuation. Stale workflow recovery quarantines records for human review; it is not automatic crash-resume.

## 5. Supporting Modules

| Module | Documentation | Purpose |
|---|---|---|
| Discovery Module | [DISCOVERY_MODULE.md](modules/DISCOVERY_MODULE.md) | Supports destination discovery and source research |

The Discovery Module is a supporting module, not an independent agent.

## 6. Concepts and Policies

| Document | Description |
|---|---|
| [AI Glossary](concepts/AI_GLOSSARY.md) | Definitions of AI, agent architecture, evaluation, and software engineering concepts |
| [Image Rights and Security Policy](policies/IMAGE_RIGHTS_AND_SECURITY_POLICY.md) | Image evidence, rights verification, integrity, security, and review principles |

## 7. Project Status

The [Project Progress](status/PROJECT_PROGRESS.md) document tracks:

- Implemented components.
- Completed development stages.
- Test coverage and verification results.
- Current limitations.
- Planned work.
- Outstanding integration tasks.

Implementation and test status should be updated as the codebase evolves.

## 8. Core Engineering Principles

The project follows these principles:

### Evidence-based decisions

Research and generated content should be traceable to collected source evidence.

### Separation of responsibilities

Each agent has a clearly defined scope. Coordination and domain-specific decisions must remain separate.

### Image rights and evidence integrity

Image-related decisions must consider source information, licensing evidence, creator attribution, and evidence integrity.

### Conservative decision-making

Missing, conflicting, or insufficient evidence must not be treated as proof of permission.

### Human oversight

Human approval remains necessary for designated review and publication decisions.

### Provider independence

External providers should be replaceable without redesigning the entire system.

### Cost awareness

API usage, token consumption, retries, and unnecessary repeated operations should be controlled.

### Testability

Critical decisions and workflow behavior should be covered by automated tests.

## 9. Documentation Maintenance

Documentation should be updated whenever a significant architectural or implementation change occurs.

The following rules apply:

1. Describe implemented functionality based on actual code.
2. Mark planned features explicitly as planned.
3. Record important limitations and safety boundaries.
4. Keep test results consistent with the latest verified results.
5. Avoid describing technical checks as legal guarantees.
6. Update architecture and workflow documents when component responsibilities change.

---

# PART 2 — TÜRKÇE

## 1. Dokümantasyon Hakkında

Bu klasör, Travel Content AI Agent projesinin teknik dokümantasyonunu içerir.

Dokümantasyon; sistem mimarisini, ajanların sorumluluklarını, destekleyici modülleri, güvenlik ilkelerini, geliştirme durumunu ve test yaklaşımını açıklar.

Proje; seyahat araştırması ve içerik üretimi için modüler, sağlayıcıdan bağımsız ve kanıta dayalı bir yapay zekâ ajan sistemi olarak tasarlanmaktadır.

Dokümantasyonda aşağıdaki durumlar birbirinden ayrılır:

- Geliştirilmiş özellikler.
- Planlanan mimari bileşenler.
- Bilinen kısıtlamalar.
- Gelecekte yapılması planlanan geliştirmeler.

Bir özelliğin tasarım dokümanında açıklanması, o özelliğin geliştirilmiş olduğu anlamına gelmez. Geliştirme durumu kaynak kodu ve testlerle doğrulanmalıdır.

## 2. Dokümantasyon Yapısı

```text
docs/
├── README.md
│
├── architecture/
│   ├── SYSTEM_ARCHITECTURE.md
│   └── WORKFLOW.md
│
├── agents/
│   ├── RESEARCH_AGENT.md
│   ├── CONTENT_AGENT.md
│   ├── IMAGE_AGENT.md
│   ├── COPYRIGHT_AGENT.md
│   ├── QUALITY_AGENT.md
│   └── ORCHESTRATOR_AGENT.md
│
├── modules/
│   └── DISCOVERY_MODULE.md
│
├── concepts/
│   └── AI_GLOSSARY.md
│
├── policies/
│   └── IMAGE_RIGHTS_AND_SECURITY_POLICY.md
│
└── status/
    └── PROJECT_PROGRESS.md
```

## 3. Mimari Dokümantasyon

| Doküman | Açıklama |
|---|---|
| [Sistem Mimarisi](architecture/SYSTEM_ARCHITECTURE.md) | Genel sistem mimarisi, bileşenler ve sorumluluklar |
| [İş Akışı](architecture/WORKFLOW.md) | Planlanan ve geliştirilmiş iş akışı ilişkileri ile veri akışı |
| [Yapay Zekâ Destekli Geliştirme](architecture/AI_ASSISTED_DEVELOPMENT.md) | Mimari tasarım, mevcut mimari üzerinden geliştirme, doğrulama ve AI Evaluation ilkeleri |

## 4. Ajan Dokümantasyonu

Her ajan için amacı, sorumlulukları, sınırları, girdileri, çıktıları ve test yaklaşımını açıklayan ayrı bir doküman bulunmaktadır.

| Ajan | Dokümantasyon | Durum |
|---|---|---|
| Research Agent | [RESEARCH_AGENT.md](agents/RESEARCH_AGENT.md) | Geliştirildi |
| Content Agent | [CONTENT_AGENT.md](agents/CONTENT_AGENT.md) | Geliştirildi |
| Image Agent | [IMAGE_AGENT.md](agents/IMAGE_AGENT.md) | Geliştirildi |
| Copyright Agent | [COPYRIGHT_AGENT.md](agents/COPYRIGHT_AGENT.md) | Geliştirildi |
| Quality Agent | [QUALITY_AGENT.md](agents/QUALITY_AGENT.md) | Geliştirildi |
| Orchestrator Agent | [ORCHESTRATOR_AGENT.md](agents/ORCHESTRATOR_AGENT.md) | Geliştirildi — kalıcı checkpoint, Candidate Review sonrası devam, sınırlı Content düzeltmesi ve insan incelemesine yönlendirme |

**Not:** Orchestrator, Content Agent'a yönelik sınırlı kalite düzeltmesini ve Candidate Review sonrasında devamı destekler. Eski workflow kayıtları otomatik devam ettirilmez; insan incelemesine alınır.

## 5. Destekleyici Modüller

| Modül | Dokümantasyon | Amaç |
|---|---|---|
| Discovery Module | [DISCOVERY_MODULE.md](modules/DISCOVERY_MODULE.md) | Destinasyon keşfini ve kaynak araştırmasını desteklemek |

Discovery Module bağımsız bir ajan değil, destekleyici bir modüldür.

## 6. Kavramlar ve Politikalar

| Doküman | Açıklama |
|---|---|
| [AI Glossary](concepts/AI_GLOSSARY.md) | Yapay zekâ, ajan mimarisi, değerlendirme ve yazılım mühendisliği kavramlarının açıklamaları |
| [Görsel Hakları ve Güvenlik Politikası](policies/IMAGE_RIGHTS_AND_SECURITY_POLICY.md) | Görsel kanıtları, hak doğrulama, bütünlük, güvenlik ve inceleme ilkeleri |
| [İnsan İncelemesi ve Yayın Güvenliği](policies/HUMAN_REVIEW_AND_PUBLICATION_SAFETY.md) | İnsan onay kapıları, inceleme bekleyen taslaklar ve otomatik yayın yasağı |

## 7. Proje Durumu

[Project Progress](status/PROJECT_PROGRESS.md) dokümanı aşağıdaki konuları takip eder:

- Geliştirilmiş bileşenler.
- Tamamlanan geliştirme aşamaları.
- Test kapsamı ve doğrulama sonuçları.
- Mevcut kısıtlamalar.
- Planlanan çalışmalar.
- Tamamlanmamış entegrasyon görevleri.

Kod tabanı geliştikçe uygulama ve test durumları güncellenmelidir.

## 8. Temel Mühendislik İlkeleri

Proje aşağıdaki ilkeleri benimser:

### Kanıta dayalı kararlar

Araştırma ve üretilen içerikler, toplanmış kaynak kanıtlarıyla ilişkilendirilebilir olmalıdır.

### Sorumlulukların ayrılması

Her ajanın görev alanı açıkça tanımlanmalıdır. İş akışı koordinasyonu ile alan uzmanlığına dayalı kararlar birbirinden ayrılmalıdır.

### Görsel hakları ve kanıt bütünlüğü

Görsellerle ilgili kararlar; kaynak bilgilerini, lisans kanıtlarını, içerik üreticisi atıflarını ve kanıt bütünlüğünü dikkate almalıdır.

### Temkinli karar verme

Eksik, çelişkili veya yetersiz kanıtlar kullanım izninin kanıtı olarak değerlendirilmemelidir.

### İnsan denetimi

Belirlenen inceleme ve yayınlama kararlarında insan onayı gerekliliği korunmalıdır.

### Sağlayıcı bağımsızlığı

Harici sağlayıcılar, sistemin tamamı yeniden tasarlanmadan değiştirilebilir olmalıdır.

### Maliyet farkındalığı

API kullanımı, token tüketimi, yeniden denemeler ve gereksiz tekrarlanan işlemler kontrol altında tutulmalıdır.

### Test edilebilirlik

Kritik kararlar ve iş akışı davranışları otomatik testlerle kapsanmalıdır.

## 9. Dokümantasyonun Güncel Tutulması

Önemli bir mimari veya uygulama değişikliği gerçekleştiğinde dokümantasyon da güncellenmelidir.

Aşağıdaki kurallar uygulanmalıdır:

1. Geliştirilmiş özellikler gerçek kaynak koduna göre açıklanmalıdır.
2. Planlanan özellikler açıkça planlanmış olarak işaretlenmelidir.
3. Önemli kısıtlamalar ve güvenlik sınırları belirtilmelidir.
4. Test sonuçları en son doğrulanmış sonuçlarla tutarlı olmalıdır.
5. Teknik kontroller hukuki garanti olarak sunulmamalıdır.
6. Bileşenlerin sorumlulukları değiştiğinde mimari ve iş akışı dokümanları güncellenmelidir.

---

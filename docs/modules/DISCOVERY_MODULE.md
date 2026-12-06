
# Discovery Module

**Document Version:** 1.0.0  
**Status:** Implemented  
**Component Type:** Supporting Module  
**Project:** Travel Content AI Agent

---

# PART 1 — ENGLISH

## 1. Overview

The Discovery Module is a supporting component responsible for discovering potential travel destinations and collecting information that can be evaluated by the Research Agent.

It provides the initial discovery capabilities of the Travel Content AI Agent system.

The module helps identify potential catalog items, collect discovery evidence, record source information, and prepare candidates for further evaluation and human selection.

**Important:** The Discovery Module is not an independent AI agent. It is a supporting module within the research pipeline.

## 2. Architectural Position

The Discovery Module operates as part of the research pipeline.

Its main relationship is with the Research Agent, which is responsible for evaluating collected sources and their relevance and reliability.

```mermaid
flowchart TD
    A[Discovery Run] --> B[Discovery Provider]
    B --> C[Potential Destinations]
    C --> D[Catalog Item Matching]
    D --> E[Discovery Evidence]
    E --> F[Source Collection]
    F --> G[Research Agent Evaluation]
    G --> H[Discovery Source Results]
    H --> I[Candidate Review]
    I --> J[Human Selection]
```

The diagram represents the discovery and research relationship. It does not imply that every stage is performed by a single service or agent.

## 3. Core Responsibilities

### 3.1 Destination Discovery

The module identifies potential travel destinations and catalog candidates.

Discovery can use external search providers to find relevant destination information.

The discovery process is intended to support:

- Destination identification.
- Candidate collection.
- Initial discovery metadata.
- Search result recording.
- Further research preparation.

External search providers are discovery tools, not authoritative sources of truth.

### 3.2 Catalog Item Management

The module maintains a consistent catalog representation of discovered destinations.

A destination should not be duplicated every time it appears in a new discovery run.

The system uses a single CatalogItem for a destination and records additional discoveries as DiscoveryEvidence.

This separates the identity of a destination from the individual observations collected about it.

### 3.3 Discovery Evidence Collection

DiscoveryEvidence stores information associated with a discovered catalog item.

Evidence records can preserve information obtained from different discovery runs and sources.

This allows the system to maintain a history of discovery observations without creating duplicate catalog entries.

### 3.4 Source Result Preparation

Discovery results can be collected and stored as DiscoverySourceResult records.

These records provide source information for subsequent Research Agent evaluation.

The Research Agent is responsible for evaluating source relevance and reliability. The Discovery Module must not be treated as the authority for those assessments.

### 3.5 Candidate Review and Selection

Discovery candidates can be reviewed before they are selected for further processing.

The current discovery baseline uses manual selection.

This ensures that candidate discovery does not automatically imply that a destination is accepted into the next stage of the content pipeline.

## 4. Data Model Overview

The discovery pipeline uses several related data models.

| Model | Responsibility |
|---|---|
| DiscoveryRun | Represents an individual discovery execution |
| CatalogItem | Represents a destination or catalog entity |
| DiscoveryEvidence | Stores discovery observations associated with a catalog item |
| DiscoveryCandidateReview | Records candidate review and selection information |
| DiscoverySourceResult | Stores collected source information and evaluation results |

### 4.1 DiscoveryRun

DiscoveryRun represents a discovery execution.

It provides context for the discovery process, including its configuration and execution results.

The current baseline configuration includes:

| Setting | Current Baseline |
|---|---|
| Discovery target | `istanbul_destinations` |
| Discovery approach | `popular` |
| Target count | 50 |
| Evaluation mode | `review` |
| Selection mode | `manual` |

These values describe the current baseline configuration, not permanent system-wide restrictions.

### 4.2 CatalogItem

CatalogItem represents a unique catalog entity.

The system aims to maintain one catalog item for each destination rather than creating a new item for every discovery observation.

### 4.3 DiscoveryEvidence

DiscoveryEvidence stores observations associated with an existing CatalogItem.

New findings can be appended to the existing catalog item as additional evidence.

This supports traceability and preserves the history of discovery activity.

### 4.4 DiscoveryCandidateReview

DiscoveryCandidateReview supports the review and selection of discovered candidates.

Manual selection provides a human decision point before candidates proceed through subsequent processing stages.

### 4.5 DiscoverySourceResult

DiscoverySourceResult stores source information collected during research.

Its recorded information includes source details, evaluation information, and processing status.

Known processing statuses include:

- `pending`
- `processed`
- `rejected`
- `failed`

The Research Agent is responsible for source relevance and reliability evaluation.

## 5. Discovery and Research Separation

Discovery and research evaluation are related but distinct responsibilities.

| Discovery Module | Research Agent |
|---|---|
| Finds potential destinations | Evaluates collected source information |
| Records discovery observations | Evaluates source relevance |
| Maintains catalog relationships | Evaluates source reliability |
| Prepares source information | Produces structured research results |
| Supports candidate selection | Provides research evidence for downstream processing |

An external search result must not automatically be considered reliable evidence.

For example, a result discovered through Tavily is an input for further research, not proof that its claims are correct.

## 6. Evidence and Traceability

Traceability is an important requirement of the discovery pipeline.

The system should preserve the relationship between:

- A discovery run.
- The discovered catalog item.
- The evidence collected for that item.
- The source result.
- The subsequent research evaluation.

This makes it possible to understand where a destination or a piece of information originated and how it entered the content pipeline.

Discovery observations and source evaluations should remain distinguishable.

## 7. Current Workflow

The current discovery process can be summarized as follows:

1. A discovery run is configured.
2. The discovery provider searches for potential destinations.
3. Candidate results are matched with existing catalog items.
4. Existing catalog items are reused where appropriate.
5. New discovery observations are stored as evidence.
6. Source information is collected for further research.
7. The Research Agent evaluates the collected sources.
8. Candidates are available for review and manual selection.

The exact execution sequence may vary depending on the configured discovery workflow.

## 8. Design Principles

The Discovery Module follows these principles:

### Avoid duplicate catalog entries

Repeated discovery observations should enrich existing catalog items rather than create unnecessary duplicates.

### Preserve discovery history

New evidence should be recorded without silently overwriting previous observations.

### Separate discovery from verification

Finding information does not establish its accuracy or reliability.

### Maintain source traceability

Source information should remain connected to the discovery and research records.

### Support human selection

Candidate discovery should not automatically imply acceptance.

### Keep providers replaceable

Discovery provider integrations should remain replaceable without coupling the entire research pipeline to a single provider.

## 9. Testing Considerations

The discovery pipeline should be tested for:

- Discovery run creation.
- Provider response handling.
- Candidate persistence.
- Duplicate catalog item prevention.
- Discovery evidence creation.
- Source result collection.
- Processing status transitions.
- Candidate review and manual selection.
- Error handling.
- Traceability between discovery and research records.

Tests should verify both successful discovery and incomplete or failed provider responses.

## 10. Limitations and Future Improvements

The Discovery Module is part of an evolving research architecture.

Potential future improvements include:

- Additional discovery providers.
- Broader destination categories.
- Multi-country discovery configurations.
- Improved candidate deduplication.
- More detailed discovery history.
- Provider-independent search interfaces.
- Improved monitoring of discovery quality and cost.

These improvements should preserve the separation between discovery, research evaluation, and human selection.

## 11. Current Status

**Status: Implemented**

The Discovery Module provides the supporting discovery and evidence-recording capabilities used by the research pipeline.

It is not an independent agent and does not independently establish source reliability or authorize content publication.

---

# PART 2 — TÜRKÇE

## 1. Genel Bakış

Discovery Module, potansiyel seyahat destinasyonlarını keşfetmek ve Research Agent tarafından değerlendirilebilecek bilgileri toplamakla sorumlu destekleyici bir bileşendir.

Travel Content AI Agent sisteminin başlangıç keşif yeteneklerini sağlar.

Modül; potansiyel katalog öğelerinin belirlenmesine, keşif kanıtlarının toplanmasına, kaynak bilgilerinin kaydedilmesine ve adayların sonraki değerlendirme ve insan seçimi aşamalarına hazırlanmasına yardımcı olur.

**Önemli:** Discovery Module bağımsız bir yapay zekâ ajanı değildir. Araştırma hattı içerisinde yer alan destekleyici bir modüldür.

## 2. Mimari Konumu

Discovery Module, araştırma sürecinin bir parçası olarak çalışır.

Research Agent ile doğrudan ilişkilidir. Toplanan kaynakların alaka düzeyini ve güvenilirliğini değerlendirmek Research Agent'ın sorumluluğundadır.

```mermaid
flowchart TD
    A[Discovery Run] --> B[Discovery Provider]
    B --> C[Potansiyel Destinasyonlar]
    C --> D[Catalog Item Eşleştirme]
    D --> E[Discovery Evidence]
    E --> F[Kaynak Toplama]
    F --> G[Research Agent Değerlendirmesi]
    G --> H[Discovery Source Results]
    H --> I[Aday İncelemesi]
    I --> J[İnsan Seçimi]
```

Bu şema keşif ve araştırma arasındaki ilişkiyi gösterir. Her aşamanın tek bir servis veya ajan tarafından gerçekleştirildiği anlamına gelmez.

## 3. Temel Sorumluluklar

### 3.1 Destinasyon Keşfi

Modül, potansiyel seyahat destinasyonlarını ve katalog adaylarını belirler.

Keşif sürecinde ilgili destinasyon bilgilerini bulmak için harici arama sağlayıcılarından yararlanılabilir.

Keşif sürecinin desteklediği işlemler:

- Destinasyonların belirlenmesi.
- Adayların toplanması.
- İlk keşif bilgilerinin kaydedilmesi.
- Arama sonuçlarının kayıt altına alınması.
- Sonraki araştırma aşamasına hazırlık yapılması.

Harici arama sağlayıcıları keşif araçlarıdır; doğruluğun veya güvenilirliğin nihai otoritesi değildir.

### 3.2 Katalog Öğesi Yönetimi

Modül, keşfedilen destinasyonların tutarlı bir katalog yapısında tutulmasını sağlar.

Bir destinasyonun yeni bir keşif çalışmasında tekrar bulunması, sistemde yeni bir katalog kaydı oluşturulmasını gerektirmemelidir.

Sistem, bir destinasyon için tek bir CatalogItem kullanır ve sonraki keşif bulgularını DiscoveryEvidence olarak kaydeder.

Bu yaklaşım, destinasyonun kimliği ile farklı zamanlarda toplanan gözlemleri birbirinden ayırır.

### 3.3 Discovery Evidence Toplama

DiscoveryEvidence, keşfedilen katalog öğesiyle ilişkili bilgileri saklar.

Farklı keşif çalışmaları ve kaynaklardan elde edilen bulgular bu kayıtlar üzerinden korunabilir.

Böylece sistem, mükerrer katalog kayıtları oluşturmadan keşif geçmişini saklayabilir.

### 3.4 Kaynak Sonuçlarının Hazırlanması

Keşif sürecinde elde edilen kaynak bilgileri DiscoverySourceResult kayıtları olarak saklanabilir.

Bu kayıtlar, sonraki Research Agent değerlendirmeleri için kaynak bilgisi sağlar.

Kaynakların alaka düzeyini ve güvenilirliğini değerlendirmek Research Agent'ın sorumluluğundadır. Discovery Module bu değerlendirmelerin nihai otoritesi olarak görülmemelidir.

### 3.5 Aday İncelemesi ve Seçimi

Keşfedilen adaylar, sonraki işlemlere alınmadan önce incelenebilir.

Mevcut keşif temel yapılandırmasında manuel seçim kullanılmaktadır.

Böylece bir adayın keşfedilmesi, içerik üretim hattının sonraki aşamasına otomatik olarak kabul edildiği anlamına gelmez.

## 4. Veri Modeli Genel Bakış

Keşif sürecinde birbiriyle ilişkili çeşitli veri modelleri kullanılır.

| Model | Sorumluluk |
|---|---|
| DiscoveryRun | Bir keşif çalışmasını temsil eder |
| CatalogItem | Bir destinasyonu veya katalog öğesini temsil eder |
| DiscoveryEvidence | Katalog öğesiyle ilişkili keşif bulgularını saklar |
| DiscoveryCandidateReview | Aday inceleme ve seçim bilgilerini kaydeder |
| DiscoverySourceResult | Toplanan kaynak bilgilerini ve değerlendirme sonuçlarını saklar |

### 4.1 DiscoveryRun

DiscoveryRun, bir keşif çalışmasını temsil eder.

Yapılandırma ve yürütme sonuçları dahil olmak üzere keşif sürecinin bağlamını sağlar.

Mevcut temel yapılandırma:

| Ayar | Mevcut Değer |
|---|---|
| Keşif hedefi | `istanbul_destinations` |
| Keşif yaklaşımı | `popular` |
| Hedef kayıt sayısı | 50 |
| Değerlendirme modu | `review` |
| Seçim modu | `manual` |

Bu değerler mevcut temel yapılandırmayı ifade eder; sistemin kalıcı ve değiştirilemez kısıtlamaları değildir.

### 4.2 CatalogItem

CatalogItem, benzersiz bir katalog öğesini temsil eder.

Sistem, her keşif gözlemi için yeni bir kayıt oluşturmak yerine her destinasyon için tek bir katalog öğesi tutmayı hedefler.

### 4.3 DiscoveryEvidence

DiscoveryEvidence, mevcut bir CatalogItem ile ilişkili keşif gözlemlerini saklar.

Yeni bulgular, mevcut katalog öğesine ek kanıtlar olarak kaydedilebilir.

Bu yaklaşım izlenebilirliği destekler ve keşif geçmişinin korunmasını sağlar.

### 4.4 DiscoveryCandidateReview

DiscoveryCandidateReview, keşfedilen adayların incelenmesini ve seçilmesini destekler.

Manuel seçim, adayların sonraki işlem aşamalarına geçmesinden önce insan kararı verilmesini sağlar.

### 4.5 DiscoverySourceResult

DiscoverySourceResult, araştırma sırasında toplanan kaynak bilgilerini saklar.

Kaynak ayrıntıları, değerlendirme bilgileri ve işlem durumu bu kayıtlarla ilişkilendirilir.

Bilinen işlem durumları:

- `pending`
- `processed`
- `rejected`
- `failed`

Kaynakların alaka düzeyi ve güvenilirliği Research Agent tarafından değerlendirilir.

## 5. Keşif ve Araştırma Ayrımı

Keşif ve araştırma değerlendirmesi birbiriyle ilişkili ancak farklı sorumluluklardır.

| Discovery Module | Research Agent |
|---|---|
| Potansiyel destinasyonları bulur | Toplanan kaynak bilgilerini değerlendirir |
| Keşif gözlemlerini kaydeder | Kaynak alaka düzeyini değerlendirir |
| Katalog ilişkilerini yönetir | Kaynak güvenilirliğini değerlendirir |
| Kaynak bilgilerini hazırlar | Yapılandırılmış araştırma sonuçları üretir |
| Aday seçimini destekler | Sonraki aşamalara araştırma kanıtı sağlar |

Harici bir arama sonucu otomatik olarak güvenilir kanıt kabul edilmemelidir.

Örneğin Tavily üzerinden bulunan bir sonuç, daha ileri araştırma için girdidir. İçerdiği iddiaların doğru olduğunun kanıtı değildir.

## 6. Kanıt ve İzlenebilirlik

İzlenebilirlik, keşif sürecinin önemli gereksinimlerinden biridir.

Sistem aşağıdaki ilişkileri korumalıdır:

- Keşif çalışması.
- Keşfedilen katalog öğesi.
- Bu öğe için toplanan kanıtlar.
- Kaynak sonucu.
- Sonraki araştırma değerlendirmesi.

Bu sayede bir destinasyonun veya bilginin nereden geldiği ve içerik üretim hattına nasıl dahil olduğu takip edilebilir.

Keşif gözlemleri ile kaynak değerlendirmeleri birbirinden ayırt edilebilir olmalıdır.

## 7. Mevcut İş Akışı

Mevcut keşif süreci genel olarak şu şekilde özetlenebilir:

1. Bir keşif çalışması yapılandırılır.
2. Keşif sağlayıcısı potansiyel destinasyonları arar.
3. Aday sonuçlar mevcut katalog öğeleriyle eşleştirilir.
4. Uygun durumlarda mevcut katalog öğeleri yeniden kullanılır.
5. Yeni keşif gözlemleri kanıt olarak kaydedilir.
6. Sonraki araştırma aşaması için kaynak bilgileri toplanır.
7. Research Agent toplanan kaynakları değerlendirir.
8. Adaylar inceleme ve manuel seçim için hazır hale gelir.

Kesin yürütme sırası, yapılandırılmış keşif akışına göre değişebilir.

## 8. Tasarım İlkeleri

Discovery Module aşağıdaki ilkeleri izler:

### Mükerrer katalog kayıtlarını önleme

Tekrarlanan keşif gözlemleri, gereksiz yeni kayıtlar oluşturmak yerine mevcut katalog öğelerini zenginleştirmelidir.

### Keşif geçmişini koruma

Yeni kanıtlar, önceki gözlemler sessizce silinmeden veya üzerine yazılmadan kaydedilmelidir.

### Keşif ve doğrulamayı ayırma

Bir bilginin bulunması, onun doğru veya güvenilir olduğunu kanıtlamaz.

### Kaynak izlenebilirliğini koruma

Kaynak bilgileri, keşif ve araştırma kayıtlarıyla ilişkili kalmalıdır.

### İnsan seçimini destekleme

Bir adayın keşfedilmesi, otomatik olarak kabul edildiği anlamına gelmemelidir.

### Sağlayıcıların değiştirilebilir olması

Keşif sağlayıcıları, tüm araştırma hattı tek bir sağlayıcıya bağımlı hale gelmeden değiştirilebilir olmalıdır.

## 9. Test Gereksinimleri

Keşif süreci aşağıdaki konularda test edilmelidir:

- DiscoveryRun oluşturulması.
- Sağlayıcı yanıtlarının işlenmesi.
- Adayların kaydedilmesi.
- Mükerrer katalog öğelerinin önlenmesi.
- DiscoveryEvidence oluşturulması.
- Kaynak sonuçlarının toplanması.
- İşlem durumlarının geçişleri.
- Aday incelemesi ve manuel seçim.
- Hata yönetimi.
- Keşif ve araştırma kayıtları arasındaki izlenebilirlik.

Testler hem başarılı keşifleri hem de eksik veya başarısız sağlayıcı yanıtlarını doğrulamalıdır.

## 10. Kısıtlamalar ve Gelecekteki Geliştirmeler

Discovery Module, gelişmeye devam eden araştırma mimarisinin bir parçasıdır.

Gelecekte değerlendirilebilecek geliştirmeler:

- Yeni keşif sağlayıcılarının eklenmesi.
- Daha geniş destinasyon kategorileri.
- Çok ülkeli keşif yapılandırmaları.
- Aday eşleştirme ve mükerrer kayıt önleme mekanizmasının geliştirilmesi.
- Daha ayrıntılı keşif geçmişi.
- Sağlayıcıdan bağımsız arama arayüzleri.
- Keşif kalitesi ve maliyetinin daha iyi izlenmesi.

Bu geliştirmeler; keşif, araştırma değerlendirmesi ve insan seçimi arasındaki sorumluluk ayrımını korumalıdır.

## 11. Mevcut Durum

**Durum: Geliştirildi**

Discovery Module, araştırma hattında kullanılan keşif ve kanıt kayıt yeteneklerini sağlar.

Bağımsız bir ajan değildir; kaynak güvenilirliğini kendi başına kesinleştirmez ve içerik yayınlama yetkisi vermez.

---

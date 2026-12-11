
# Research Agent

**Project:** Travel Content AI Agent  
**Document Version:** 1.2.0  
**Agent Version:** 0.4.0  
**Last Updated:** 2026-12-11  
**Status:** Implemented

---

# PART I — ENGLISH

## 1. Purpose

The Research Agent is responsible for collecting, evaluating, and organizing information about travel destinations.

Its primary purpose is to provide downstream components with structured research material supported by traceable sources.

The agent does not simply retrieve information. It evaluates source relevance and reliability, preserves source metadata, and records research results for later processing.

The Research Agent establishes the evidence foundation used by the Content Agent.

## 2. Responsibilities

The Research Agent is responsible for:

- Finding information sources related to a destination.
- Collecting source content and metadata.
- Classifying sources by type.
- Evaluating source relevance.
- Evaluating source reliability.
- Recording evaluation results.
- Maintaining source provenance and traceability.
- Making evaluated research material available to downstream components.

The agent aims to reduce unsupported content generation by providing structured, evaluated source material.

## 3. Out of Scope

The Research Agent does not:

- Generate final destination articles or stories.
- Decide whether generated content is ready for publication.
- Perform image discovery.
- Verify image copyright or licensing rights.
- Make legal decisions.
- Perform the Quality Agent's content assessment.
- Manage the complete multi-agent workflow.
- Automatically approve or publish content.

These responsibilities belong to other components.

## 4. Inputs

The Research Agent works with destination-related information and research configuration.

Typical inputs include:

| Input | Description |
|---|---|
| Destination | Destination or catalog item to research |
| Search query | Query used to discover relevant sources |
| Research approach | Strategy used to discover sources |
| Source data | Retrieved source content and metadata |
| Evaluation configuration | Criteria used for relevance and reliability assessment |

The exact research configuration may vary depending on the destination, research task, and supported discovery providers.

## 5. Outputs

The Research Agent produces structured research results.

The research data includes information such as:

- Source URL
- Source title
- Source content
- Source type
- Relevance score
- Reliability score
- Evaluation details
- Processing status
- Collection timestamp

Research results are persisted through the discovery and research data models.

The `DiscoverySourceResult` model provides a structured record of an individual source result.

Relevant source statuses include:

- `pending`
- `processed`
- `rejected`
- `failed`

A source that fails collection or evaluation must not be treated as a successfully processed research source.

The `processed` status primarily records successful relevance processing; it does not by itself mean the source is eligible for candidate generation. Candidate eligibility is checked separately using the reliability threshold and content/URL requirements.

## 6. Source Classification

Sources are classified to make their origin and characteristics explicit.

The source categories include:

| Source Type | Description |
|---|---|
| Official | Official destination, institution, or organization sources |
| Government | Governmental and public-sector sources |
| Academic | Academic publications and research |
| Encyclopedia | Reference and encyclopedia sources |
| News | News organizations and journalism |
| Commercial | Commercial websites and businesses |
| User Generated | User-created content and community contributions |
| Other | Sources that do not fit the defined categories |

Source classification helps downstream components understand where information originated.

A source category alone does not guarantee reliability.

## 7. Research Evaluation

The Research Agent evaluates sources using two important dimensions.

### 7.1 Relevance

Relevance measures how closely a source relates to the destination and the research objective.

For example, a source about the history of Galata Tower is more relevant to a historical research task than an unrelated general tourism article.

Relevance evaluation helps prioritize useful material.

### 7.2 Reliability

Reliability estimates how dependable a source is for the intended research purpose.

Factors may include:

- Source authority
- Institutional credibility
- Editorial standards
- Evidence quality
- Origin and provenance
- Consistency with other available sources

Reliability is an evaluation result, not an absolute guarantee that every statement in a source is correct.

The current implementation uses a conservative source-type baseline, not a claim-level fact checker. Unknown domains receive the `OTHER` classification and a baseline score of `0.500`. Candidate generation requires a processed source with a reliability score of at least `0.650`. This threshold is a configurable policy constant in the evaluator and is not proof of factual accuracy.

### 7.3 Separation of Evaluation Responsibilities

The Research Agent owns source relevance and reliability evaluation.

Downstream components should consume these results rather than independently recalculating the same scores.

The Content Agent uses evaluated research material for content generation.

The Quality Agent may check whether source records have appropriate statuses and whether content references correspond to available research records. It does not replace the Research Agent's relevance or reliability evaluation.

## 8. Discovery Provider Strategy

The project is designed to avoid dependence on a single discovery provider.

A provider can help locate potential sources, but provider output is not automatically treated as verified information.

For example, Tavily is used as a discovery mechanism, not as the ultimate authority for factual claims.

The general process is:

1. Submit a destination-related search query.
2. Retrieve potential source references.
3. Collect available source information.
4. Evaluate the collected sources.
5. Persist structured research results.
6. Make suitable results available to downstream processing.

Provider-specific search results must be evaluated before being used as research evidence.

This approach supports future provider replacement and self-hosted deployments.

## 9. Internal Processing Flow

The Research Agent's logical processing flow is:

```mermaid
flowchart TD
    A["Destination Research Request"]
    B["Search Query Preparation"]
    C["Source Discovery"]
    D["Source Collection"]
    E["Source Classification"]
    F["Relevance Evaluation"]
    G["Reliability Evaluation"]
    H{"Evaluation Result"}
    I["Persist Processed Source"]
    J["Reject or Record Failure"]
    K["Evaluated Research Material"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H

    H -->|Suitable| I
    H -->|Not Suitable| J
    I --> K
```

This diagram describes the logical research process. Provider-specific operations and supporting services are responsible for the individual processing steps.

## 10. Data Persistence and Traceability

Research results must remain traceable.

The system maintains a distinction between:

- The destination being researched
- The discovery run that initiated the research
- Individual source results
- Evaluation details associated with each source

This structure helps preserve research history and prevents repeated discovery operations from unnecessarily duplicating catalog items.

Within one DiscoveryRun, an exact source URL is stored only once. Duplicate results from the same provider response are skipped, and a source saved by an earlier attempt is reused on retry. The same URL may still be stored independently in a different DiscoveryRun so that each run retains its own research history.

The Research Agent claims a DiscoveryRun atomically before Search, Evaluate, or Extract calls begin. If an error occurs before candidate persistence starts, the claim is released and the run returns to PENDING for a safe retry. Once candidate processing begins, DiscoveryRunner remains responsible for completing or failing the run.

The resulting research records can be referenced by downstream content generation and quality assessment.

Traceability is important because a generated statement should be connected to the research material that supports it.

## 11. Integration with Other Components

### 11.1 Discovery Module

The Discovery Module identifies potential destinations and manages catalog discovery records.

The Research Agent uses destination information to conduct more detailed research.

Discovery and research are related but distinct responsibilities.

### 11.2 Content Agent

The Content Agent consumes evaluated research material.

The handoff provides source information that can support generated destination content.

The Content Agent is responsible for generating the content and maintaining the relevant source references.

### 11.3 Quality Agent

The Quality Agent currently evaluates destination content.

It can inspect research-related conditions such as source processing status and source-reference consistency.

It does not independently repeat source relevance or reliability evaluation.

### 11.4 Orchestrator

The Orchestrator coordinates the multi-agent workflow and invokes the Research Agent during the research stage. It decides which downstream stage receives the result and routes unresolved candidate reviews to human review.

The Research Agent remains focused on destination research and does not manage the overall multi-agent workflow.

## 12. Error Handling

Research processing should distinguish between successful, rejected, and failed operations.

Examples include:

| Scenario | Expected Handling |
|---|---|
| No sources found | Record the discovery outcome without inventing source results. |
| Source cannot be accessed | Record collection failure. |
| Source content is unavailable | Do not treat the source as fully collected. |
| Source is irrelevant | Reject or exclude it according to evaluation rules. |
| Source reliability is insufficient | Do not present it as dependable research material. |
| Evaluation cannot be completed | Preserve the incomplete or failed state. |
| Provider request fails | Record the provider-related failure and release the pre-persistence Run claim to PENDING so the operation can be retried. |
| Another process already claimed the Run | Reject the second start before making external API calls. |
| A pre-persistence pipeline or candidate-generation error occurs | Release the Run claim to PENDING; do not create a second source row when the same URL is encountered on retry. |
| Candidate persistence fails after processing starts | Let DiscoveryRunner record the Run as FAILED. |

A technical error must not be silently converted into a successful research result.

## 13. Testing and Validation

The Research Agent and its supporting services should be validated through tests covering:

- Source discovery and collection
- Source classification
- Relevance evaluation
- Reliability evaluation
- Source status transitions
- Persistence behavior
- Error handling and retry release behavior
- Atomic Run claiming before external API calls
- Duplicate URL handling within one DiscoveryRun
- Reuse of existing source records on retry
- Data handoff to downstream components

Tests should verify both successful processing and failure scenarios.

Research results should be reproducible where deterministic evaluation rules are used.

## 14. Limitations

The Research Agent has important limitations:

- A discovered source is not automatically trustworthy.
- A high reliability score does not guarantee that every statement is correct.
- Source availability and content can change over time.
- Conflicting sources may require additional investigation.
- Automated evaluation cannot replace expert judgment in every research scenario.
- Provider search results may contain incomplete or misleading information.

The system should preserve these limitations instead of presenting evaluation scores as absolute truth.

## 15. Future Improvements

Potential improvements include:

- Additional discovery providers.
- Better multilingual source discovery.
- Canonical URL deduplication across equivalent URL forms.
- Cross-source contradiction detection.
- More detailed source provenance.
- Research coverage analysis.
- Destination-specific research strategies.
- Improved source freshness evaluation.
- Orchestrator-based research scheduling and coordination.

These improvements should preserve provider independence and evidence traceability.

## 16. Conclusion

The Research Agent provides the evidence foundation for the Travel Content AI Agent system.

By separating source discovery, collection, classification, and evaluation from content generation, the architecture makes research responsibilities explicit and easier to validate.

Its most important contribution is not the number of sources it finds, but the quality, traceability, and usefulness of the research material it provides to downstream components.

---

# BÖLÜM II — TÜRKÇE

## 1. Amaç

Research Agent, seyahat destinasyonları hakkında bilgi kaynaklarının toplanmasından, değerlendirilmesinden ve düzenlenmesinden sorumludur.

Temel amacı, sonraki bileşenlere izlenebilir kaynaklarla desteklenen yapılandırılmış araştırma materyali sağlamaktır.

Ajan yalnızca bilgi aramaz. Kaynakların ilgililiğini ve güvenilirliğini değerlendirir, kaynak metadata bilgilerini korur ve araştırma sonuçlarını sonraki işlemler için kaydeder.

Research Agent, Content Agent tarafından kullanılacak kanıt temelini oluşturur.

## 2. Sorumluluklar

Research Agent'ın sorumlulukları:

- Bir destinasyonla ilgili bilgi kaynaklarını bulmak.
- Kaynak içeriklerini ve metadata bilgilerini toplamak.
- Kaynakları türlerine göre sınıflandırmak.
- Kaynak ilgililiğini değerlendirmek.
- Kaynak güvenilirliğini değerlendirmek.
- Değerlendirme sonuçlarını kaydetmek.
- Kaynakların köken ve izlenebilirlik bilgilerini korumak.
- Değerlendirilmiş araştırma materyallerini sonraki bileşenlere sunmak.

Ajanın amacı, yapılandırılmış ve değerlendirilmiş kaynak materyali sağlayarak desteklenmeyen içerik üretimi riskini azaltmaktır.

## 3. Sorumluluk Alanı Dışında Kalanlar

Research Agent:

- Nihai destinasyon makaleleri veya hikâyeleri üretmez.
- Üretilen içeriğin yayınlanmaya hazır olup olmadığına karar vermez.
- Görsel keşfi gerçekleştirmez.
- Görsellerin telif veya lisans haklarını doğrulamaz.
- Hukuki karar vermez.
- Quality Agent'ın içerik değerlendirmesini gerçekleştirmez.
- Çok ajanlı sistemin tamamını yönetmez.
- İçeriği otomatik olarak onaylamaz veya yayınlamaz.

Bu sorumluluklar diğer bileşenlere aittir.

## 4. Girdiler

Research Agent, destinasyonla ilgili bilgiler ve araştırma yapılandırmasıyla çalışır.

Tipik girdiler şunlardır:

| Girdi | Açıklama |
|---|---|
| Destinasyon | Araştırılacak destinasyon veya katalog öğesi |
| Arama sorgusu | İlgili kaynakları keşfetmek için kullanılan sorgu |
| Araştırma yaklaşımı | Kaynak keşfinde kullanılan strateji |
| Kaynak verileri | Elde edilen kaynak içerikleri ve metadata bilgileri |
| Değerlendirme yapılandırması | İlgililik ve güvenilirlik değerlendirme kriterleri |

Araştırma yapılandırması destinasyona, araştırma görevine ve desteklenen keşif sağlayıcılarına göre değişebilir.

## 5. Çıktılar

Research Agent yapılandırılmış araştırma sonuçları üretir.

Araştırma verileri aşağıdaki bilgileri içerebilir:

- Kaynak URL'si
- Kaynak başlığı
- Kaynak içeriği
- Kaynak türü
- İlgililik puanı
- Güvenilirlik puanı
- Değerlendirme ayrıntıları
- İşlem durumu
- Toplanma zamanı

Araştırma sonuçları keşif ve araştırma veri modelleri aracılığıyla kalıcı olarak saklanır.

`DiscoverySourceResult` modeli, her bir kaynak sonucu için yapılandırılmış kayıt sağlar.

İlgili kaynak durumları:

- `pending`
- `processed`
- `rejected`
- `failed`

Toplanması veya değerlendirilmesi başarısız olan bir kaynak, başarıyla işlenmiş araştırma kaynağı olarak değerlendirilmemelidir.

`processed` durumu öncelikle ilgililik değerlendirmesinin tamamlandığını belirtir; tek başına kaynağın aday üretiminde kullanılabileceği anlamına gelmez. Aday uygunluğu, güvenilirlik eşiği ile içerik ve URL koşulları ayrıca kontrol edilerek belirlenir.

## 6. Kaynak Sınıflandırması

Kaynaklar, kökenlerini ve özelliklerini açıkça tanımlamak amacıyla sınıflandırılır.

Kaynak kategorileri şunlardır:

| Kaynak Türü | Açıklama |
|---|---|
| Official | Resmî destinasyon, kurum veya kuruluş kaynakları |
| Government | Devlet kurumları ve kamu kaynakları |
| Academic | Akademik yayınlar ve araştırmalar |
| Encyclopedia | Referans ve ansiklopedi kaynakları |
| News | Haber kuruluşları ve gazetecilik kaynakları |
| Commercial | Ticari internet siteleri ve işletmeler |
| User Generated | Kullanıcılar ve topluluklar tarafından oluşturulan içerikler |
| Other | Tanımlanmış diğer kategorilere uymayan kaynaklar |

Kaynak sınıflandırması, sonraki bileşenlerin bilginin nereden geldiğini anlamasına yardımcı olur.

Bir kaynağın kategorisi tek başına güvenilir olduğunu garanti etmez.

## 7. Araştırma Değerlendirmesi

Research Agent, kaynakları iki önemli boyuta göre değerlendirir.

### 7.1 İlgililik (Relevance)

İlgililik, bir kaynağın destinasyon ve araştırma amacıyla ne kadar bağlantılı olduğunu ölçer.

Örneğin Galata Kulesi'nin tarihini anlatan bir kaynak, tarih araştırması için genel bir turizm makalesinden daha ilgili olabilir.

İlgililik değerlendirmesi, faydalı araştırma materyallerinin önceliklendirilmesine yardımcı olur.

### 7.2 Güvenilirlik (Reliability)

Güvenilirlik, bir kaynağın amaçlanan araştırma için ne ölçüde güvenilir olduğunu değerlendirir.

Dikkate alınabilecek faktörler:

- Kaynağın otoritesi
- Kurumsal güvenilirliği
- Editoryal standartları
- Kanıt kalitesi
- Kaynağın kökeni
- Mevcut diğer kaynaklarla tutarlılığı

Güvenilirlik bir değerlendirme sonucudur. Kaynaktaki her ifadenin doğru olduğuna dair mutlak garanti değildir.

Mevcut uygulama, iddia düzeyinde doğrulama değil, kaynak türüne dayalı ihtiyatlı bir başlangıç puanı kullanır. Bilinmeyen alan adları `OTHER` olarak sınıflandırılır ve `0.500` başlangıç puanı alır. Aday üretimi için kaynağın `processed` olması ve güvenilirlik puanının en az `0.650` olması gerekir. Bu eşik evaluator içindeki politika sabitidir; bilginin doğruluğunu kanıtlamaz.

### 7.3 Değerlendirme Sorumluluklarının Ayrılması

Kaynak ilgililiği ve güvenilirliğinin değerlendirilmesi Research Agent'ın sorumluluğundadır.

Sonraki bileşenler aynı puanları bağımsız olarak yeniden hesaplamak yerine bu sonuçları kullanmalıdır.

Content Agent, içerik üretiminde değerlendirilmiş araştırma materyallerini kullanır.

Quality Agent; kaynak kayıtlarının uygun durumlarda olup olmadığını ve içerik referanslarının mevcut araştırma kayıtlarıyla eşleşip eşleşmediğini kontrol edebilir. Research Agent'ın ilgililik veya güvenilirlik değerlendirmesinin yerine geçmez.

## 8. Keşif Sağlayıcısı Stratejisi

Proje tek bir keşif sağlayıcısına bağımlı olmayacak şekilde tasarlanmıştır.

Bir sağlayıcı potansiyel kaynakların bulunmasına yardımcı olabilir; ancak sağlayıcının döndürdüğü sonuçlar otomatik olarak doğrulanmış bilgi kabul edilmez.

Örneğin Tavily, nihai bilgi otoritesi olarak değil, kaynak keşif mekanizması olarak kullanılır.

Genel süreç şöyledir:

1. Destinasyonla ilgili bir arama sorgusu oluşturulur.
2. Potansiyel kaynak referansları elde edilir.
3. Mevcut kaynak bilgileri toplanır.
4. Toplanan kaynaklar değerlendirilir.
5. Yapılandırılmış araştırma sonuçları kaydedilir.
6. Uygun sonuçlar sonraki işlem aşamalarına sunulur.

Sağlayıcıya özgü arama sonuçları, araştırma kanıtı olarak kullanılmadan önce değerlendirilmelidir.

Bu yaklaşım gelecekte farklı sağlayıcılara geçişi ve self-hosted kurulumları destekler.

## 9. İç İşlem Akışı

Research Agent'ın mantıksal işlem akışı:

```mermaid
flowchart TD
    A["Destinasyon Araştırma Talebi"]
    B["Arama Sorgusunun Hazırlanması"]
    C["Kaynak Keşfi"]
    D["Kaynak Toplama"]
    E["Kaynak Sınıflandırması"]
    F["İlgililik Değerlendirmesi"]
    G["Güvenilirlik Değerlendirmesi"]
    H{"Değerlendirme Sonucu"}
    I["İşlenmiş Kaynağın Kaydedilmesi"]
    J["Kaynağı Reddet veya Hata Kaydet"]
    K["Değerlendirilmiş Araştırma Materyali"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H

    H -->|Uygun| I
    H -->|Uygun Değil| J
    I --> K
```

Bu diyagram mantıksal araştırma sürecini açıklar. Sağlayıcıya özgü işlemler ve destekleyici servisler, ilgili işlem adımlarını yürütür.

## 10. Veri Saklama ve İzlenebilirlik

Araştırma sonuçları izlenebilir olmalıdır.

Sistem aşağıdaki kayıtları birbirinden ayrı tutar:

- Araştırılan destinasyon
- Araştırmayı başlatan Discovery Run
- Tekil kaynak sonuçları
- Her kaynakla ilişkili değerlendirme ayrıntıları

Bu yapı araştırma geçmişinin korunmasına yardımcı olur ve tekrarlanan keşif işlemlerinin katalogda gereksiz yere yinelenen kayıtlar oluşturmasını önler.

Aynı DiscoveryRun içinde aynı kaynak URL'si yalnızca bir kez kaydedilir. Aynı sağlayıcı yanıtındaki tekrarlar atlanır; önceki bir denemede kaydedilmiş kaynak ise yeniden denemede tekrar kullanılır. Farklı DiscoveryRun kayıtları aynı URL'yi bağımsız olarak saklayabilir; böylece her çalışmanın araştırma geçmişi korunur.

Research Agent, Search, Evaluate veya Extract çağrıları başlamadan önce DiscoveryRun kaydını atomik olarak sahiplenir. Aday kayıt işlemi başlamadan önce hata oluşursa sahiplik bırakılır ve Run güvenli yeniden deneme için PENDING durumuna döner. Aday işleme başladıktan sonra Run'ın tamamlanması veya başarısız olması DiscoveryRunner'ın sorumluluğunda kalır.

Ortaya çıkan araştırma kayıtları, sonraki içerik üretimi ve kalite değerlendirmesi süreçlerinde referans olarak kullanılabilir.

İzlenebilirlik önemlidir; çünkü üretilen bir ifade, onu destekleyen araştırma materyaliyle ilişkilendirilebilmelidir.

## 11. Diğer Bileşenlerle Entegrasyon

### 11.1 Discovery Module

Discovery Module, potansiyel destinasyonları belirler ve katalog keşif kayıtlarını yönetir.

Research Agent, daha ayrıntılı araştırma gerçekleştirmek için destinasyon bilgilerini kullanır.

Keşif ve araştırma birbiriyle ilişkili ancak farklı sorumluluklardır.

### 11.2 Content Agent

Content Agent, değerlendirilmiş araştırma materyallerini kullanır.

Veri aktarımı, üretilen destinasyon içeriğini destekleyebilecek kaynak bilgilerini sağlar.

İçeriği üretmek ve ilgili kaynak referanslarını korumak Content Agent'ın sorumluluğundadır.

### 11.3 Quality Agent

Quality Agent şu anda destinasyon içeriğini değerlendirir.

Kaynakların işlenme durumu ve kaynak referanslarının tutarlılığı gibi araştırmayla ilgili koşulları kontrol edebilir.

Kaynak ilgililiği veya güvenilirliği değerlendirmesini bağımsız olarak tekrarlamaz.

### 11.4 Orchestrator

Orchestrator çok ajanlı iş akışını koordine eder ve araştırma aşamasında Research Agent'ı çalıştırır. Sonucun hangi sonraki aşamaya aktarılacağını belirler ve çözümlenmemiş aday incelemelerini insan incelemesine yönlendirir.

Research Agent destinasyon araştırmasına odaklanır ve genel çok ajanlı iş akışını yönetmez.

## 12. Hata Yönetimi

Araştırma işlemleri başarılı, reddedilmiş ve başarısız sonuçları birbirinden ayırmalıdır.

Örnekler:

| Senaryo | Beklenen Davranış |
|---|---|
| Kaynak bulunamadı | Kaynak sonucu uydurulmadan keşif sonucu kaydedilir. |
| Kaynağa erişilemiyor | Toplama başarısızlığı kaydedilir. |
| Kaynak içeriği mevcut değil | Kaynak tamamen toplanmış gibi değerlendirilmez. |
| Kaynak ilgisiz | Değerlendirme kurallarına göre reddedilir veya kapsam dışında bırakılır. |
| Kaynak güvenilirliği yetersiz | Güvenilir araştırma materyali olarak sunulmaz. |
| Değerlendirme tamamlanamıyor | Eksik veya başarısız durum korunur. |
| Sağlayıcı isteği başarısız | Sağlayıcı kaynaklı hata kaydedilir ve işlem öncesi Run sahipliği yeniden deneme için PENDING durumuna bırakılır. |
| Run başka bir işlem tarafından zaten sahiplenilmiş | İkinci başlatma, harici API çağrıları yapılmadan reddedilir. |
| Pipeline veya aday üretiminde, kayıt aşamasından önce hata oluşur | Run sahipliği PENDING durumuna bırakılır; aynı URL yeniden geldiğinde ikinci kaynak kaydı oluşturulmaz. |
| Aday kayıt işlemi başladıktan sonra hata oluşur | DiscoveryRunner Run durumunu FAILED olarak kaydeder. |

Teknik bir hata sessizce başarılı bir araştırma sonucuna dönüştürülmemelidir.

## 13. Test ve Doğrulama

Research Agent ve destekleyici servisleri aşağıdaki konuları kapsayan testlerle doğrulanmalıdır:

- Kaynak keşfi ve toplama
- Kaynak sınıflandırması
- İlgililik değerlendirmesi
- Güvenilirlik değerlendirmesi
- Kaynak durum geçişleri
- Veri saklama davranışı
- Hata yönetimi ve yeniden deneme için Run sahipliğinin bırakılması
- Harici API çağrılarından önce atomik Run sahiplenme
- Aynı DiscoveryRun içindeki yinelenen URL davranışı
- Yeniden denemede mevcut kaynak kayıtlarının kullanılması
- Sonraki bileşenlere veri aktarımı

Testler hem başarılı işlem senaryolarını hem de hata durumlarını doğrulamalıdır.

Deterministik değerlendirme kurallarının kullanıldığı durumlarda araştırma sonuçları tekrarlanabilir olmalıdır.

## 14. Sınırlamalar

Research Agent'ın önemli sınırlamaları vardır:

- Keşfedilen bir kaynak otomatik olarak güvenilir değildir.
- Yüksek güvenilirlik puanı, kaynaktaki her ifadenin doğru olduğunu garanti etmez.
- Kaynakların erişilebilirliği ve içerikleri zaman içinde değişebilir.
- Çelişkili kaynaklar ek araştırma gerektirebilir.
- Otomatik değerlendirme her araştırma senaryosunda uzman görüşünün yerini alamaz.
- Sağlayıcıların arama sonuçları eksik veya yanıltıcı bilgiler içerebilir.

Sistem, değerlendirme puanlarını mutlak gerçek gibi sunmak yerine bu sınırlamaları korumalıdır.

## 15. Gelecekteki İyileştirmeler

Olası geliştirmeler:

- Ek keşif sağlayıcıları.
- Daha iyi çok dilli kaynak keşfi.
- Eşdeğer URL biçimleri arasında kanonik URL tekilleştirmesi.
- Kaynaklar arası çelişki tespiti.
- Daha ayrıntılı kaynak köken bilgileri.
- Araştırma kapsamı analizi.
- Destinasyona özel araştırma stratejileri.
- Geliştirilmiş kaynak güncelliği değerlendirmesi.
- Orchestrator tabanlı araştırma planlama ve koordinasyonu.

Bu geliştirmeler sağlayıcı bağımsızlığını ve kanıt izlenebilirliğini korumalıdır.

## 16. Sonuç

Research Agent, Travel Content AI Agent sisteminin kanıt temelini oluşturur.

Kaynak keşfi, toplama, sınıflandırma ve değerlendirme süreçlerinin içerik üretiminden ayrılması, araştırma sorumluluklarını açık ve doğrulanabilir hâle getirir.

En önemli katkısı bulduğu kaynak sayısı değil; sonraki bileşenlere sağladığı araştırma materyalinin kalitesi, izlenebilirliği ve kullanılabilirliğidir.


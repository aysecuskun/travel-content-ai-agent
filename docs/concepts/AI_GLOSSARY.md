
# AI and Software Engineering Glossary

**Document Version:** 1.0.0  
**Project:** Travel Content AI Agent  
**Scope:** AI, Agent Architecture, Evidence, Evaluation and Software Engineering

---

# PART 1 — ENGLISH

## 1. Purpose

This glossary explains the key concepts used throughout the Travel Content AI Agent project.

It provides a shared vocabulary for understanding the system architecture, agent responsibilities, research pipeline, evidence management, quality evaluation, and future orchestration design.

The definitions focus on how each concept relates to this project rather than providing only general academic definitions.

## 2. Artificial Intelligence (AI)

Artificial Intelligence refers to computer systems designed to perform tasks that typically require human-like intelligence.

In this project, AI is used to support:

- Travel research.
- Information extraction.
- Content generation.
- Structured analysis.
- Evidence-based decision support.

AI-generated output is not automatically considered accurate. Outputs must be evaluated against available evidence and system rules.

## 3. Large Language Model (LLM)

A Large Language Model is an AI model trained to understand and generate human language.

LLMs can process instructions, interpret text, summarize information, and generate structured or natural-language responses.

In this project, an LLM is used primarily for language-based tasks such as travel content generation.

An LLM does not independently guarantee:

- Factual accuracy.
- Source reliability.
- Copyright ownership.
- License validity.
- Legal permission.

These concerns require separate evidence collection, validation, and review mechanisms.

## 4. AI Agent

An AI Agent is a software component designed to perform a defined task by combining instructions, data, tools, and decision logic.

An agent may use an LLM, deterministic code, external services, or a combination of these.

In this project, agents have specialized responsibilities:

- Research Agent: source evaluation.
- Content Agent: travel content generation.
- Image Agent: image discovery and rights evidence preparation.
- Copyright Agent: structured copyright risk assessment.
- Quality Agent: output quality evaluation.
- Orchestrator Agent: coordinates the implemented destination workflow, persists checkpoints, applies review gates, and routes bounded Content rework.

An agent does not need to use an LLM for every operation. Deterministic code is often more appropriate for validation and policy enforcement.

## 5. Multi-Agent Architecture

A Multi-Agent Architecture is a system in which multiple specialized agents cooperate to achieve a larger objective.

Instead of placing every responsibility into one large component, tasks are divided according to domain boundaries.

In this project, specialization helps separate:

- Research.
- Content generation.
- Image processing.
- Copyright assessment.
- Quality evaluation.
- Workflow coordination.

This separation improves maintainability, testability, and responsibility ownership.

It also requires clearly defined interfaces and data contracts between components.

## 6. Orchestration

Orchestration is the coordination and management of multiple operations or components within a workflow.

In an agent-based system, orchestration may include:

- Selecting the next agent.
- Managing execution order.
- Tracking workflow state.
- Routing feedback.
- Controlling retries.
- Enforcing iteration limits.
- Managing approval gates.

In this project, the Orchestrator Agent implements workflow sequencing, durable state checkpoints, Candidate Review continuation, bounded Content-only quality rework, and human-review routing. It does not automatically replay interrupted workflows or authorize publication.

Orchestration is different from domain evaluation: the Orchestrator coordinates execution, while specialist agents make domain-specific assessments.

## 7. Workflow

A Workflow is a defined sequence of operations that transforms input data into a desired result.

A workflow can include automated operations, agent execution, validation, and human approval.

In this project, a travel content workflow may involve discovery, research, content generation, image processing, copyright assessment, and quality evaluation.

The implemented destination workflow is coordinated by the Orchestrator. It includes Research, Candidate Review, Content, optional Image and Copyright processing, Quality assessment, and Human Review. This workflow is not a fully autonomous publishing pipeline.

## 8. Tool Calling

Tool Calling is the process by which an AI model or agent requests an external function or service to perform a specific operation.

Examples include:

- Searching for information.
- Retrieving source content.
- Calling an internal service.
- Processing structured data.

Tool Calling allows an agent to interact with capabilities beyond its language-generation function.

Tool results must still be validated. A successful tool call does not guarantee that the returned information is correct.

## 9. Retrieval-Augmented Generation (RAG)

Retrieval-Augmented Generation is an approach that combines information retrieval with language generation.

A system retrieves relevant information from external or internal sources and provides that information as context for an LLM.

A typical RAG pipeline includes:

1. Retrieving relevant documents.
2. Selecting useful information.
3. Providing the retrieved context to the model.
4. Generating a response based on the available context.

The Travel Content AI Agent uses collected source information and evidence to ground content generation.

This does not mean that every part of the project necessarily implements a complete vector-database-based RAG architecture.

## 10. Evidence

Evidence is recorded information that supports or challenges a claim, decision, or assessment.

In this project, evidence may include:

- Source URLs.
- Source titles.
- Collected source content.
- Exact supporting quotations.
- Image provider metadata.
- Source-page records.
- License information.
- Creator information.
- Cryptographic integrity information.

Evidence must be traceable to its origin.

The existence of evidence does not automatically prove that a claim is correct. Its relevance, reliability, completeness, and integrity must also be considered.

## 11. Provenance

Provenance describes the origin and history of information or data.

In this project, provenance helps answer questions such as:

- Where did this information come from?
- Which discovery run collected it?
- Which source supports the claim?
- Which image provider supplied the candidate?
- Which evidence records were used in an assessment?

Provenance supports transparency, auditing, and debugging.

## 12. Deterministic Evaluation

Deterministic Evaluation uses explicit rules and predictable logic to assess data.

Given the same inputs and configuration, a deterministic evaluator should produce the same result.

Examples in this project include:

- Required field validation.
- Source status checks.
- Exact quotation matching.
- Evidence integrity checks.
- Contract validation.
- Policy rule evaluation.

Deterministic evaluation is particularly useful when decisions must be reproducible and testable.

## 13. LLM-Based Evaluation

LLM-Based Evaluation uses a language model to assess content or interpret information.

It may be useful for tasks that require semantic understanding, such as:

- Narrative coherence.
- Readability.
- Relevance of generated text.
- Semantic consistency.

LLM-based evaluation may be probabilistic and can produce inconsistent results.

It should not replace deterministic validation for requirements that can be checked explicitly.

## 14. Human-in-the-Loop (HITL)

Human-in-the-Loop is an approach in which people remain involved in important decisions within an automated system.

Human involvement may include:

- Reviewing discovered candidates.
- Approving content drafts.
- Reviewing copyright concerns.
- Resolving conflicting evidence.
- Authorizing publication.

In this project, human oversight is a core safety and governance principle.

Automated assessments must not silently replace required human decisions.

## 15. Feedback Loop

A Feedback Loop is a process in which evaluation results are used to improve or correct a previous output.

In the implemented destination workflow:

1. A specialist agent produces an output.
2. The Quality Agent evaluates the result.
3. Structured feedback is generated.
4. The Orchestrator routes the feedback to the relevant agent.
5. The agent performs a controlled revision.
6. The revised output is evaluated again.

This process must have explicit iteration limits to prevent endless correction cycles.

## 16. Data Contract

A Data Contract defines the expected structure, fields, types, and validation rules for information exchanged between components.

In this project, structured contracts help ensure that agents exchange predictable data.

Contracts can define:

- Required fields.
- Optional fields.
- Allowed values.
- Data types.
- Validation rules.
- Version information.

Strict contracts reduce ambiguity and make integration easier to test.

## 17. Pydantic

Pydantic is a Python library used for data validation and settings management through Python type annotations.

It is used in this project to define and validate structured agent contracts.

Pydantic helps enforce:

- Field types.
- Required values.
- Allowed enumerations.
- Nested data structures.
- Custom validation rules.
- Strict input boundaries.

For example, a contract can restrict an assessment decision to a predefined set of values such as `PASS`, `REVIEW`, `REWORK`, or `FAIL`.

## 18. Cryptographic Hash

A Cryptographic Hash is a fixed-length value generated from input data using a hash function.

In this project, SHA-256 is used to support evidence integrity checks.

A hash can help detect whether stored evidence content has changed.

However, a matching hash does not prove:

- Who created the original information.
- Whether the information was truthful.
- Whether a license is valid.
- Whether usage is legally permitted.

Integrity verification and factual or legal verification are separate concerns.

## 19. Copyright Assessment

Copyright Assessment is a structured evaluation of copyright-related evidence and potential risks.

In this project, the Copyright Agent evaluates information such as:

- Evidence integrity.
- License information.
- Creator information.
- Attribution requirements.
- Permission claims.
- Conflicting evidence.

The assessment is a technical risk evaluation, not a legal judgment.

A technical assessment must not be presented as proof of ownership or legal authorization.

## 20. Quality Assessment

Quality Assessment is a structured evaluation of whether an output meets defined quality requirements.

In this project, the Quality Agent checks the destination content pipeline against defined rules and evidence relationships.

Quality decisions include:

- `PASS`
- `REWORK`
- `REVIEW`
- `FAIL`

A quality assessment can identify issues and recommend corrections.

It does not independently authorize publication.

## 21. Idempotency

Idempotency is a property of an operation that allows repeated execution with the same input without creating unintended additional effects.

For example, repeated processing of the same discovery observation should not create unnecessary duplicate catalog items.

Idempotency is important for:

- Retry safety.
- Workflow recovery.
- Duplicate prevention.
- Reliable integrations.

## 22. Observability

Observability is the ability to understand the internal state and behavior of a system through its outputs and recorded information.

Common observability elements include:

- Logs.
- Metrics.
- Execution history.
- Error records.
- Workflow status.
- Agent execution details.

In an agent-based system, observability helps explain what happened, which component executed, and where a workflow failed.

## 23. API Cost and Token Management

LLM and external API operations may introduce usage costs and execution limits.

Token management refers to monitoring and controlling the amount of text processed or generated by a language model.

Cost-aware engineering may include:

- Limiting source content size.
- Restricting unnecessary model calls.
- Avoiding repeated evaluations.
- Using deterministic validation where appropriate.
- Applying bounded retries.
- Recording API usage.

The objective is to balance output quality, reliability, and operating cost.

## 24. Unit, Integration, and End-to-End Testing

### Unit Testing

Tests a single function, class, or component in isolation.

### Integration Testing

Tests whether multiple components work correctly together.

### End-to-End Testing

Tests a complete workflow from its initial input to its expected final outcome.

In this project, all three levels are important.

Agent-level tests do not replace integration tests, and integration tests do not replace complete workflow validation.

---

# PART 2 — TÜRKÇE

## 1. Amaç

Bu sözlük, Travel Content AI Agent projesinde kullanılan temel kavramları açıklar.

Sistem mimarisini, ajan sorumluluklarını, araştırma hattını, kanıt yönetimini, kalite değerlendirmesini ve gelecekteki orkestrasyon tasarımını anlamak için ortak bir terminoloji sağlar.

Tanımlar yalnızca genel akademik açıklamalardan oluşmaz; her kavramın bu projedeki kullanımına odaklanır.

## 2. Yapay Zekâ (Artificial Intelligence — AI)

Yapay zekâ, normalde insan zekâsı gerektiren görevleri gerçekleştirmek üzere tasarlanmış bilgisayar sistemlerini ifade eder.

Bu projede yapay zekâ şu alanları desteklemek için kullanılır:

- Seyahat araştırması.
- Bilgi çıkarımı.
- İçerik üretimi.
- Yapılandırılmış analiz.
- Kanıta dayalı karar desteği.

Yapay zekâ tarafından üretilen çıktı otomatik olarak doğru kabul edilmez. Çıktılar mevcut kanıtlar ve sistem kuralları doğrultusunda değerlendirilmelidir.

## 3. Büyük Dil Modeli (Large Language Model — LLM)

Büyük Dil Modeli, insan dilini anlamak ve üretmek üzere eğitilmiş bir yapay zekâ modelidir.

LLM'ler talimatları işleyebilir, metinleri yorumlayabilir, bilgileri özetleyebilir ve yapılandırılmış veya doğal dilde yanıtlar üretebilir.

Bu projede LLM, özellikle seyahat içeriği üretimi gibi dil tabanlı görevlerde kullanılır.

Bir LLM tek başına aşağıdakileri garanti etmez:

- Bilgilerin doğruluğu.
- Kaynakların güvenilirliği.
- Telif hakkı sahipliği.
- Lisansın geçerliliği.
- Hukuki kullanım izni.

Bu konular ayrı kanıt toplama, doğrulama ve inceleme mekanizmaları gerektirir.

## 4. Yapay Zekâ Ajanı (AI Agent)

Yapay zekâ ajanı; belirli bir görevi yerine getirmek için talimatları, verileri, araçları ve karar mantığını bir araya getiren yazılım bileşenidir.

Bir ajan LLM, deterministik kod, harici servisler veya bunların birleşimini kullanabilir.

Bu projede ajanların uzmanlık alanları şöyledir:

- Research Agent: Kaynak değerlendirmesi.
- Content Agent: Seyahat içeriği üretimi.
- Image Agent: Görsel keşfi ve hak kanıtlarının hazırlanması.
- Copyright Agent: Yapılandırılmış telif hakkı risk değerlendirmesi.
- Quality Agent: Çıktı kalite değerlendirmesi.
- Orchestrator Agent: Planlanan iş akışı koordinasyonu.

Bir ajanın her işlemde LLM kullanması gerekmez. Doğrulama ve politika uygulama gibi görevlerde deterministik kod çoğu zaman daha uygundur.

## 5. Çok Ajanlı Mimari (Multi-Agent Architecture)

Çok ajanlı mimari, daha büyük bir hedefe ulaşmak için birden fazla uzmanlaşmış ajanın birlikte çalıştığı sistem yapısıdır.

Bütün sorumlulukları tek bir büyük bileşende toplamak yerine görevler, uzmanlık alanlarına göre ayrılır.

Bu projede uzmanlaşma aşağıdaki alanların birbirinden ayrılmasını sağlar:

- Araştırma.
- İçerik üretimi.
- Görsel işleme.
- Telif hakkı değerlendirmesi.
- Kalite değerlendirmesi.
- İş akışı koordinasyonu.

Bu ayrım sürdürülebilirliği, test edilebilirliği ve sorumlulukların netliğini artırır.

Aynı zamanda bileşenler arasında açık arayüzler ve veri sözleşmeleri gerektirir.

## 6. Orkestrasyon (Orchestration)

Orkestrasyon, bir iş akışı içerisindeki birden fazla işlemin veya bileşenin koordinasyonu ve yönetimidir.

Ajan tabanlı bir sistemde orkestrasyon şu işlemleri içerebilir:

- Sıradaki ajanın belirlenmesi.
- Çalışma sırasının yönetilmesi.
- İş akışı durumunun takip edilmesi.
- Geri bildirimin yönlendirilmesi.
- Yeniden denemelerin kontrol edilmesi.
- İterasyon sınırlarının uygulanması.
- Onay kapılarının yönetilmesi.

Bu projede Orchestrator Agent, gelecekte bu yetenekleri sağlamak üzere planlanmıştır.

Orkestrasyon ile alan değerlendirmesi birbirinden farklıdır: Orchestrator yürütmeyi koordine eder, uzman ajanlar kendi alanlarına özgü değerlendirmeleri gerçekleştirir.

## 7. İş Akışı (Workflow)

İş akışı, girdi verilerini istenen bir sonuca dönüştüren tanımlı işlem sırasıdır.

Bir iş akışı otomatik işlemler, ajan yürütmeleri, doğrulamalar ve insan onayları içerebilir.

Bu projedeki bir seyahat içerik iş akışı; keşif, araştırma, içerik üretimi, görsel işleme, telif hakkı değerlendirmesi ve kalite değerlendirmesini kapsayabilir.

Tam otomatik iş akışının tamamlanması, gelecekteki Orchestrator geliştirmesine bağlıdır.

## 8. Araç Çağırma (Tool Calling)

Tool Calling, bir yapay zekâ modeli veya ajanın belirli bir işlemi gerçekleştirmek için harici bir fonksiyon ya da servis çağırmasıdır.

Örnekler:

- Bilgi aramak.
- Kaynak içeriği almak.
- Dahili bir servisi çağırmak.
- Yapılandırılmış verileri işlemek.

Tool Calling, ajanın yalnızca dil üretme yeteneğinin ötesindeki işlevlerle etkileşime girmesini sağlar.

Araç sonuçları yine doğrulanmalıdır. Bir araç çağrısının başarılı olması, dönen bilginin doğru olduğunu garanti etmez.

## 9. Getirim Destekli Üretim (Retrieval-Augmented Generation — RAG)

RAG, bilgi getirme ile dil üretimini birleştiren bir yaklaşımdır.

Sistem, harici veya dahili kaynaklardan ilgili bilgileri getirir ve bu bilgileri LLM'e bağlam olarak sunar.

Tipik bir RAG süreci şu adımları içerir:

1. İlgili dokümanların getirilmesi.
2. Yararlı bilgilerin seçilmesi.
3. Getirilen bağlamın modele sunulması.
4. Modelin mevcut bağlama dayanarak yanıt üretmesi.

Travel Content AI Agent, içerik üretimini temellendirmek için toplanmış kaynak bilgilerini ve kanıtları kullanır.

Bu durum, projenin her bölümünün mutlaka vektör veritabanı kullanan eksiksiz bir RAG mimarisi uyguladığı anlamına gelmez.

## 10. Kanıt (Evidence)

Kanıt, bir iddiayı, kararı veya değerlendirmeyi destekleyen ya da sorgulayan kayıtlı bilgidir.

Bu projede kanıtlar şunları içerebilir:

- Kaynak URL'leri.
- Kaynak başlıkları.
- Toplanan kaynak içerikleri.
- Birebir destekleyici alıntılar.
- Görsel sağlayıcı metaverileri.
- Kaynak sayfası kayıtları.
- Lisans bilgileri.
- İçerik üreticisi bilgileri.
- Kriptografik bütünlük bilgileri.

Kanıtın kaynağı izlenebilir olmalıdır.

Bir kanıtın varlığı, ilgili iddianın doğru olduğunu tek başına ispatlamaz. Kanıtın alaka düzeyi, güvenilirliği, bütünlüğü ve yeterliliği de değerlendirilmelidir.

## 11. Veri Kökeni (Provenance)

Provenance, bir bilginin veya verinin kaynağını ve geçmişini ifade eder.

Bu projede veri kökeni aşağıdaki sorulara cevap verilmesine yardımcı olur:

- Bu bilgi nereden geldi?
- Hangi keşif çalışması bu bilgiyi topladı?
- İddiayı hangi kaynak destekliyor?
- Görsel adayı hangi sağlayıcıdan geldi?
- Değerlendirmede hangi kanıt kayıtları kullanıldı?

Provenance; şeffaflığı, denetlenebilirliği ve hata ayıklamayı destekler.

## 12. Deterministik Değerlendirme (Deterministic Evaluation)

Deterministik değerlendirme, verileri açık kurallar ve öngörülebilir mantık kullanarak değerlendirmektir.

Aynı girdi ve yapılandırma kullanıldığında deterministik bir değerlendiricinin aynı sonucu üretmesi beklenir.

Bu projedeki örnekler:

- Zorunlu alan kontrolleri.
- Kaynak durum kontrolleri.
- Birebir alıntı eşleştirmesi.
- Kanıt bütünlüğü kontrolleri.
- Veri sözleşmesi doğrulaması.
- Politika kurallarının değerlendirilmesi.

Deterministik değerlendirme, kararların tekrar üretilebilir ve test edilebilir olması gereken durumlarda özellikle kullanışlıdır.

## 13. LLM Tabanlı Değerlendirme (LLM-Based Evaluation)

LLM tabanlı değerlendirme, bir dil modelinin içeriği değerlendirmek veya bilgiyi yorumlamak için kullanılmasıdır.

Anlamsal anlama gerektiren görevlerde yararlı olabilir:

- Anlatım tutarlılığı.
- Okunabilirlik.
- Üretilen metnin alaka düzeyi.
- Anlamsal tutarlılık.

LLM tabanlı değerlendirme olasılıksaldır ve tutarsız sonuçlar üretebilir.

Açık kurallarla kontrol edilebilen gereksinimler için deterministik doğrulamanın yerini almamalıdır.

## 14. İnsan Denetimli Süreç (Human-in-the-Loop — HITL)

Human-in-the-Loop, otomatik bir sistemde önemli kararların alınmasına insanların da dahil edildiği yaklaşımdır.

İnsan katılımı şu işlemleri içerebilir:

- Keşfedilen adayların incelenmesi.
- İçerik taslaklarının onaylanması.
- Telif hakkı konularının incelenmesi.
- Çelişkili kanıtların çözümlenmesi.
- Yayınlama yetkisinin verilmesi.

Bu projede insan denetimi temel bir güvenlik ve yönetişim ilkesidir.

Otomatik değerlendirmeler, gerekli insan kararlarının sessizce yerini almamalıdır.

## 15. Geri Bildirim Döngüsü (Feedback Loop)

Geri bildirim döngüsü, değerlendirme sonuçlarının önceki bir çıktıyı geliştirmek veya düzeltmek için kullanıldığı süreçtir.

Uygulanan destinasyon iş akışında:

1. Uzman ajan bir çıktı üretir.
2. Quality Agent sonucu değerlendirir.
3. Yapılandırılmış geri bildirim oluşturulur.
4. Orchestrator geri bildirimi ilgili ajana yönlendirir.
5. Ajan kontrollü bir düzeltme gerçekleştirir.
6. Düzeltilmiş çıktı yeniden değerlendirilir.

Sonsuz düzeltme döngülerini önlemek için bu süreç açık iterasyon sınırlarına sahip olmalıdır.

## 16. Veri Sözleşmesi (Data Contract)

Veri sözleşmesi, bileşenler arasında aktarılan bilgilerin beklenen yapısını, alanlarını, türlerini ve doğrulama kurallarını tanımlar.

Bu projede yapılandırılmış sözleşmeler, ajanların öngörülebilir veri alışverişi yapmasına yardımcı olur.

Sözleşmeler şunları tanımlayabilir:

- Zorunlu alanlar.
- İsteğe bağlı alanlar.
- İzin verilen değerler.
- Veri türleri.
- Doğrulama kuralları.
- Sürüm bilgileri.

Katı veri sözleşmeleri belirsizliği azaltır ve entegrasyon testlerini kolaylaştırır.

## 17. Pydantic

Pydantic, Python tür açıklamalarını kullanarak veri doğrulama ve ayar yönetimi sağlayan bir Python kütüphanesidir.

Bu projede yapılandırılmış ajan sözleşmelerini tanımlamak ve doğrulamak için kullanılır.

Pydantic şu kontrollerin uygulanmasına yardımcı olur:

- Alan türleri.
- Zorunlu değerler.
- İzin verilen enum değerleri.
- İç içe veri yapıları.
- Özel doğrulama kuralları.
- Katı girdi sınırları.

Örneğin bir sözleşme, değerlendirme kararını `PASS`, `REVIEW`, `REWORK` veya `FAIL` gibi önceden tanımlanmış değerlerle sınırlandırabilir.

## 18. Kriptografik Hash (Cryptographic Hash)

Kriptografik hash, bir hash fonksiyonu kullanılarak girdi verilerinden üretilen sabit uzunluklu değerdir.

Bu projede SHA-256, kanıt bütünlüğü kontrollerini desteklemek için kullanılır.

Hash değeri, saklanan kanıt içeriğinin değişip değişmediğini tespit etmeye yardımcı olabilir.

Ancak eşleşen bir hash aşağıdakileri kanıtlamaz:

- Orijinal bilgiyi kimin oluşturduğu.
- Bilginin doğru olup olmadığı.
- Lisansın geçerli olup olmadığı.
- Kullanımın hukuken izinli olup olmadığı.

Bütünlük doğrulaması ile olgusal veya hukuki doğrulama farklı konulardır.

## 19. Telif Hakkı Değerlendirmesi (Copyright Assessment)

Copyright Assessment, telif hakkıyla ilişkili kanıtların ve olası risklerin yapılandırılmış biçimde değerlendirilmesidir.

Bu projede Copyright Agent şu bilgileri değerlendirir:

- Kanıt bütünlüğü.
- Lisans bilgileri.
- İçerik üreticisi bilgileri.
- Atıf gereksinimleri.
- İzin iddiaları.
- Çelişkili kanıtlar.

Bu değerlendirme teknik bir risk analizidir; hukuki karar değildir.

Teknik değerlendirme, sahipliğin veya hukuki kullanım izninin kanıtı olarak sunulmamalıdır.

## 20. Kalite Değerlendirmesi (Quality Assessment)

Quality Assessment, bir çıktının tanımlanmış kalite gereksinimlerini karşılayıp karşılamadığını yapılandırılmış biçimde değerlendirmektir.

Bu projede Quality Agent, destinasyon içerik sürecindeki çıktıları tanımlanmış kurallar ve kanıt ilişkileri doğrultusunda kontrol eder.

Kalite kararları:

- `PASS`
- `REWORK`
- `REVIEW`
- `FAIL`

Kalite değerlendirmesi sorunları belirleyebilir ve düzeltme önerileri sunabilir.

Ancak bağımsız olarak yayınlama yetkisi vermez.

## 21. Tekrarlanabilir İşlem (Idempotency)

Idempotency, aynı girdilerle tekrar çalıştırılan bir işlemin istenmeyen ek etkilere neden olmaması özelliğidir.

Örneğin aynı keşif gözleminin tekrar işlenmesi gereksiz mükerrer katalog kayıtları oluşturmamalıdır.

Idempotency şu konularda önemlidir:

- Güvenli yeniden deneme.
- İş akışının kurtarılması.
- Mükerrer kayıtların önlenmesi.
- Güvenilir entegrasyonlar.

## 22. Gözlemlenebilirlik (Observability)

Observability, bir sistemin çıktıları ve kayıtlı bilgileri aracılığıyla iç durumunun ve davranışının anlaşılabilmesidir.

Yaygın gözlemlenebilirlik unsurları:

- Log kayıtları.
- Metrikler.
- Yürütme geçmişi.
- Hata kayıtları.
- İş akışı durumu.
- Ajan çalışma ayrıntıları.

Ajan tabanlı sistemlerde gözlemlenebilirlik; ne olduğunu, hangi bileşenin çalıştığını ve iş akışının nerede başarısız olduğunu anlamaya yardımcı olur.

## 23. API Maliyeti ve Token Yönetimi

LLM ve harici API işlemleri kullanım maliyetleri ve yürütme sınırları oluşturabilir.

Token yönetimi, bir dil modelinin işlediği veya ürettiği metin miktarının takip edilmesi ve kontrol edilmesidir.

Maliyet farkındalığına dayalı mühendislik şu uygulamaları içerebilir:

- Kaynak içerik boyutunu sınırlamak.
- Gereksiz model çağrılarını azaltmak.
- Tekrarlanan değerlendirmelerden kaçınmak.
- Uygun yerlerde deterministik doğrulama kullanmak.
- Yeniden denemeleri sınırlandırmak.
- API kullanımını kayıt altına almak.

Amaç; çıktı kalitesi, güvenilirlik ve işletim maliyeti arasında denge kurmaktır.

## 24. Birim, Entegrasyon ve Uçtan Uca Testler

### Birim Testi (Unit Testing)

Tek bir fonksiyonun, sınıfın veya bileşenin diğerlerinden bağımsız olarak test edilmesidir.

### Entegrasyon Testi (Integration Testing)

Birden fazla bileşenin birlikte doğru çalışıp çalışmadığının test edilmesidir.

### Uçtan Uca Test (End-to-End Testing)

Bir iş akışının başlangıç girdisinden beklenen nihai sonucuna kadar tamamının test edilmesidir.

Bu projede üç test seviyesi de önemlidir.

Ajan seviyesindeki testler entegrasyon testlerinin; entegrasyon testleri de bütün iş akışının doğrulanmasının yerini tutmaz.

---

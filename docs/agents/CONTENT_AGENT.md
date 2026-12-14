
# Content Agent

**Component:** Content Agent  
**Version:** 0.2.0  
**Status:** Implemented  
**Primary Service:** `apps/catalog/services/content_generator.py`

---

# 1. English Documentation

## 1.1. Purpose

The Content Agent transforms evaluated research material into structured, evidence-based travel content.

It uses previously collected and evaluated research sources to generate destination content while preserving source traceability and enforcing minimum evidence requirements.

The agent is designed to produce reviewable content drafts, not automatically publish content.

## 1.2. Responsibilities

The Content Agent is responsible for:

- Consuming evaluated research material.
- Selecting eligible sources according to configured relevance and reliability thresholds.
- Preparing source evidence for content generation.
- Generating structured destination content.
- Producing content sections such as:
  - Story
    - Why Visit
  - Visitor Tips
- Maintaining references to the research sources used.
- Validating generated evidence quotes against source content.
- Creating content drafts for human review.
- Handling insufficient evidence conservatively.

## 1.3. Out of Scope

The Content Agent does not:

- Discover destinations independently.
- Perform the initial web research process.
- Replace the Research Agent's source evaluation.
- Recalculate source reliability or relevance scores.
- Verify image ownership or copyright.
- Perform copyright authorization.
- Evaluate the complete workflow.
- Coordinate other agents.
- Automatically approve or publish generated content.

These responsibilities belong to other components of the system.

## 1.4. Input

The Content Agent consumes research material produced by the research pipeline.

Relevant input includes:

- Discovery run information.
- Processed research source records.
- Source titles and URLs.
- Source types.
- Source content.
- Relevance scores.
- Reliability scores.
- Source evaluation results.

Only sources that satisfy the configured eligibility criteria are considered for content generation.

## 1.5. Source Eligibility

The current Content Generator configuration uses the following criteria:

| Configuration | Current Value |
|---|---:|
| Minimum relevance score | 0.650 |
| Minimum reliability score | 0.750 |
| Maximum source count | 5 |
| Maximum combined source content | 12,000 characters |
| Maximum output tokens | 3,500 |
| Request timeout | 45 seconds |
| Retry count | 0 |

Currently accepted source categories:

- Official
- Government
- Academic
- Encyclopedia
- News

These are implementation settings and may evolve through future policy changes.

The Content Agent relies on the Research pipeline's evaluation results rather than independently deciding whether a source is reliable.

## 1.6. Output

The primary output is a `ContentDraft` record.

The generated content contains structured sections:

| Section | Description |
|---|---|
| `story` | Destination background and narrative |
| `why_visit` | Reasons to visit the destination |
| `visitor_tips` | Practical visitor information |

The generation contract contains exactly three sections: `story`, `why_visit`, and `visitor_tips`.

The legacy `ContentDraft.legends` database field is retained in the current model for compatibility, but it is not part of the generation contract and is saved as an empty value.

Each generated section must satisfy the configured minimum content length.

Generated drafts are stored with the `pending_review` status.

The Content Agent does not publish content automatically.

## 1.7. Source Traceability

Source traceability is a core requirement.

The generated draft stores source references in its `source_references` field.

Each persisted source reference contains:

- `source_result_id`
- `source_title`
- `source_url`
- `source_type`
- `evidence_quote`

The `source_result_id` connects the reference to its corresponding research source record.

Evidence quotes are checked against the original source content during generation.

This helps prevent unsupported or fabricated source quotations from being stored as valid evidence.

## 1.8. Insufficient Evidence Handling

The Content Agent must not present unsupported information as established fact.

When available evidence is insufficient, the generation process uses explicit insufficient-evidence language where applicable.

Source references and evidence quotations must remain consistent with the available research material.

The system does not treat generated text as independently verified truth.

## 1.9. Internal Architecture

The current implementation is centered around:

`apps/catalog/services/content_generator.py`

The service handles the content-generation process, including:

1. Receiving the relevant research context.
2. Filtering eligible research sources.
3. Preparing source material.
4. Calling the configured language model.
5. Processing the generated response.
6. Validating required content sections.
7. Validating evidence quotations.
8. Persisting the resulting `ContentDraft`.

The language model generates content, while application-level validation enforces the defined structural and evidence requirements.

## 1.10. Human Review

Generated content is not considered publication-ready.

The draft is initially stored with:

`pending_review`

Human review remains necessary before approval and publication.

The Content Agent does not make the final publication decision.

## 1.11. Error Handling

The generation process must handle situations such as:

- Missing research material.
- No eligible sources.
- Insufficient source content.
- Invalid model output.
- Missing required content sections.
- Invalid evidence quotations.
- Model request failures.
- Request timeouts.

The system must not silently convert incomplete or invalid generation results into approved content.

## 1.12. Testing

The Content Agent and its supporting generation pipeline should be tested for:

- Source eligibility filtering.
- Source count and content-size limits.
- Structured output validation.
- Required section validation.
- Evidence quote validation.
- Source reference persistence.
- Insufficient-evidence handling.
- Model error handling.
- Draft status and persistence behavior.

Testing should verify both successful generation and conservative failure behavior.

## 1.13. Limitations

Current limitations include:

- Generated content still requires human review.
- Language-model output may contain factual errors.
- Source references do not independently prove every generated statement.
- The system does not guarantee complete factual correctness.
- Content generation depends on the quality and coverage of available research.
- Automatic publication is not supported.

## 1.14. Future Improvements

Potential improvements include:

- Stronger claim-level evidence mapping.
- Improved multilingual content generation.
- More granular content quality evaluation.
- Better handling of conflicting sources.

These improvements must preserve source traceability and human approval requirements.

---

# 2. Türkçe Dokümantasyon

## 2.1. Amaç

Content Agent, değerlendirilmiş araştırma materyallerini yapılandırılmış ve kanıta dayalı seyahat içeriklerine dönüştürür.

Daha önce toplanmış ve değerlendirilmiş araştırma kaynaklarını kullanarak destinasyon içerikleri üretir. Bu süreçte kaynakların izlenebilirliğini ve asgari kanıt gereksinimlerini korur.

Agent'ın amacı incelenebilir içerik taslakları oluşturmaktır. Otomatik yayın yapmak değildir.

## 2.2. Sorumluluklar

Content Agent aşağıdaki sorumluluklara sahiptir:

- Değerlendirilmiş araştırma materyallerini tüketmek.
- Yapılandırılmış eşiklere göre uygun kaynakları seçmek.
- İçerik üretimi için kaynak kanıtlarını hazırlamak.
- Yapılandırılmış destinasyon içerikleri oluşturmak.
- Aşağıdaki içerik bölümlerini üretmek:
  - Story
    - Why Visit
  - Visitor Tips
- Kullanılan araştırma kaynaklarına ait referansları korumak.
- Üretilen kanıt alıntılarını kaynak içerikleriyle doğrulamak.
- İnsan incelemesine sunulacak içerik taslakları oluşturmak.
- Yetersiz kanıt durumlarını temkinli şekilde ele almak.

## 2.3. Sorumluluk Alanı Dışında Kalanlar

Content Agent:

- Destinasyon keşif işlemini bağımsız olarak gerçekleştirmez.
- İlk web araştırmasını yürütmez.
- Research Agent'ın kaynak değerlendirmesinin yerini almaz.
- Kaynak güvenilirlik ve alaka puanlarını yeniden hesaplamaz.
- Görsellerin sahipliğini veya telif durumunu doğrulamaz.
- Telif hakkı onayı vermez.
- Tüm iş akışını değerlendirmez.
- Diğer agent'ları koordine etmez.
- İçeriği otomatik olarak onaylamaz veya yayınlamaz.

Bu sorumluluklar sistemdeki diğer bileşenlere aittir.

## 2.4. Girdiler

Content Agent, araştırma pipeline'ı tarafından üretilen araştırma materyallerini kullanır.

İlgili girdiler şunlardır:

- Discovery run bilgileri.
- İşlenmiş araştırma kaynakları.
- Kaynak başlıkları ve URL'leri.
- Kaynak türleri.
- Kaynak içerikleri.
- Alaka puanları.
- Güvenilirlik puanları.
- Kaynak değerlendirme sonuçları.

İçerik üretiminde yalnızca yapılandırılmış uygunluk kriterlerini karşılayan kaynaklar dikkate alınır.

## 2.5. Kaynak Uygunluk Kriterleri

Mevcut Content Generator yapılandırması aşağıdaki kriterleri kullanır:

| Yapılandırma | Mevcut Değer |
|---|---:|
| Minimum alaka puanı | 0.650 |
| Minimum güvenilirlik puanı | 0.750 |
| Maksimum kaynak sayısı | 5 |
| Maksimum toplam kaynak içeriği | 12.000 karakter |
| Maksimum çıktı token sayısı | 3.500 |
| İstek zaman aşımı | 45 saniye |
| Yeniden deneme sayısı | 0 |

Şu anda kabul edilen kaynak kategorileri:

- Official
- Government
- Academic
- Encyclopedia
- News

Bunlar mevcut uygulama yapılandırmalarıdır ve gelecekteki politika değişiklikleriyle güncellenebilir.

Content Agent, kaynakların güvenilir olup olmadığına kendisi yeniden karar vermez. Research pipeline tarafından oluşturulan değerlendirme sonuçlarını kullanır.

## 2.6. Çıktılar

Temel çıktı `ContentDraft` kaydıdır.

Üretilen içerik aşağıdaki yapılandırılmış bölümlerden oluşur:

| Bölüm | Açıklama |
|---|---|
| `story` | Destinasyonun geçmişi ve anlatısı |
| `why_visit` | Destinasyonun ziyaret edilme nedenleri |
| `visitor_tips` | Ziyaretçilere yönelik pratik bilgiler |

Güncel üretim sözleşmesi tam olarak üç bölüm içerir: `story`, `why_visit` ve `visitor_tips`.

Eski `ContentDraft.legends` veritabanı alanı mevcut modelde geriye dönük uyumluluk için tutulmaktadır; üretim sözleşmesinin parçası değildir ve boş değerle kaydedilir.

Üretilen her bölüm, yapılandırılmış minimum içerik uzunluğunu karşılamalıdır.

Oluşturulan taslaklar `pending_review` durumuyla kaydedilir.

Content Agent otomatik yayınlama yapmaz.

## 2.7. Kaynak İzlenebilirliği

Kaynak izlenebilirliği sistemin temel gereksinimlerinden biridir.

Üretilen taslak, kullanılan kaynak referanslarını `source_references` alanında saklar.

Kalıcı olarak kaydedilen her kaynak referansı şu alanları içerir:

- `source_result_id`
- `source_title`
- `source_url`
- `source_type`
- `evidence_quote`

`source_result_id`, ilgili referansı araştırma kaydıyla ilişkilendirir.

Kanıt alıntıları, içerik üretimi sırasında orijinal kaynak metniyle karşılaştırılarak kontrol edilir.

Bu kontrol, kaynakta bulunmayan alıntıların geçerli kanıt olarak kaydedilmesini önlemeye yardımcı olur.

## 2.8. Yetersiz Kanıt Yönetimi

Content Agent, desteklenmeyen bilgileri doğrulanmış gerçekler gibi sunmamalıdır.

Mevcut kanıtların yetersiz olduğu durumlarda, uygun yerlerde açık yetersiz kanıt ifadeleri kullanılır.

Kaynak referansları ve kanıt alıntıları mevcut araştırma materyalleriyle tutarlı olmalıdır.

Sistem, üretilen metni bağımsız olarak doğrulanmış gerçek kabul etmez.

## 2.9. İç Mimari

Mevcut uygulamanın temel servisi:

`apps/catalog/services/content_generator.py`

Servis, içerik üretim sürecini yönetir:

1. İlgili araştırma bağlamını alır.
2. Uygun araştırma kaynaklarını filtreler.
3. Kaynak materyallerini hazırlar.
4. Yapılandırılmış dil modeliyle iletişim kurar.
5. Üretilen yanıtı işler.
6. Zorunlu içerik bölümlerini doğrular.
7. Kanıt alıntılarını doğrular.
8. Sonuçta oluşan `ContentDraft` kaydını veritabanına kaydeder.

Dil modeli içerik üretiminden sorumludur. Uygulama seviyesindeki kontroller ise tanımlanmış yapı ve kanıt gereksinimlerini uygular.

## 2.10. İnsan İncelemesi

Üretilen içerik doğrudan yayınlanmaya hazır kabul edilmez.

Taslak başlangıçta şu durumla kaydedilir:

`pending_review`

Onay ve yayın öncesinde insan incelemesi gereklidir.

Nihai yayın kararını Content Agent vermez.

## 2.11. Hata Yönetimi

İçerik üretim sürecinde aşağıdaki durumlar ele alınmalıdır:

- Araştırma materyalinin bulunmaması.
- Uygun kaynak bulunamaması.
- Kaynak içeriğinin yetersiz olması.
- Geçersiz model çıktısı.
- Zorunlu içerik bölümlerinin eksik olması.
- Geçersiz kanıt alıntıları.
- Model isteğinin başarısız olması.
- İstek zaman aşımı.

Sistem, eksik veya geçersiz üretim sonuçlarını sessizce onaylanmış içeriğe dönüştürmemelidir.

## 2.12. Testler

Content Agent ve destekleyici içerik üretim pipeline'ı aşağıdaki konularda test edilmelidir:

- Kaynak uygunluk filtrelemesi.
- Kaynak sayısı ve içerik uzunluğu sınırları.
- Yapılandırılmış çıktı doğrulaması.
- Zorunlu içerik bölümlerinin doğrulanması.
- Kanıt alıntılarının doğrulanması.
- Kaynak referanslarının kaydedilmesi.
- Yetersiz kanıt yönetimi.
- Model hata yönetimi.
- Taslak durumu ve veritabanına kayıt davranışı.

Testler hem başarılı içerik üretimini hem de temkinli hata davranışlarını doğrulamalıdır.

## 2.13. Mevcut Sınırlamalar

Mevcut sınırlamalar şunlardır:

- Üretilen içerik hâlâ insan incelemesi gerektirir.
- Dil modeli çıktıları olgusal hatalar içerebilir.
- Kaynak referansları, üretilen her ifadeyi tek başına kanıtlamaz.
- Sistem tam olgusal doğruluk garantisi vermez.
- İçerik üretimi, mevcut araştırmanın kalitesine ve kapsamına bağlıdır.
- Otomatik yayınlama desteklenmez.

## 2.14. Gelecekteki Geliştirmeler

Olası geliştirmeler:

- İddia düzeyinde daha güçlü kanıt eşleştirmesi.
- Geliştirilmiş çok dilli içerik üretimi.
- Daha ayrıntılı içerik kalite değerlendirmesi.
- Çelişen kaynakların daha iyi yönetilmesi.

Quality Agent geri bildiriminin Content Agent'a yönlendirilmesi ve sınırlı yeniden üretim döngüsü Orchestrator üzerinden uygulanmıştır.

Bu geliştirmeler kaynak izlenebilirliğini ve insan onayı gereksinimini korumalıdır.

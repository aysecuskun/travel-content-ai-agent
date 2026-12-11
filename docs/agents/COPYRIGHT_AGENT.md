
# Copyright Agent

**Component:** Copyright Agent  
**Agent Version:** 0.1.0  
**Policy Version:** 1.0.0  
**Status:** Implemented  
**Primary Components:**
- `apps/catalog/services/copyright_agent.py`
- `apps/catalog/services/copyright_assessment_engine.py`
- `apps/catalog/services/copyright_assessment_service.py`

---

# 1. English Documentation

## 1.1. Purpose

The Copyright Agent evaluates image-related rights evidence provided by the Image Agent.

It consumes a validated `ImageEvidencePackage`, performs deterministic assessment checks, and produces a structured `CopyrightAssessment`.

Its primary purpose is to identify evidence gaps, inconsistencies, integrity problems, and potential rights-related risks before an image proceeds to human review.

The Copyright Agent is an evidence assessment component. It does not provide legal advice, establish legal ownership, or authorize publication.

## 1.2. Responsibilities

The Copyright Agent is responsible for:

- Consuming the `ImageEvidencePackage` produced by the Image Agent.
- Validating the supplied evidence package.
- Checking evidence integrity and consistency.
- Evaluating evidence category coverage.
- Checking source and creator information consistency.
- Evaluating license compatibility.
- Checking permission claim consistency.
- Evaluating attribution information.
- Reviewing preliminary verification information.
- Identifying missing, conflicting, or insufficient evidence.
- Producing structured findings and assessment checks.
- Assigning an assessment decision and risk level.
- Persisting the assessment through the assessment service.
- Requiring human review before publication.

## 1.3. Out of Scope

The Copyright Agent does not:

- Discover or download images.
- Collect external evidence independently.
- Repeat the Image Agent's rights verification process.
- Treat provider metadata as conclusive proof of ownership.
- Independently prove the truth of creator or license claims.
- Provide legal advice or legal certification.
- Make the final human copyright approval decision.
- Authorize image publication.
- Automatically approve images for publication.
- Coordinate the complete agent workflow.

Image discovery and evidence collection belong to the Image Agent. Final human review remains a separate process.

## 1.4. Input Contract

The primary input is:

`ImageEvidencePackage`

This package is produced by the Image Agent and contains structured information about the image and its available rights evidence.

The package may include:

- Image identity.
- Source information.
- Creator information.
- License information.
- Permission claims.
- Evidence records and references.
- Evidence integrity information.
- Preliminary verification assessment.

The package is validated using strict contract rules.

Unexpected fields are rejected rather than silently accepted.

The Copyright Agent does not treat the presence of a field as proof that its contents are true.

## 1.5. Assessment Output

The primary output is:

`CopyrightAssessment`

The assessment contains structured information about:

- Assessment identity.
- Image or candidate identity.
- Assessment decision.
- Risk level.
- Individual assessment checks.
- Findings.
- Human review requirement.
- Publication safety status.
- Agent and policy version information.

The output is designed to be traceable and suitable for downstream review.

## 1.6. Decision Model

The Copyright Agent supports the following decisions:

| Decision | Meaning |
|---|---|
| `ACCEPT` | The defined assessment checks did not identify a blocking issue under the current policy |
| `REVIEW` | Human review or additional evidence assessment is required |
| `REJECT` | The assessment identified conditions that prevent proceeding under the current policy |

These decisions represent the result of the implemented assessment policy.

**ACCEPT does not mean legal approval or permission to publish.**

The assessment always preserves the following safety constraints:

- `review_required = True`
- `publication_allowed = False`

Therefore, the Copyright Agent cannot authorize publication.

## 1.7. Risk Levels

The assessment supports four risk levels:

| Risk Level | Description |
|---|---|
| `LOW` | Limited issues identified within the assessed evidence |
| `MEDIUM` | Some uncertainty or evidence limitations exist |
| `HIGH` | Significant evidence or consistency concerns exist |
| `CRITICAL` | Severe evidence or rights-related concerns exist |

Risk levels summarize the assessment findings. They do not represent a legal risk guarantee.

## 1.8. Assessment Checks

The deterministic assessment engine evaluates multiple aspects of the evidence package.

These include:

- Evidence integrity.
- Evidence category coverage.
- Evidence collection status.
- Source consistency.
- Creator information consistency.
- License compatibility.
- Permission claim consistency.
- Attribution information.
- Preliminary verification information.

Each check produces a structured status.

Supported check statuses include:

- `PASS`
- `FAIL`
- `UNKNOWN`
- `CONFLICT`
- `NOT_APPLICABLE`

The engine uses available evidence and explicit rules. It does not infer missing facts as positive evidence.

## 1.9. Deterministic Assessment Engine

The primary assessment engine is:

`apps/catalog/services/copyright_assessment_engine.py`

The engine evaluates the supplied package using deterministic rules.

Its responsibilities include:

1. Inspecting package integrity information.
2. Evaluating available evidence categories.
3. Checking evidence collection and usability.
4. Comparing source information.
5. Comparing creator information.
6. Evaluating license compatibility.
7. Checking permission consistency.
8. Evaluating attribution information.
9. Reviewing preliminary verification results.
10. Producing structured checks and findings.

The engine does not collect evidence or modify the original evidence records.

### Important distinction

License compatibility evaluation is not the same as proving that a license claim is authentic or legally applicable.

Likewise, a creator name or permission statement in a source record is not automatically proof of ownership or authorization.

## 1.10. Assessment Service

The assessment service is:

`apps/catalog/services/copyright_assessment_service.py`

It coordinates assessment execution and persistence.

Its responsibilities include:

- Receiving the evidence package.
- Validating the package against the relevant candidate and verification context.
- Checking consistency with the latest verification snapshot.
- Checking evidence identifiers and associated metadata.
- Checking evidence hashes and integrity information.
- Executing the deterministic assessment engine.
- Validating the resulting assessment.
- Enforcing review and publication safety constraints.
- Persisting the assessment record.

The service does not independently collect external evidence or make legal decisions.

## 1.11. Copyright Agent Coordinator

The agent implementation is:

`apps/catalog/services/copyright_agent.py`

The Copyright Agent coordinates the assessment engine and assessment service.

It can consume an evidence package produced by the Image Agent and return the resulting assessment information.

The agent acts as an assessment coordinator, not as a workflow orchestrator.

It does not route work to other agents, initiate retries, or manage workflow state.

## 1.12. Assessment Persistence

Copyright assessments are persisted as structured records.

The persisted assessment provides a historical record of the evaluation performed against a particular evidence package and verification context.

This supports:

- Assessment traceability.
- Historical review.
- Comparison of assessment results.
- Auditing of assessment decisions.
- Future integration with broader workflow observability.

The assessment record does not replace the underlying evidence records.

## 1.13. Human Review and Publication Safety

Human review is mandatory.

The Copyright Agent always produces assessments with:

`review_required = True`

It also enforces:

`publication_allowed = False`

This is an intentional safety boundary.

Even when the assessment decision is `ACCEPT`, publication is not authorized by the Copyright Agent.

The separate human copyright review process remains responsible for manual approval decisions.

The current human review service is separate and does not yet directly consume `CopyrightAssessment` as its assessment input.

## 1.14. Error Handling

The assessment process must handle:

- Invalid evidence packages.
- Missing candidate records.
- Missing verification records.
- Stale evidence snapshots.
- Evidence identifier mismatches.
- Evidence hash mismatches.
- Missing evidence categories.
- Conflicting creator or source information.
- Inconsistent license information.
- Invalid assessment output.
- Persistence failures.

Invalid or incomplete assessment inputs must not be silently converted into successful assessments.

## 1.15. Testing

The Copyright Agent and its supporting components should be tested for:

- Input contract validation.
- Evidence integrity checks.
- Evidence category evaluation.
- Source consistency checks.
- Creator consistency checks.
- License compatibility evaluation.
- Permission consistency checks.
- Attribution evaluation.
- Preliminary verification assessment.
- Decision and risk-level generation.
- Review requirement enforcement.
- Publication prohibition enforcement.
- Assessment persistence.
- Image Agent integration.
- Invalid and conflicting evidence scenarios.

Tests should verify deterministic behavior for equivalent inputs.

## 1.16. Limitations

Current limitations include:

- The assessment depends on evidence supplied by the Image Agent.
- Deterministic checks cannot establish legal ownership.
- Metadata and source statements may be inaccurate.
- License compatibility does not prove the authenticity of a license claim.
- The assessment does not replace legal advice.
- Human review is mandatory.
- The human review service is not yet directly integrated with `CopyrightAssessment`.
- Publication authorization is intentionally outside the agent's capabilities.

## 1.17. Future Improvements

Potential improvements include:

- Direct integration between `CopyrightAssessment` and the human review service.
- More comprehensive evidence consistency checks.
- Improved license and permission evidence models.
- Stronger source history validation.
- More detailed assessment explanations.
- Structured feedback from the Quality Agent.
- Orchestrator-managed review and reassessment workflows.
- Better audit and observability support.

Future improvements must preserve the separation between technical evidence assessment, human approval, and publication authorization.

---

# 2. Türkçe Dokümantasyon

## 2.1. Amaç

Copyright Agent, Image Agent tarafından sağlanan görsel haklarıyla ilişkili kanıtları değerlendirir.

Doğrulanmış bir `ImageEvidencePackage` alır, deterministik değerlendirme kontrollerini gerçekleştirir ve yapılandırılmış bir `CopyrightAssessment` üretir.

Temel amacı, görsel insan incelemesine geçmeden önce kanıt eksikliklerini, tutarsızlıkları, bütünlük sorunlarını ve olası hak risklerini belirlemektir.

Copyright Agent bir kanıt değerlendirme bileşenidir. Hukuki danışmanlık sağlamaz, yasal sahipliği kanıtlamaz ve yayın izni vermez.

## 2.2. Sorumluluklar

Copyright Agent aşağıdaki sorumluluklara sahiptir:

- Image Agent tarafından oluşturulan `ImageEvidencePackage` nesnesini tüketmek.
- Sunulan kanıt paketini doğrulamak.
- Kanıt bütünlüğünü ve tutarlılığını kontrol etmek.
- Kanıt kategorilerinin kapsamını değerlendirmek.
- Kaynak ve yaratıcı bilgilerinin tutarlılığını kontrol etmek.
- Lisans uyumluluğunu değerlendirmek.
- İzin iddialarının tutarlılığını kontrol etmek.
- Atıf bilgilerini değerlendirmek.
- Ön doğrulama bilgilerini incelemek.
- Eksik, çelişkili veya yetersiz kanıtları belirlemek.
- Yapılandırılmış bulgular ve değerlendirme kontrolleri üretmek.
- Değerlendirme kararını ve risk seviyesini belirlemek.
- Değerlendirme servisi aracılığıyla sonucu kaydetmek.
- Yayın öncesinde insan incelemesini zorunlu tutmak.

## 2.3. Sorumluluk Alanı Dışında Kalanlar

Copyright Agent:

- Görsel keşfetmez veya indirmez.
- Harici kanıtları bağımsız olarak toplamaz.
- Image Agent'ın hak doğrulama sürecini tekrar etmez.
- Sağlayıcı metadata bilgisini kesin sahiplik kanıtı olarak kabul etmez.
- Yaratıcı veya lisans iddialarının doğruluğunu bağımsız olarak kanıtlamaz.
- Hukuki danışmanlık veya hukuki sertifikasyon sağlamaz.
- Nihai insan telif onayı kararını vermez.
- Görsel yayınlama yetkisi vermez.
- Görselleri otomatik olarak yayına onaylamaz.
- Tüm agent iş akışını koordine etmez.

Görsel keşfi ve kanıt toplama Image Agent'ın sorumluluğundadır. Nihai insan incelemesi ayrı bir süreç olarak devam eder.

## 2.4. Girdi Sözleşmesi

Temel girdi:

`ImageEvidencePackage`

Bu paket Image Agent tarafından oluşturulur ve görsele ve mevcut hak kanıtlarına ilişkin yapılandırılmış bilgiler içerir.

Paket aşağıdaki bilgileri içerebilir:

- Görsel kimliği.
- Kaynak bilgileri.
- Yaratıcı bilgileri.
- Lisans bilgileri.
- İzin iddiaları.
- Kanıt kayıtları ve referansları.
- Kanıt bütünlüğü bilgileri.
- Ön doğrulama değerlendirmesi.

Paket katı sözleşme kurallarıyla doğrulanır.

Beklenmeyen alanlar sessizce kabul edilmek yerine reddedilir.

Copyright Agent, bir alanın mevcut olmasını o alanın içeriğinin doğru olduğuna dair kanıt olarak kabul etmez.

## 2.5. Değerlendirme Çıktısı

Temel çıktı:

`CopyrightAssessment`

Değerlendirme aşağıdaki yapılandırılmış bilgileri içerir:

- Değerlendirme kimliği.
- Görsel veya aday kimliği.
- Değerlendirme kararı.
- Risk seviyesi.
- Bireysel değerlendirme kontrolleri.
- Bulgular.
- İnsan incelemesi gereksinimi.
- Yayın güvenliği durumu.
- Agent ve politika sürüm bilgileri.

Çıktı izlenebilir ve sonraki inceleme süreçlerinde kullanılabilir şekilde tasarlanmıştır.

## 2.6. Karar Modeli

Copyright Agent aşağıdaki kararları destekler:

| Karar | Anlamı |
|---|---|
| `ACCEPT` | Mevcut politika kapsamında tanımlı kontroller engelleyici bir sorun tespit etmemiştir |
| `REVIEW` | İnsan incelemesi veya ek kanıt değerlendirmesi gereklidir |
| `REJECT` | Mevcut politika kapsamında ilerlemeyi engelleyen koşullar tespit edilmiştir |

Bu kararlar uygulanan değerlendirme politikasının sonucunu temsil eder.

**ACCEPT, hukuki onay veya yayın izni anlamına gelmez.**

Değerlendirme her zaman aşağıdaki güvenlik koşullarını korur:

- `review_required = True`
- `publication_allowed = False`

Dolayısıyla Copyright Agent yayın izni veremez.

## 2.7. Risk Seviyeleri

Değerlendirme dört risk seviyesini destekler:

| Risk Seviyesi | Açıklama |
|---|---|
| `LOW` | Değerlendirilen kanıtlarda sınırlı sorunlar tespit edilmiştir |
| `MEDIUM` | Bazı belirsizlikler veya kanıt sınırlamaları vardır |
| `HIGH` | Önemli kanıt veya tutarlılık sorunları bulunmaktadır |
| `CRITICAL` | Ciddi kanıt veya haklarla ilişkili sorunlar bulunmaktadır |

Risk seviyeleri değerlendirme bulgularını özetler. Hukuki risk garantisi anlamına gelmez.

## 2.8. Değerlendirme Kontrolleri

Deterministik değerlendirme motoru, kanıt paketinin farklı yönlerini kontrol eder.

Bunlar şunları içerir:

- Kanıt bütünlüğü.
- Kanıt kategorilerinin kapsamı.
- Kanıt toplama durumu.
- Kaynak tutarlılığı.
- Yaratıcı bilgilerinin tutarlılığı.
- Lisans uyumluluğu.
- İzin iddialarının tutarlılığı.
- Atıf bilgileri.
- Ön doğrulama bilgileri.

Her kontrol yapılandırılmış bir durum üretir.

Desteklenen kontrol durumları:

- `PASS`
- `FAIL`
- `UNKNOWN`
- `CONFLICT`
- `NOT_APPLICABLE`

Motor mevcut kanıtları ve açık kuralları kullanır. Eksik bilgileri olumlu kanıt olarak yorumlamaz.

## 2.9. Deterministik Değerlendirme Motoru

Temel değerlendirme motoru:

`apps/catalog/services/copyright_assessment_engine.py`

Motor, sunulan paketi deterministik kurallarla değerlendirir.

Sorumlulukları:

1. Paket bütünlüğü bilgilerini incelemek.
2. Mevcut kanıt kategorilerini değerlendirmek.
3. Kanıtların toplama ve kullanılabilirlik durumunu kontrol etmek.
4. Kaynak bilgilerini karşılaştırmak.
5. Yaratıcı bilgilerini karşılaştırmak.
6. Lisans uyumluluğunu değerlendirmek.
7. İzin tutarlılığını kontrol etmek.
8. Atıf bilgilerini değerlendirmek.
9. Ön doğrulama sonuçlarını incelemek.
10. Yapılandırılmış kontroller ve bulgular üretmek.

Motor kanıt toplamaz ve orijinal kanıt kayıtlarını değiştirmez.

### Önemli ayrım

Lisans uyumluluğunun değerlendirilmesi, lisans iddiasının gerçek veya hukuken geçerli olduğunu kanıtlamakla aynı şey değildir.

Benzer şekilde kaynak kaydındaki bir yaratıcı adı veya izin beyanı, otomatik olarak sahiplik ya da yetkilendirme kanıtı değildir.

## 2.10. Değerlendirme Servisi

Değerlendirme servisi:

`apps/catalog/services/copyright_assessment_service.py`

Bu servis değerlendirme işlemini ve veritabanına kaydetme sürecini koordine eder.

Sorumlulukları:

- Kanıt paketini almak.
- Paketi ilgili aday ve doğrulama bağlamına göre doğrulamak.
- En son doğrulama snapshot'ı ile tutarlılığı kontrol etmek.
- Kanıt kimliklerini ve ilişkili metadata bilgilerini kontrol etmek.
- Kanıt hash değerlerini ve bütünlük bilgilerini kontrol etmek.
- Deterministik değerlendirme motorunu çalıştırmak.
- Ortaya çıkan değerlendirmeyi doğrulamak.
- İnceleme ve yayın güvenliği koşullarını uygulamak.
- Değerlendirme kaydını veritabanına kaydetmek.

Servis bağımsız olarak harici kanıt toplamaz ve hukuki karar vermez.

## 2.11. Copyright Agent Koordinatörü

Agent uygulaması:

`apps/catalog/services/copyright_agent.py`

Copyright Agent, değerlendirme motorunu ve değerlendirme servisini koordine eder.

Image Agent tarafından üretilen kanıt paketini tüketebilir ve değerlendirme sonucunu döndürebilir.

Agent bir değerlendirme koordinatörüdür; iş akışı orkestratörü değildir.

Diğer agent'lara görev yönlendirmez, yeniden deneme başlatmaz ve workflow durumunu yönetmez.

## 2.12. Değerlendirme Kayıtları

Copyright değerlendirmeleri yapılandırılmış kayıtlar olarak saklanır.

Kaydedilen değerlendirme, belirli bir kanıt paketi ve doğrulama bağlamı için gerçekleştirilen değerlendirmenin geçmiş kaydını sağlar.

Bu yapı aşağıdakileri destekler:

- Değerlendirme izlenebilirliği.
- Geçmiş incelemeleri.
- Değerlendirme sonuçlarının karşılaştırılması.
- Değerlendirme kararlarının denetlenmesi.
- Gelecekte daha geniş workflow gözlemlenebilirliği entegrasyonu.

Değerlendirme kaydı, temel kanıt kayıtlarının yerini almaz.

## 2.13. İnsan İncelemesi ve Yayın Güvenliği

İnsan incelemesi zorunludur.

Copyright Agent her zaman aşağıdaki değerle değerlendirme üretir:

`review_required = True`

Ayrıca aşağıdaki koşulu uygular:

`publication_allowed = False`

Bu, bilinçli olarak belirlenmiş bir güvenlik sınırıdır.

Değerlendirme kararı `ACCEPT` olsa bile Copyright Agent yayın izni vermez.

Ayrı insan telif inceleme süreci, manuel onay kararlarından sorumlu olmaya devam eder.

Mevcut insan inceleme servisi ayrıdır ve henüz değerlendirme girdisi olarak doğrudan `CopyrightAssessment` kullanmamaktadır.

## 2.14. Hata Yönetimi

Değerlendirme sürecinde aşağıdaki durumlar ele alınmalıdır:

- Geçersiz kanıt paketleri.
- Eksik aday kayıtları.
- Eksik doğrulama kayıtları.
- Güncelliğini yitirmiş kanıt snapshot'ları.
- Kanıt kimliği uyuşmazlıkları.
- Kanıt hash uyuşmazlıkları.
- Eksik kanıt kategorileri.
- Çelişen yaratıcı veya kaynak bilgileri.
- Tutarsız lisans bilgileri.
- Geçersiz değerlendirme çıktısı.
- Veritabanına kayıt hataları.

Geçersiz veya eksik değerlendirme girdileri sessizce başarılı değerlendirmeye dönüştürülmemelidir.

## 2.15. Testler

Copyright Agent ve destekleyici bileşenleri aşağıdaki konularda test edilmelidir:

- Girdi sözleşmesi doğrulaması.
- Kanıt bütünlüğü kontrolleri.
- Kanıt kategorilerinin değerlendirilmesi.
- Kaynak tutarlılığı kontrolleri.
- Yaratıcı tutarlılığı kontrolleri.
- Lisans uyumluluğu değerlendirmesi.
- İzin tutarlılığı kontrolleri.
- Atıf değerlendirmesi.
- Ön doğrulama değerlendirmesi.
- Karar ve risk seviyesi üretimi.
- İnceleme zorunluluğunun uygulanması.
- Yayın yasağının uygulanması.
- Değerlendirme kaydı oluşturulması.
- Image Agent entegrasyonu.
- Geçersiz ve çelişkili kanıt senaryoları.

Testler, eşdeğer girdiler için deterministik davranışı doğrulamalıdır.

## 2.16. Mevcut Sınırlamalar

Mevcut sınırlamalar şunlardır:

- Değerlendirme, Image Agent tarafından sağlanan kanıtlara bağlıdır.
- Deterministik kontroller yasal sahipliği kanıtlayamaz.
- Metadata ve kaynak beyanları hatalı olabilir.
- Lisans uyumluluğu, lisans iddiasının gerçekliğini kanıtlamaz.
- Değerlendirme hukuki danışmanlığın yerini almaz.
- İnsan incelemesi zorunludur.
- İnsan inceleme servisi henüz `CopyrightAssessment` ile doğrudan entegre değildir.
- Yayın yetkilendirmesi bilinçli olarak agent'ın kapsamı dışındadır.

## 2.17. Gelecekteki Geliştirmeler

Olası geliştirmeler:

- `CopyrightAssessment` ile insan inceleme servisi arasında doğrudan entegrasyon.
- Daha kapsamlı kanıt tutarlılığı kontrolleri.
- Geliştirilmiş lisans ve izin kanıtı modelleri.
- Daha güçlü kaynak geçmişi doğrulaması.
- Daha ayrıntılı değerlendirme açıklamaları.
- Quality Agent üzerinden yapılandırılmış geri bildirim.
- Daha kapsamlı assessment evidence izlenebilirliği ve denetim raporlaması.
- Daha iyi denetim ve gözlemlenebilirlik desteği.

Gelecekteki geliştirmeler teknik kanıt değerlendirmesi, insan onayı ve yayın yetkilendirmesi arasındaki ayrımı korumalıdır.

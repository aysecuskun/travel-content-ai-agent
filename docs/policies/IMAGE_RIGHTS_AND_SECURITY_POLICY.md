
# Image Rights and Security Policy

**Document Version:** 1.0.0  
**Policy Reference:** 1.2.0  
**Project:** Travel Content AI Agent  
**Scope:** Image Discovery, Evidence Collection, Rights Verification and Copyright Review

---

# PART 1 — ENGLISH

## 1. Purpose

This document defines the security principles, evidence requirements, and conservative decision-making rules applied to image discovery and copyright-related processing in the Travel Content AI Agent project.

The objective is to reduce the risk of using images without sufficient rights information and to maintain traceable records of the information used during image assessment.

The policy covers:

- Image discovery.
- Image candidate persistence.
- Source and provider metadata collection.
- Image-rights evidence collection.
- Evidence integrity verification.
- Preliminary rights verification.
- Copyright assessment handoff.
- Human review requirements.
- Secure image downloading and storage.

This policy describes technical controls. It does not provide legal advice or guarantee that an image can legally be used.

## 2. Core Principles

The image-rights pipeline follows these principles:

### 2.1 Evidence Before Decisions

Image usage decisions must be based on collected and traceable evidence.

A provider's search result or metadata response must not automatically be considered proof of usage permission.

### 2.2 Conservative Decision-Making

Missing, conflicting, incomplete, or unverifiable information must not be interpreted as permission.

The system must avoid approving an image merely because no explicit restriction was found.

### 2.3 Evidence Integrity

Collected evidence must be protected against undetected modification.

Cryptographic hashes are used to support integrity verification.

### 2.4 Separation of Responsibilities

Image discovery, rights verification, copyright risk assessment, and human review are separate responsibilities.

No single technical component should silently assume all of these responsibilities.

### 2.5 Human Oversight

Automated technical checks do not replace required human review.

The system must preserve human oversight for copyright-related decisions and publication authorization.

## 3. Image Rights Pipeline

The image-rights pipeline consists of several connected stages.

```mermaid
flowchart TD
    A[Image Discovery] --> B[Candidate Persistence]
    B --> C[Evidence Collection]
    C --> D[Evidence Integrity Verification]
    D --> E[Rights Verification]
    E --> F[Image Evidence Package]
    F --> G[Copyright Agent Assessment]
    G --> H[Human Review]
    H --> I[Publication Decision]
```

Each stage has a distinct responsibility.

- Image discovery identifies potential candidates.
- Candidate persistence stores candidate information.
- Evidence collection retrieves relevant source and rights information.
- Integrity verification checks collected evidence.
- Rights verification evaluates available evidence against configured rules.
- The Image Agent prepares an evidence package for the Copyright Agent.
- The Copyright Agent performs a structured technical risk assessment.
- Human review remains necessary for designated decisions.

The diagram describes the intended relationship between implemented components and the human review stage. It does not imply that publication authorization is automated.

## 4. Image Discovery and Candidate Sources

### 4.1 Supported Discovery Providers

The image discovery architecture supports provider-oriented search records.

The recorded provider categories include:

- Wikimedia.
- Pixabay.
- Flickr.
- Unsplash.
- Other.

Provider availability and implementation status may differ.

A provider being listed as a supported category does not mean that every provider has a fully implemented integration.

### 4.2 Discovery Is Not Permission

Finding an image through a search provider does not establish:

- Copyright ownership.
- License validity.
- Permission for commercial use.
- Permission for modification.
- Compliance with attribution requirements.
- Legal permission for publication.

Search results are candidate discovery inputs only.

### 4.3 Candidate Persistence

Discovered image candidates are stored for further processing.

Candidate records and their associated rights information must remain traceable.

Deleting or replacing candidate information must not silently invalidate the historical evidence and assessment records.

## 5. Evidence Collection

### 5.1 Evidence Categories

The system supports the following evidence categories:

| Evidence Type | Purpose |
|---|---|
| `provider_metadata` | Information returned by the image provider |
| `source_page` | Information collected from the original source page |
| `revision_history` | Historical changes associated with the source |
| `author_profile` | Information about the claimed creator |
| `original_publication` | Information about the original publication |
| `explicit_permission` | Records related to explicit permission |
| `license_terms` | License-related information |
| `other` | Other relevant evidence |

These categories identify the type of information collected. They do not independently establish the validity of a claim.

### 5.2 Evidence Collection Requirements

Evidence records should preserve:

- Evidence type.
- Source URL.
- Collection status.
- Collection timestamp.
- Collected content or metadata.
- Content hash.
- Relevant response metadata.
- Integrity verification information.

Failed evidence collection must remain distinguishable from successful collection.

A failed collection must not be treated as usable proof.

### 5.3 Evidence Limitations

Evidence may be:

- Incomplete.
- Outdated.
- Inconsistent with provider metadata.
- Unrelated to the actual image.
- Based on an unverified claim.
- Insufficient to establish usage permission.

The verifier must evaluate the available evidence without assuming that the existence of a record makes its claims trustworthy.

## 6. Evidence Integrity and SHA-256

### 6.1 Integrity Verification

The system uses SHA-256 hashes to support evidence integrity checks.

A cryptographic hash is calculated from evidence content and its associated envelope.

The purpose is to detect changes between the collected evidence and the information later used during verification.

### 6.2 Integrity Requirements

Evidence used during verification must satisfy the applicable integrity requirements.

The system distinguishes between:

- Successfully collected evidence.
- Failed collection records.
- Evidence with valid integrity.
- Evidence with invalid integrity.
- Evidence that is usable for verification.

Failed collection records must not be treated as usable evidence.

### 6.3 What a Hash Does Not Prove

A matching SHA-256 hash does not prove:

- The identity of the original creator.
- The truthfulness of the source.
- Copyright ownership.
- License validity.
- Permission to use the image.
- Legal compliance.

Hash verification supports data integrity only.

## 7. Source Collection Security

The Wikimedia source collector applies restrictive collection controls.

The current implementation includes:

| Control | Current Configuration |
|---|---|
| Accepted source URL | Wikimedia Commons file-page URLs |
| Connection timeout | 15 seconds |
| Maximum response size | 1 MB |
| Redirect handling | Redirects are not followed |
| Stored information | Response content and permitted response headers |

These controls reduce the risk of unrestricted external requests and oversized responses.

Collected source information must still be evaluated. A successful HTTP response is not proof of copyright permission.

Provider-specific collection rules may change as integrations evolve.

## 8. Image Download Security

The current image downloader applies restrictions to downloaded image files.

| Control | Current Configuration |
|---|---|
| Allowed download host | `upload.wikimedia.org` |
| Maximum file size | 15 MB |
| Accepted formats | JPEG, PNG, WEBP |
| Maximum image dimensions | 40 million pixels |

The downloader must validate the source location and downloaded file before accepting the image.

File extensions alone must not be treated as proof of the actual file format.

These restrictions are implementation controls and may be revised through tested code changes.

## 9. Rights Verification

### 9.1 Verification Purpose

Rights verification evaluates the collected information against configured technical rules.

The verifier considers available information such as:

- License information.
- Creator information.
- Source information.
- Evidence categories.
- Evidence collection status.
- Evidence integrity.
- Conflicting claims.
- Missing or incomplete information.
- Usage restrictions.

### 9.2 Conservative Outcomes

The verification process uses structured decisions.

The decision must reflect the quality and consistency of the available evidence.

Important principles:

- Missing information must not be interpreted as permission.
- Conflicting claims must be identified.
- Unusable evidence must not support a positive decision.
- Provider metadata alone must not be treated as definitive proof.
- A technical verification result must not be described as legal approval.

### 9.3 Automatic ACCEPT Restriction

**Automatic ACCEPT is intentionally disabled in the current rights-verification approach.**

Even when available evidence appears consistent, the system must not treat the technical result as independent legal authorization.

The absence of a detected problem does not prove that usage is permitted.

### 9.4 Verification History

Verification results must remain traceable to the evidence snapshot used during evaluation.

When relevant rights metadata or evidence changes, an earlier verification result may become stale.

The system must not silently reuse an outdated verification result as if it represented the latest evidence state.

## 10. Image Agent and Copyright Agent Responsibilities

### 10.1 Image Agent

The Image Agent coordinates:

- Image discovery.
- Candidate persistence.
- Rights evidence collection.
- Rights verification.
- Evidence package preparation.

It uses specialized services for their respective operations.

The Image Agent does not independently grant legal permission.

### 10.2 Copyright Agent

The Copyright Agent consumes the structured ImageEvidencePackage produced by the Image Agent.

It performs a technical assessment of copyright-related risks and evidence consistency.

The assessment may consider:

- Evidence integrity.
- Evidence completeness.
- License compatibility.
- Creator information.
- Attribution requirements.
- Permission claims.
- Conflicting information.

The Copyright Agent does not independently establish copyright ownership or provide a legal opinion.

### 10.3 Agent Handoff

The handoff uses a structured contract with strict validation.

The contract is designed to prevent unexpected fields and ambiguous data exchange.

The preliminary assessment decisions are:

- `ACCEPT`
- `REVIEW`
- `REJECT`

These are technical assessment outcomes, not legal judgments.

The handoff must not be interpreted as publication authorization.

## 11. Human Review and Publication Authorization

Human review remains a required governance mechanism.

The system must distinguish between:

- Technical evidence verification.
- Copyright risk assessment.
- Human copyright review.
- Publication authorization.

A technical assessment must not automatically trigger publication.

Human reviewers may need to examine:

- Original source pages.
- Creator identity.
- License terms.
- Attribution requirements.
- Permission documentation.
- Conflicting or incomplete evidence.

The exact approval workflow must be implemented and verified separately.

## 12. Data Integrity and Historical Records

The system should preserve historical assessment information.

Relevant records include:

- Image candidates.
- Collected rights evidence.
- Evidence hashes.
- Verification results.
- Evidence snapshots.
- Copyright assessments.
- Human review records.

Changes to evidence must be traceable.

A new assessment should not silently overwrite the historical result of an earlier assessment.

Historical records support auditing, debugging, and reproducibility.

## 13. Testing Requirements

The image-rights pipeline requires automated tests for:

### Evidence Collection

- Valid source URLs.
- Invalid source URLs.
- Timeout handling.
- Oversized responses.
- Redirect behavior.
- Collection failures.

### Evidence Integrity

- Correct hash calculation.
- Modified evidence detection.
- Invalid integrity handling.
- Failed collection handling.
- Usability checks.

### Rights Verification

- Missing license information.
- Inconsistent creator information.
- Conflicting evidence.
- Incomplete evidence categories.
- Prohibited usage claims.
- Stale verification snapshots.
- Conservative decision behavior.
- Automatic ACCEPT restriction.

### Download Security

- Allowed and disallowed hosts.
- Maximum file size.
- Supported file formats.
- Image dimension limits.
- Invalid image content.

### Agent Integration

- Image Agent evidence package generation.
- Strict contract validation.
- Copyright Agent handoff.
- Assessment persistence.
- Human review separation.

Tests should verify both expected successful behavior and failure scenarios.

## 14. Limitations

The current technical controls cannot independently guarantee:

- Legal copyright ownership.
- The authenticity of every creator claim.
- The legal validity of every license statement.
- The absence of third-party rights.
- Permission for every intended use.
- Compliance with all jurisdiction-specific requirements.

Automated verification reduces uncertainty but does not eliminate legal risk.

The system must communicate these limitations clearly.

## 15. Policy Maintenance

This policy must be reviewed whenever significant changes occur to:

- Image discovery providers.
- Evidence collection services.
- Download restrictions.
- Evidence integrity mechanisms.
- Rights verification rules.
- Copyright Agent contracts.
- Human review procedures.

Policy changes must be reflected in implementation, tests, and documentation.

## 16. Current Implementation Status

The project includes implemented image discovery and rights-evidence processing components.

The current architecture includes:

- Image candidate persistence.
- Wikimedia evidence collection.
- Evidence integrity records and SHA-256 checks.
- Rights verification.
- Evidence package generation.
- Copyright Agent assessment.
- Human review mechanisms.

Automatic ACCEPT remains disabled.

Technical assessment results must not be represented as legal approval or publication authorization.

---

# PART 2 — TÜRKÇE

## 1. Amaç

Bu doküman, Travel Content AI Agent projesindeki görsel keşfi ve telif hakkıyla ilişkili işlemlerde uygulanan güvenlik ilkelerini, kanıt gereksinimlerini ve temkinli karar verme kurallarını tanımlar.

Amaç, yeterli hak bilgisi bulunmayan görsellerin kullanılma riskini azaltmak ve görsel değerlendirmesi sırasında kullanılan bilgilerin izlenebilir kayıtlarını korumaktır.

Politikanın kapsamı:

- Görsel keşfi.
- Görsel adaylarının kaydedilmesi.
- Kaynak ve sağlayıcı metaverilerinin toplanması.
- Görsel haklarına ilişkin kanıtların toplanması.
- Kanıt bütünlüğünün doğrulanması.
- Ön hak doğrulaması.
- Copyright Agent aktarımı.
- İnsan incelemesi gereksinimleri.
- Güvenli görsel indirme ve saklama.

Bu politika teknik kontrolleri tanımlar. Hukuki danışmanlık sağlamaz ve bir görselin hukuken kullanılabileceğini garanti etmez.

## 2. Temel İlkeler

Görsel hakları süreci aşağıdaki ilkeleri izler:

### 2.1 Karardan Önce Kanıt

Görsel kullanımına ilişkin kararlar toplanmış ve kaynağı izlenebilir kanıtlara dayanmalıdır.

Bir sağlayıcının arama sonucu veya metadata yanıtı otomatik olarak kullanım izninin kanıtı kabul edilmemelidir.

### 2.2 Temkinli Karar Verme

Eksik, çelişkili, yetersiz veya doğrulanamayan bilgiler izin olarak yorumlanmamalıdır.

Sistem, açık bir kısıtlama bulunmamasını görseli onaylamak için yeterli kabul etmemelidir.

### 2.3 Kanıt Bütünlüğü

Toplanan kanıtlar, fark edilmeden değiştirilmeye karşı korunmalıdır.

Bütünlük doğrulamasını desteklemek amacıyla kriptografik hash değerleri kullanılır.

### 2.4 Sorumlulukların Ayrılması

Görsel keşfi, hak doğrulama, telif hakkı risk değerlendirmesi ve insan incelemesi birbirinden ayrı sorumluluklardır.

Tek bir teknik bileşen bu sorumlulukların tamamını sessizce üstlenmemelidir.

### 2.5 İnsan Denetimi

Otomatik teknik kontroller, gerekli insan incelemesinin yerini almaz.

Sistem, telif hakkıyla ilgili kararlar ve yayınlama yetkilendirmesi için insan denetimini korumalıdır.

## 3. Görsel Hakları İş Akışı

Görsel hakları süreci birbiriyle ilişkili aşamalardan oluşur.

```mermaid
flowchart TD
    A[Görsel Keşfi] --> B[Adayın Kaydedilmesi]
    B --> C[Kanıt Toplama]
    C --> D[Kanıt Bütünlüğü Doğrulaması]
    D --> E[Hak Doğrulama]
    E --> F[Image Evidence Package]
    F --> G[Copyright Agent Değerlendirmesi]
    G --> H[İnsan İncelemesi]
    H --> I[Yayınlama Kararı]
```

Her aşamanın farklı bir sorumluluğu vardır.

- Görsel keşfi potansiyel adayları belirler.
- Aday kaydı görsele ilişkin bilgileri saklar.
- Kanıt toplama, ilgili kaynak ve hak bilgilerini elde eder.
- Bütünlük doğrulama, toplanan kanıtları kontrol eder.
- Hak doğrulama, mevcut kanıtları yapılandırılmış kurallara göre değerlendirir.
- Image Agent, Copyright Agent için kanıt paketi hazırlar.
- Copyright Agent, yapılandırılmış teknik risk değerlendirmesi gerçekleştirir.
- Belirlenmiş kararlar için insan incelemesi gerekliliği devam eder.

Şema, geliştirilmiş bileşenlerle insan incelemesi aşaması arasındaki hedeflenen ilişkiyi gösterir. Yayınlama yetkisinin otomatik verildiği anlamına gelmez.

## 4. Görsel Keşfi ve Aday Kaynakları

### 4.1 Desteklenen Keşif Sağlayıcıları

Görsel keşif mimarisi, sağlayıcı odaklı arama kayıtlarını destekler.

Kaydedilen sağlayıcı kategorileri:

- Wikimedia.
- Pixabay.
- Flickr.
- Unsplash.
- Other.

Sağlayıcıların kullanılabilirliği ve uygulama durumları farklı olabilir.

Bir sağlayıcının desteklenen kategoriler arasında listelenmesi, o sağlayıcı için tüm entegrasyonların eksiksiz geliştirildiği anlamına gelmez.

### 4.2 Keşif, Kullanım İzni Değildir

Bir görselin arama sağlayıcısı üzerinden bulunması aşağıdakileri kanıtlamaz:

- Telif hakkı sahipliği.
- Lisansın geçerliliği.
- Ticari kullanım izni.
- Değişiklik yapma izni.
- Atıf gereksinimlerine uygunluk.
- Yayınlama için hukuki izin.

Arama sonuçları yalnızca aday keşfi girdileridir.

### 4.3 Adayların Kaydedilmesi

Keşfedilen görsel adayları sonraki işlemler için saklanır.

Aday kayıtları ve bunlarla ilişkili hak bilgileri izlenebilir olmalıdır.

Aday bilgilerinin silinmesi veya değiştirilmesi, geçmiş kanıt ve değerlendirme kayıtlarını sessizce geçersiz kılmamalıdır.

## 5. Kanıt Toplama

### 5.1 Kanıt Kategorileri

Sistem aşağıdaki kanıt kategorilerini destekler:

| Evidence Type | Amaç |
|---|---|
| `provider_metadata` | Görsel sağlayıcısından dönen bilgiler |
| `source_page` | Orijinal kaynak sayfasından toplanan bilgiler |
| `revision_history` | Kaynakla ilişkili geçmiş değişiklikler |
| `author_profile` | İddia edilen içerik üreticisi hakkındaki bilgiler |
| `original_publication` | İlk yayınla ilişkili bilgiler |
| `explicit_permission` | Açık izne ilişkin kayıtlar |
| `license_terms` | Lisans koşullarıyla ilgili bilgiler |
| `other` | Diğer ilgili kanıtlar |

Bu kategoriler toplanan bilginin türünü tanımlar. Tek başlarına herhangi bir iddianın geçerliliğini kanıtlamazlar.

### 5.2 Kanıt Toplama Gereksinimleri

Kanıt kayıtları mümkün olduğunca aşağıdaki bilgileri korumalıdır:

- Kanıt türü.
- Kaynak URL'si.
- Toplama durumu.
- Toplama zamanı.
- Toplanan içerik veya metadata.
- İçerik hash değeri.
- İlgili yanıt metaverileri.
- Bütünlük doğrulama bilgileri.

Başarısız kanıt toplama işlemleri başarılı işlemlerden ayırt edilebilir olmalıdır.

Başarısız bir toplama işlemi kullanılabilir kanıt olarak değerlendirilmemelidir.

### 5.3 Kanıtların Sınırları

Kanıtlar aşağıdaki sorunlara sahip olabilir:

- Eksik olabilir.
- Güncelliğini yitirmiş olabilir.
- Sağlayıcı metadata bilgileriyle çelişebilir.
- Gerçek görselle ilişkili olmayabilir.
- Doğrulanmamış bir iddiaya dayanabilir.
- Kullanım iznini kanıtlamak için yetersiz olabilir.

Doğrulayıcı, bir kaydın mevcut olmasını içindeki iddiaların güvenilir olduğu varsayımıyla değerlendirmemelidir.

## 6. Kanıt Bütünlüğü ve SHA-256

### 6.1 Bütünlük Doğrulaması

Sistem, kanıt bütünlüğü kontrollerini desteklemek için SHA-256 hash değerlerini kullanır.

Kriptografik hash, kanıt içeriği ve ilişkili zarf bilgileri üzerinden hesaplanır.

Amaç, toplanan kanıt ile daha sonra doğrulamada kullanılan bilgi arasında değişiklik olup olmadığını tespit etmektir.

### 6.2 Bütünlük Gereksinimleri

Doğrulama sırasında kullanılan kanıtlar, geçerli bütünlük gereksinimlerini karşılamalıdır.

Sistem aşağıdaki durumları birbirinden ayırır:

- Başarıyla toplanmış kanıtlar.
- Başarısız toplama kayıtları.
- Bütünlüğü geçerli kanıtlar.
- Bütünlüğü geçersiz kanıtlar.
- Doğrulamada kullanılabilir kanıtlar.

Başarısız toplama kayıtları kullanılabilir kanıt olarak değerlendirilmemelidir.

### 6.3 Hash Değeri Neyi Kanıtlamaz?

Eşleşen bir SHA-256 hash değeri aşağıdakileri kanıtlamaz:

- Orijinal içerik üreticisinin kimliğini.
- Kaynağın doğruluğunu.
- Telif hakkı sahipliğini.
- Lisansın geçerliliğini.
- Görseli kullanma iznini.
- Hukuki uygunluğu.

Hash doğrulaması yalnızca veri bütünlüğünü destekler.

## 7. Kaynak Toplama Güvenliği

Wikimedia kaynak toplayıcısı kısıtlayıcı veri toplama kontrolleri uygular.

Mevcut uygulamadaki kontroller:

| Kontrol | Mevcut Yapılandırma |
|---|---|
| Kabul edilen kaynak URL'si | Wikimedia Commons dosya sayfası URL'leri |
| Bağlantı zaman aşımı | 15 saniye |
| Maksimum yanıt boyutu | 1 MB |
| Yönlendirme yönetimi | Yönlendirmeler takip edilmez |
| Saklanan bilgiler | Yanıt içeriği ve izin verilen yanıt başlıkları |

Bu kontroller, sınırsız harici istek ve aşırı boyutlu yanıt risklerini azaltır.

Toplanan kaynak bilgileri yine değerlendirilmelidir. Başarılı bir HTTP yanıtı, telif hakkı kullanım izninin kanıtı değildir.

Sağlayıcıya özgü toplama kuralları entegrasyonlar geliştikçe değişebilir.

## 8. Görsel İndirme Güvenliği

Mevcut görsel indirme bileşeni, indirilen dosyalara yönelik kısıtlamalar uygular.

| Kontrol | Mevcut Yapılandırma |
|---|---|
| İzin verilen indirme sunucusu | `upload.wikimedia.org` |
| Maksimum dosya boyutu | 15 MB |
| Kabul edilen formatlar | JPEG, PNG, WEBP |
| Maksimum görsel boyutu | 40 milyon piksel |

İndirici, görseli kabul etmeden önce kaynak konumunu ve indirilen dosyayı doğrulamalıdır.

Dosya uzantısı tek başına dosyanın gerçek formatının kanıtı olarak kabul edilmemelidir.

Bu kısıtlamalar mevcut uygulama kontrolleridir ve test edilmiş kod değişiklikleriyle güncellenebilir.

## 9. Hak Doğrulama

### 9.1 Doğrulamanın Amacı

Hak doğrulama, toplanan bilgileri yapılandırılmış teknik kurallara göre değerlendirir.

Doğrulayıcı aşağıdaki bilgileri dikkate alabilir:

- Lisans bilgileri.
- İçerik üreticisi bilgileri.
- Kaynak bilgileri.
- Kanıt kategorileri.
- Kanıt toplama durumu.
- Kanıt bütünlüğü.
- Çelişkili iddialar.
- Eksik veya tamamlanmamış bilgiler.
- Kullanım kısıtlamaları.

### 9.2 Temkinli Sonuçlar

Doğrulama süreci yapılandırılmış kararlar üretir.

Karar, mevcut kanıtların niteliğini ve tutarlılığını yansıtmalıdır.

Temel ilkeler:

- Eksik bilgi izin olarak yorumlanmamalıdır.
- Çelişkili iddialar tespit edilmelidir.
- Kullanılamayan kanıtlar olumlu kararı desteklememelidir.
- Sağlayıcı metadata bilgileri tek başına kesin kanıt olarak kabul edilmemelidir.
- Teknik doğrulama sonucu hukuki onay olarak tanımlanmamalıdır.

### 9.3 Otomatik ACCEPT Kısıtlaması

**Mevcut hak doğrulama yaklaşımında otomatik ACCEPT kararı bilinçli olarak devre dışı bırakılmıştır.**

Mevcut kanıtlar tutarlı görünse bile sistem teknik sonucu bağımsız hukuki yetkilendirme olarak değerlendirmemelidir.

Bir problemin tespit edilmemiş olması, kullanımın izinli olduğunu kanıtlamaz.

### 9.4 Doğrulama Geçmişi

Doğrulama sonuçları, değerlendirmede kullanılan kanıt anlık görüntüsüyle ilişkilendirilebilir olmalıdır.

İlgili hak metaverileri veya kanıtlar değiştiğinde önceki doğrulama sonucu güncelliğini yitirebilir.

Sistem, eski bir doğrulama sonucunu en güncel kanıt durumunu temsil ediyormuş gibi sessizce yeniden kullanmamalıdır.

## 10. Image Agent ve Copyright Agent Sorumlulukları

### 10.1 Image Agent

Image Agent aşağıdaki işlemleri koordine eder:

- Görsel keşfi.
- Adayların kaydedilmesi.
- Hak kanıtlarının toplanması.
- Hak doğrulama.
- Kanıt paketinin hazırlanması.

Her işlem için ilgili uzman servislerden yararlanır.

Image Agent bağımsız olarak hukuki kullanım izni vermez.

### 10.2 Copyright Agent

Copyright Agent, Image Agent tarafından oluşturulan yapılandırılmış ImageEvidencePackage nesnesini kullanır.

Telif hakkıyla ilişkili riskleri ve kanıt tutarlılığını teknik olarak değerlendirir.

Değerlendirmede aşağıdaki konular ele alınabilir:

- Kanıt bütünlüğü.
- Kanıtların yeterliliği.
- Lisans uyumluluğu.
- İçerik üreticisi bilgileri.
- Atıf gereksinimleri.
- İzin iddiaları.
- Çelişkili bilgiler.

Copyright Agent, telif hakkı sahipliğini bağımsız olarak kanıtlamaz ve hukuki görüş sunmaz.

### 10.3 Ajanlar Arası Veri Aktarımı

Ajanlar arası aktarım, katı doğrulama kurallarına sahip yapılandırılmış bir sözleşme kullanır.

Bu sözleşme beklenmeyen alanları ve belirsiz veri aktarımını önlemeyi amaçlar.

Ön değerlendirme kararları:

- `ACCEPT`
- `REVIEW`
- `REJECT`

Bunlar teknik değerlendirme sonuçlarıdır; hukuki kararlar değildir.

Ajanlar arası aktarım, yayınlama yetkilendirmesi olarak yorumlanmamalıdır.

## 11. İnsan İncelemesi ve Yayınlama Yetkisi

İnsan incelemesi, sistemin yönetişim mekanizmasının gerekli bir parçasıdır.

Sistem aşağıdaki aşamaları birbirinden ayırmalıdır:

- Teknik kanıt doğrulaması.
- Telif hakkı risk değerlendirmesi.
- İnsan tarafından telif hakkı incelemesi.
- Yayınlama yetkilendirmesi.

Teknik değerlendirme otomatik olarak yayınlamayı başlatmamalıdır.

İnsan incelemesinde aşağıdaki konuların kontrol edilmesi gerekebilir:

- Orijinal kaynak sayfaları.
- İçerik üreticisinin kimliği.
- Lisans koşulları.
- Atıf gereksinimleri.
- İzin belgeleri.
- Çelişkili veya eksik kanıtlar.

Kesin onay iş akışı ayrıca uygulanmalı ve test edilmelidir.

## 12. Veri Bütünlüğü ve Geçmiş Kayıtlar

Sistem geçmiş değerlendirme bilgilerini korumalıdır.

İlgili kayıtlar:

- ImageCandidate kayıtları.
- Toplanan hak kanıtları.
- Kanıt hash değerleri.
- Doğrulama sonuçları.
- Kanıt anlık görüntüleri.
- Copyright değerlendirmeleri.
- İnsan inceleme kayıtları.

Kanıtlarda yapılan değişiklikler izlenebilir olmalıdır.

Yeni bir değerlendirme, önceki değerlendirmenin geçmiş sonucunu sessizce silmemelidir.

Geçmiş kayıtlar denetim, hata ayıklama ve tekrar üretilebilirliği destekler.

## 13. Test Gereksinimleri

Görsel hakları süreci aşağıdaki alanlarda otomatik testlere ihtiyaç duyar.

### Kanıt Toplama

- Geçerli kaynak URL'leri.
- Geçersiz kaynak URL'leri.
- Zaman aşımı yönetimi.
- Aşırı büyük yanıtlar.
- Yönlendirme davranışı.
- Toplama hataları.

### Kanıt Bütünlüğü

- Doğru hash hesaplama.
- Değiştirilmiş kanıtın tespiti.
- Geçersiz bütünlük yönetimi.
- Başarısız toplama işlemlerinin yönetimi.
- Kullanılabilirlik kontrolleri.

### Hak Doğrulama

- Eksik lisans bilgileri.
- Tutarsız içerik üreticisi bilgileri.
- Çelişkili kanıtlar.
- Eksik kanıt kategorileri.
- Yasaklanmış kullanım iddiaları.
- Güncelliğini yitirmiş doğrulama anlık görüntüleri.
- Temkinli karar davranışı.
- Otomatik ACCEPT kısıtlaması.

### İndirme Güvenliği

- İzin verilen ve verilmeyen sunucular.
- Maksimum dosya boyutu.
- Desteklenen dosya formatları.
- Görsel boyut sınırları.
- Geçersiz görsel içeriği.

### Ajan Entegrasyonu

- Image Agent kanıt paketi oluşturma.
- Katı sözleşme doğrulaması.
- Copyright Agent veri aktarımı.
- Değerlendirme kaydı.
- İnsan incelemesinin ayrı tutulması.

Testler hem beklenen başarılı davranışları hem de hata senaryolarını doğrulamalıdır.

## 14. Kısıtlamalar

Mevcut teknik kontroller aşağıdakileri bağımsız olarak garanti edemez:

- Hukuki telif hakkı sahipliği.
- Her içerik üreticisi iddiasının gerçekliği.
- Her lisans beyanının hukuki geçerliliği.
- Üçüncü taraf haklarının bulunmadığı.
- Amaçlanan her kullanım için izin bulunduğu.
- Tüm ülke ve yargı bölgelerindeki hukuki gereksinimlere uygunluk.

Otomatik doğrulama belirsizliği azaltır ancak hukuki riski tamamen ortadan kaldırmaz.

Sistem bu sınırlamaları açıkça belirtmelidir.

## 15. Politikanın Güncellenmesi

Aşağıdaki alanlarda önemli değişiklikler olduğunda bu politika yeniden incelenmelidir:

- Görsel keşif sağlayıcıları.
- Kanıt toplama servisleri.
- İndirme kısıtlamaları.
- Kanıt bütünlüğü mekanizmaları.
- Hak doğrulama kuralları.
- Copyright Agent sözleşmeleri.
- İnsan inceleme süreçleri.

Politika değişiklikleri uygulamaya, testlere ve dokümantasyona yansıtılmalıdır.

## 16. Mevcut Geliştirme Durumu

Projede geliştirilmiş görsel keşfi ve hak kanıtı işleme bileşenleri bulunmaktadır.

Mevcut mimaride şunlar yer alır:

- Görsel adaylarının kaydedilmesi.
- Wikimedia kanıt toplama.
- Kanıt bütünlüğü kayıtları ve SHA-256 kontrolleri.
- Hak doğrulama.
- Kanıt paketi oluşturma.
- Copyright Agent değerlendirmesi.
- İnsan inceleme mekanizmaları.

Otomatik ACCEPT kararı devre dışıdır.

Teknik değerlendirme sonuçları hukuki onay veya yayınlama yetkisi olarak sunulmamalıdır.

---

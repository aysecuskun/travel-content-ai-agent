
# Image Agent

**Component:** Image Agent  
**Version:** 0.2.1  
**Status:** Implemented  
**Primary Service:** `apps/catalog/services/images/image_agent.py`  
**Initial Provider:** Wikimedia Commons

---

# 1. English Documentation

## 1.1. Purpose

The Image Agent is responsible for discovering image candidates, collecting image-related rights evidence, coordinating verification, and preparing structured evidence packages for the Copyright Agent.

It provides an evidence-oriented image acquisition pipeline.

The agent does not treat image availability, provider metadata, or an extracted license statement as sufficient proof of usage rights.

Its design prioritizes evidence provenance, integrity, conservative decisions, and downstream review.

## 1.2. Responsibilities

The Image Agent is responsible for:

- Coordinating image discovery through supported providers.
- Persisting discovered image candidates.
- Collecting image rights evidence.
- Recording evidence provenance and collection metadata.
- Supporting extraction of relevant metadata from source pages.
- Coordinating evidence integrity verification.
- Coordinating image rights verification.
- Maintaining verification history.
- Detecting stale evidence snapshots and requiring reassessment where applicable.
- Building structured `ImageEvidencePackage` objects.
- Handing validated evidence packages to the Copyright Agent.

## 1.3. Out of Scope

The Image Agent does not:

- Make final legal determinations about copyright ownership.
- Guarantee that an image is legally safe to publish.
- Treat provider metadata as conclusive proof of ownership.
- Automatically authorize image publication.
- Replace the Copyright Agent's assessment.
- Perform the final human copyright review.
- Coordinate the entire application workflow.
- Automatically publish images.

The Copyright Agent evaluates the evidence package produced by the Image Agent. Human review remains necessary.

## 1.4. Supported Image Discovery

The current implementation includes Wikimedia Commons as the initial image discovery provider.

The image search pipeline coordinates:

1. Image search.
2. Candidate persistence.
3. Rights evidence collection.
4. Metadata extraction.
5. Evidence integrity verification.
6. Image rights verification.
7. Evidence package preparation.

The architecture allows additional providers to be integrated in the future without making the entire pipeline dependent on a single provider.

## 1.5. Input

The Image Agent receives image discovery requests and relevant candidate information.

Typical input includes:

- Search query.
- Provider information.
- Destination or catalog context.
- Discovered image metadata.
- Source page information.
- Candidate identifiers.

The exact information available depends on the provider and the discovery result.

## 1.6. Image Candidate Persistence

Discovered images are represented as persisted image candidates.

The candidate record provides a stable reference for subsequent operations.

The persistence process is separate from rights verification.

A discovered image is not automatically considered usable simply because it has been successfully downloaded or stored.

Changes to relevant rights metadata may invalidate an earlier copyright evaluation and require reassessment.

## 1.7. Rights Evidence Collection

The Image Agent coordinates the collection of evidence associated with an image.

Supported evidence categories include:

| Evidence Type | Description |
|---|---|
| `provider_metadata` | Metadata returned by the image provider |
| `source_page` | Information collected from the original source page |
| `revision_history` | Available revision or history information |
| `author_profile` | Available creator or author profile information |
| `original_publication` | Information about the original publication |
| `explicit_permission` | Explicit permission evidence |
| `license_terms` | License-related terms and information |
| `other` | Other relevant evidence |

The availability of these evidence types depends on the source.

Evidence collection does not automatically establish ownership or permission.

## 1.8. Evidence Integrity

Evidence integrity is a core part of the image pipeline.

The system maintains SHA-256 hashes for evidence content and its stored envelope.

Evidence records include integrity-related information that can be used during verification.

Evidence that has failed collection or integrity checks must not be treated as usable verification evidence.

The verification process considers whether evidence is:

- Successfully collected.
- Integrity-valid.
- Usable for verification.

This helps preserve evidence provenance and detect changes or inconsistencies.

## 1.9. Metadata Extraction

The current Wikimedia metadata extraction component extracts relevant information from collected source material.

**Current extractor version:** `1.3.0`

Extracted information may include:

- Creator information.
- License information.
- Source information.
- Publication-related metadata.
- Relevant rights statements.

Extracted metadata is an observation from the available source material. It is not independent proof that the observed claim is correct.

## 1.10. Rights Verification

The Image Agent coordinates the specialized rights verification service.

**Current verifier version:** `1.5.2`  
**Current policy version:** `1.2.0`

The verification process evaluates available evidence, including:

- Evidence availability.
- Evidence integrity.
- Source consistency.
- Creator information consistency.
- License information consistency.
- Conflicting claims.
- Missing or incomplete information.
- Evidence snapshot consistency.

The verifier produces a preliminary decision.

Possible decisions:

- `ACCEPT`
- `REVIEW`
- `REJECT`

These decisions represent the result of the implemented verification policy. They must not be interpreted as a legal guarantee.

**Automatic ACCEPT is intentionally disabled in the current policy.**

An apparently permissive license or provider statement alone does not authorize publication.

## 1.11. Verification History and Evidence Snapshots

The system maintains verification records and evidence snapshots.

This supports:

- Traceability of previous verification decisions.
- Identification of changes in collected evidence.
- Detection of stale verification results.
- Reassessment when relevant metadata changes.

A previous verification result must not automatically be reused when its underlying evidence snapshot is no longer current.

## 1.12. ImageEvidencePackage

After the relevant image and rights verification operations, the Image Agent prepares an `ImageEvidencePackage`.

This package is the structured handoff contract between the Image Agent and the Copyright Agent.

It can contain structured information about:

- Image identity.
- Source information.
- Creator information.
- License information.
- Permission claims.
- Evidence records.
- Evidence integrity.
- Preliminary verification assessment.

The package provides a traceable representation of the available evidence.

It does not constitute legal approval or proof of ownership.

## 1.13. Internal Architecture

The primary implementation is:

`apps/catalog/services/images/image_agent.py`

The Image Agent coordinates specialized services rather than duplicating their responsibilities.

The current processing flow is:

1. Receive an image discovery request.
2. Execute the supported image search workflow.
3. Persist image candidates.
4. Collect rights evidence.
5. Extract relevant source metadata.
6. Verify evidence integrity.
7. Execute image rights verification.
8. Build an `ImageEvidencePackage`.
9. Return the candidate and verification information with the evidence package.

The Image Agent does not independently repeat the underlying rights verification logic.

## 1.14. Copyright Agent Handoff

The Image Agent provides the Copyright Agent with a structured evidence package.

The handoff boundary is intentional:

- Image Agent collects and organizes evidence.
- Image Agent coordinates technical verification.
- Copyright Agent evaluates the supplied package.
- Human review remains part of the copyright approval process.

The package contract uses strict validation. Unexpected fields are not silently accepted.

The preliminary assessment is not a final publication authorization.

## 1.15. Error Handling

The image pipeline must account for situations such as:

- Provider search failures.
- Invalid or unsupported source URLs.
- Candidate persistence failures.
- Evidence collection failures.
- Missing source information.
- Metadata extraction failures.
- Integrity verification failures.
- Conflicting rights information.
- Stale verification snapshots.
- Evidence package validation failures.

Failed or incomplete evidence collection must not be represented as successful proof.

## 1.16. Security and Data Integrity

The current Wikimedia source collection implementation applies restrictions to source retrieval.

The collector includes controls such as:

- Source URL validation.
- HTTPS and approved host restrictions.
- Request timeouts.
- Response size limits.
- Redirect restrictions.
- Stored response metadata.
- Integrity hashing.

The current downloader also applies restrictions to:

- Permitted image hosts.
- Maximum file size.
- Supported image formats.
- Maximum image dimensions and pixel count.

These controls reduce technical and security risks. They do not establish copyright ownership or legal permission.

## 1.17. Testing

The Image Agent and its supporting services should be tested for:

- Image discovery coordination.
- Candidate persistence.
- Evidence collection.
- Evidence integrity validation.
- Metadata extraction.
- Rights verification coordination.
- Verification history handling.
- Stale snapshot handling.
- Evidence package construction.
- Copyright Agent handoff.
- Provider and network failure handling.

Tests should verify both successful processing and conservative behavior when evidence is missing, invalid, or conflicting.

## 1.18. Limitations

Current limitations include:

- Wikimedia Commons is the initial integrated provider.
- Provider metadata may be incomplete or incorrect.
- Extracted metadata does not independently prove ownership.
- Evidence availability varies by image.
- The verification process cannot guarantee legal certainty.
- Automatic ACCEPT is disabled.
- Human copyright review remains necessary.
- Image visual quality assessment is not part of the current Image Agent implementation.

## 1.19. Future Improvements

Potential improvements include:

- Additional image discovery providers.
- Broader creator and source metadata collection.
- Stronger evidence cross-checking.
- Improved source revision tracking.
- Expanded permission evidence support.
- More comprehensive integration with the Copyright Agent.
- Creator and Photographer Registry integration.
- Better observability and provider-specific failure reporting.

All future improvements must preserve evidence provenance, integrity, and conservative rights handling.

---

# 2. Türkçe Dokümantasyon

## 2.1. Amaç

Image Agent; görsel adaylarını keşfetmek, görsellerle ilişkili telif kanıtlarını toplamak, doğrulama süreçlerini koordine etmek ve Copyright Agent için yapılandırılmış kanıt paketleri hazırlamakla sorumludur.

Kanıt odaklı bir görsel edinim pipeline'ı sağlar.

Bir görselin erişilebilir olmasını, sağlayıcı metadata bilgisini veya çıkarılmış bir lisans ifadesini kullanım hakkının yeterli kanıtı olarak kabul etmez.

Mimari; kanıtın kaynağını, bütünlüğünü, temkinli kararları ve sonraki inceleme süreçlerini önceliklendirir.

## 2.2. Sorumluluklar

Image Agent aşağıdaki sorumluluklara sahiptir:

- Desteklenen sağlayıcılar üzerinden görsel keşfini koordine etmek.
- Keşfedilen görsel adaylarını kaydetmek.
- Görsel haklarıyla ilişkili kanıtları toplamak.
- Kanıtların kaynağını ve toplama bilgilerini kaydetmek.
- Kaynak sayfalarından ilgili metadata bilgilerinin çıkarılmasını desteklemek.
- Kanıt bütünlüğü doğrulamasını koordine etmek.
- Görsel hakları doğrulamasını koordine etmek.
- Doğrulama geçmişini korumak.
- Eski kanıt snapshot'larını tespit ederek gerektiğinde yeniden değerlendirme yapılmasını sağlamak.
- Yapılandırılmış `ImageEvidencePackage` nesneleri oluşturmak.
- Doğrulanmış kanıt paketlerini Copyright Agent'a aktarmak.

## 2.3. Sorumluluk Alanı Dışında Kalanlar

Image Agent:

- Telif hakkı sahipliği hakkında nihai hukuki karar vermez.
- Bir görselin yayınlanmasının hukuken güvenli olduğunu garanti etmez.
- Sağlayıcı metadata bilgisini kesin sahiplik kanıtı olarak kabul etmez.
- Görselin yayınlanmasına otomatik yetki vermez.
- Copyright Agent değerlendirmesinin yerini almaz.
- Nihai insan telif incelemesini gerçekleştirmez.
- Uygulamanın tüm iş akışını koordine etmez.
- Görselleri otomatik olarak yayınlamaz.

Copyright Agent, Image Agent tarafından hazırlanan kanıt paketini değerlendirir. İnsan incelemesi gerekliliği devam eder.

## 2.4. Desteklenen Görsel Keşfi

Mevcut uygulamada ilk entegre görsel keşif sağlayıcısı Wikimedia Commons'tır.

Görsel arama pipeline'ı aşağıdaki işlemleri koordine eder:

1. Görsel arama.
2. Görsel adaylarının kaydedilmesi.
3. Telif kanıtlarının toplanması.
4. Metadata bilgilerinin çıkarılması.
5. Kanıt bütünlüğünün doğrulanması.
6. Görsel haklarının doğrulanması.
7. Kanıt paketinin hazırlanması.

Mimari, gelecekte tüm pipeline'ın tek bir sağlayıcıya bağımlı kalmadan yeni sağlayıcıların entegre edilmesine olanak tanıyacak şekilde tasarlanmıştır.

## 2.5. Girdiler

Image Agent, görsel keşif isteklerini ve ilgili aday bilgilerini alır.

Tipik girdiler şunlardır:

- Arama sorgusu.
- Sağlayıcı bilgisi.
- Destinasyon veya katalog bağlamı.
- Keşfedilen görsel metadata bilgileri.
- Kaynak sayfası bilgileri.
- Aday kimlikleri.

Mevcut bilgilerin kapsamı kullanılan sağlayıcıya ve arama sonucuna bağlıdır.

## 2.6. Görsel Adaylarının Kaydedilmesi

Keşfedilen görseller, veritabanında saklanan görsel adayları olarak temsil edilir.

Aday kaydı, sonraki işlemler için kalıcı bir referans sağlar.

Kayıt işlemi, telif doğrulamasından ayrı bir süreçtir.

Bir görselin başarıyla indirilmiş veya saklanmış olması, otomatik olarak kullanılabilir olduğu anlamına gelmez.

Telif durumuyla ilgili metadata değişiklikleri önceki değerlendirmeyi geçersiz kılabilir ve yeniden değerlendirme gerektirebilir.

## 2.7. Telif Kanıtlarının Toplanması

Image Agent, görselle ilişkili kanıtların toplanmasını koordine eder.

Desteklenen kanıt kategorileri şunlardır:

| Kanıt Türü | Açıklama |
|---|---|
| `provider_metadata` | Görsel sağlayıcısından alınan metadata |
| `source_page` | Orijinal kaynak sayfasından toplanan bilgiler |
| `revision_history` | Mevcut revizyon veya geçmiş bilgileri |
| `author_profile` | Mevcut yaratıcı veya yazar profil bilgileri |
| `original_publication` | İlk yayınla ilgili bilgiler |
| `explicit_permission` | Açık izin kanıtları |
| `license_terms` | Lisansla ilgili koşullar ve bilgiler |
| `other` | Diğer ilgili kanıtlar |

Bu kanıt türlerinin kullanılabilirliği kaynağa bağlıdır.

Kanıt toplamak tek başına sahipliği veya kullanım iznini ispatlamaz.

## 2.8. Kanıt Bütünlüğü

Kanıt bütünlüğü, görsel pipeline'ının temel bileşenlerinden biridir.

Sistem, kanıt içeriği ve saklanan zarfı için SHA-256 hash değerlerini tutar.

Kanıt kayıtları, doğrulama sırasında kullanılabilecek bütünlük bilgilerini içerir.

Toplama veya bütünlük kontrollerinden başarısız olan kanıtlar, doğrulamada kullanılabilir kanıt olarak değerlendirilmemelidir.

Doğrulama sürecinde kanıtın:

- Başarıyla toplanmış olması.
- Bütünlük kontrolünden geçmiş olması.
- Doğrulamada kullanılabilir olması.

dikkate alınır.

Bu yaklaşım, kanıt kaynağının izlenebilirliğini korumaya ve değişiklikleri veya tutarsızlıkları tespit etmeye yardımcı olur.

## 2.9. Metadata Çıkarımı

Mevcut Wikimedia metadata extractor bileşeni, toplanan kaynak materyallerinden ilgili bilgileri çıkarır.

**Mevcut extractor sürümü:** `1.3.0`

Çıkarılan bilgiler şunları içerebilir:

- Yaratıcı bilgileri.
- Lisans bilgileri.
- Kaynak bilgileri.
- Yayınla ilişkili metadata.
- İlgili hak beyanları.

Çıkarılan metadata, mevcut kaynak materyalinden elde edilen bir gözlemdir. Gözlemlenen iddianın doğruluğunu bağımsız olarak ispatlamaz.

## 2.10. Görsel Haklarının Doğrulanması

Image Agent, uzmanlaşmış hak doğrulama servisini koordine eder.

**Mevcut verifier sürümü:** `1.5.2`  
**Mevcut politika sürümü:** `1.2.0`

Doğrulama süreci aşağıdaki bilgileri değerlendirir:

- Kanıtların mevcut olması.
- Kanıt bütünlüğü.
- Kaynak tutarlılığı.
- Yaratıcı bilgilerinin tutarlılığı.
- Lisans bilgilerinin tutarlılığı.
- Çelişen iddialar.
- Eksik veya tamamlanmamış bilgiler.
- Kanıt snapshot tutarlılığı.

Verifier, mevcut doğrulama politikasına göre bir ön karar üretir.

Olası kararlar:

- `ACCEPT`
- `REVIEW`
- `REJECT`

Bu kararlar uygulanan doğrulama politikasının sonucunu temsil eder. Hukuki garanti olarak yorumlanmamalıdır.

**Mevcut politikada otomatik ACCEPT özellikle devre dışı bırakılmıştır.**

İzin verici görünen bir lisans veya sağlayıcı açıklaması tek başına yayın izni oluşturmaz.

## 2.11. Doğrulama Geçmişi ve Kanıt Snapshot'ları

Sistem, doğrulama kayıtlarını ve kanıt snapshot'larını saklar.

Bu yapı aşağıdakileri destekler:

- Önceki doğrulama kararlarının izlenebilmesi.
- Toplanan kanıtlardaki değişikliklerin belirlenmesi.
- Eski doğrulama sonuçlarının tespit edilmesi.
- İlgili metadata değiştiğinde yeniden değerlendirme yapılması.

Altta yatan kanıt snapshot'ı artık güncel değilse önceki doğrulama sonucu otomatik olarak yeniden kullanılmamalıdır.

## 2.12. ImageEvidencePackage

İlgili görsel ve hak doğrulama işlemlerinden sonra Image Agent bir `ImageEvidencePackage` hazırlar.

Bu paket, Image Agent ile Copyright Agent arasındaki yapılandırılmış aktarım sözleşmesidir.

Paket aşağıdaki bilgileri içerebilir:

- Görsel kimliği.
- Kaynak bilgileri.
- Yaratıcı bilgileri.
- Lisans bilgileri.
- İzin iddiaları.
- Kanıt kayıtları.
- Kanıt bütünlüğü.
- Ön doğrulama değerlendirmesi.

Paket, mevcut kanıtların izlenebilir bir temsilini sağlar.

Hukuki onay veya sahiplik kanıtı niteliği taşımaz.

## 2.13. İç Mimari

Temel uygulama dosyası:

`apps/catalog/services/images/image_agent.py`

Image Agent, uzmanlaşmış servislerin sorumluluklarını tekrar etmek yerine bu servisleri koordine eder.

Mevcut işlem akışı:

1. Görsel keşif isteğini almak.
2. Desteklenen görsel arama sürecini çalıştırmak.
3. Görsel adaylarını kaydetmek.
4. Telif kanıtlarını toplamak.
5. Kaynak metadata bilgilerini çıkarmak.
6. Kanıt bütünlüğünü doğrulamak.
7. Görsel hakları doğrulamasını çalıştırmak.
8. `ImageEvidencePackage` oluşturmak.
9. Aday ve doğrulama bilgileriyle birlikte kanıt paketini döndürmek.

Image Agent, altta yatan hak doğrulama mantığını bağımsız olarak tekrar çalıştırmaz.

## 2.14. Copyright Agent'a Veri Aktarımı

Image Agent, Copyright Agent'a yapılandırılmış bir kanıt paketi sağlar.

Bu aktarım sınırı bilinçli olarak belirlenmiştir:

- Image Agent kanıtları toplar ve düzenler.
- Image Agent teknik doğrulama süreçlerini koordine eder.
- Copyright Agent sunulan paketi değerlendirir.
- İnsan incelemesi telif onay sürecinin bir parçası olmaya devam eder.

Paket sözleşmesi katı doğrulama kuralları kullanır. Beklenmeyen alanlar sessizce kabul edilmez.

Ön değerlendirme, nihai yayın izni değildir.

## 2.15. Hata Yönetimi

Görsel pipeline'ı aşağıdaki durumları ele almalıdır:

- Sağlayıcı arama hataları.
- Geçersiz veya desteklenmeyen kaynak URL'leri.
- Aday kayıt hataları.
- Kanıt toplama hataları.
- Eksik kaynak bilgileri.
- Metadata çıkarım hataları.
- Bütünlük doğrulama hataları.
- Çelişen telif bilgileri.
- Güncelliğini yitirmiş doğrulama snapshot'ları.
- Kanıt paketi doğrulama hataları.

Başarısız veya eksik kanıt toplama işlemleri başarılı kanıt olarak temsil edilmemelidir.

## 2.16. Güvenlik ve Veri Bütünlüğü

Mevcut Wikimedia kaynak toplama uygulaması, kaynak erişimine yönelik kısıtlamalar uygular.

Collector aşağıdaki kontrolleri içerir:

- Kaynak URL doğrulaması.
- HTTPS ve izin verilen host kısıtlamaları.
- İstek zaman aşımı.
- Yanıt boyutu sınırı.
- Redirect kısıtlamaları.
- Saklanan yanıt metadata bilgileri.
- Bütünlük hash değerleri.

Mevcut downloader ayrıca aşağıdaki kısıtlamaları uygular:

- İzin verilen görsel host'ları.
- Maksimum dosya boyutu.
- Desteklenen görsel formatları.
- Maksimum görsel boyutları ve piksel sayısı.

Bu kontroller teknik ve güvenlik risklerini azaltır. Telif hakkı sahipliğini veya hukuki izni kanıtlamaz.

## 2.17. Testler

Image Agent ve destekleyici servisleri aşağıdaki konularda test edilmelidir:

- Görsel keşif koordinasyonu.
- Aday kayıt işlemleri.
- Kanıt toplama.
- Kanıt bütünlüğü doğrulaması.
- Metadata çıkarımı.
- Hak doğrulama koordinasyonu.
- Doğrulama geçmişinin yönetimi.
- Eski snapshot yönetimi.
- Kanıt paketi oluşturulması.
- Copyright Agent veri aktarımı.
- Sağlayıcı ve ağ hatalarının yönetimi.

Testler hem başarılı işlemleri hem de eksik, geçersiz veya çelişkili kanıt durumlarında uygulanan temkinli davranışı doğrulamalıdır.

## 2.18. Mevcut Sınırlamalar

Mevcut sınırlamalar şunlardır:

- İlk entegre sağlayıcı Wikimedia Commons'tır.
- Sağlayıcı metadata bilgileri eksik veya hatalı olabilir.
- Çıkarılan metadata sahipliği bağımsız olarak kanıtlamaz.
- Kanıtların kullanılabilirliği görsele göre değişir.
- Doğrulama süreci hukuki kesinlik garantisi vermez.
- Otomatik ACCEPT devre dışıdır.
- İnsan telif incelemesi gereklidir.
- Görselin estetik veya görsel kalite değerlendirmesi mevcut Image Agent uygulamasının kapsamına dahil değildir.

## 2.19. Gelecekteki Geliştirmeler

Olası geliştirmeler:

- Ek görsel keşif sağlayıcıları.
- Daha kapsamlı yaratıcı ve kaynak metadata toplama.
- Daha güçlü kanıt çapraz kontrolleri.
- Geliştirilmiş kaynak revizyon takibi.
- Genişletilmiş izin kanıtı desteği.
- Copyright Agent ile daha kapsamlı entegrasyon.
- Creator and Photographer Registry entegrasyonu.
- Daha iyi gözlemlenebilirlik ve sağlayıcı bazlı hata raporlaması.

Gelecekteki tüm geliştirmeler kanıtın kaynağını, bütünlüğünü ve temkinli hak değerlendirmesini korumalıdır.

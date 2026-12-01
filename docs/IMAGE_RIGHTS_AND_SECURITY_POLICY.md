# Image Rights & Security Policy
## Görsel Hakları, Telif Güvenliği ve Otomatik Karar Yönetimi

| Alan | Değer |
|---|---|
| Proje | Travel Content AI Agent |
| Doküman sürümü | 1.0.0 |
| Oluşturulma tarihi | 30 Kasım 2026 |
| Durum | Onaylanmış mimari kararlar |
| Öncelik | Kritik |
| Hedef sistem | Seyahat Ajandası |

---

## 1. Amaç

Bu dokümanın amacı, Travel Content AI Agent tarafından araştırılan, indirilen, değerlendirilen ve Seyahat Ajandası'nda kullanılmak üzere hazırlanan görsellerin telif ve kullanım haklarını güvenli şekilde yönetmektir.

Sistem yalnızca görsel bulmayı değil, görsellerin ticari kullanım, değiştirme, çoğaltma, atıf ve yayın koşullarını doğrulamayı da sağlamalıdır.

Temel yaklaşım:

**Güvenlik > Hukuki uygunluk > İçerik kalitesi > Otomasyon hızı > İçerik miktarı**

Hiçbir görselin yayınlanması, yalnızca görselin bulunmuş veya indirilmiş olmasına dayanamaz.

## 2. Temel mimari prensipler

1. Güvenlik, içerik miktarından ve işlem hızından önce gelir.
2. Lisansı bulunmadığı doğrulanan görseller otomatik reddedilir.
3. Lisans bilgisi eksik veya doğrulanamayan görseller insan incelemesine gönderilir.
4. Lisans ve hak kanıtları yeterli, doğrulanmış ve kullanım amacıyla uyumlu görseller otomatik onaylanabilir.
5. AI ajanları tek başlarına hukuki kesinlik iddiasında bulunamaz.
6. Her kararın gerekçesi ve dayanak kanıtları saklanır.
7. Her değerlendirme kullanılan politika sürümüyle ilişkilendirilir.
8. Lisans veya hak bilgisi değişirse önceki karar yeniden değerlendirilir.
9. Onaylanmamış görseller yayın sistemine aktarılamaz.
10. Güvenlik kontrolünün başarısız olması yayın sürecini durdurur.

## 3. Otomatik lisans karar politikası

Sistem üç temel karar üretir:

### 3.1 Otomatik ret — REJECT

Aşağıdaki durumlarda görsel reddedilir:

- Lisans bulunmadığı doğrulanmışsa.
- Lisans ticari kullanıma izin vermiyorsa.
- Kullanım amacı lisans koşullarıyla çelişiyorsa.
- Gerekli kullanım hakları açıkça yasaklanmışsa.
- Kaynak veya hak sahipliği hakkında doğrulanmış ciddi bir hak ihlali varsa.

Lisans bulunmaması ile lisans bilgisinin eksik olması birbirinden ayrılmalıdır.

### 3.2 İnsan incelemesi — REVIEW

Aşağıdaki durumlarda görsel incelemeye gönderilir:

- Lisans bilgisi eksikse.
- Lisansın kaynağı doğrulanamıyorsa.
- Hak sahibi veya yetkili lisans veren belirsizse.
- Kaynak sayfası ile API verileri çelişiyorsa.
- İzin veya kullanım koşulları açık değilse.
- Lisansın değiştirme, uyarlama veya ticari kullanım koşulları belirsizse.
- Atıf yükümlülükleri tamamlanamıyorsa.
- Sistem yeterli kanıta ulaşamıyorsa.

İnsan incelemesi normal işleyiş değil, istisna yönetimidir.

### 3.3 Otomatik onay — ACCEPT

Bir görselin otomatik onaylanabilmesi için bütün zorunlu kontrollerin geçmesi gerekir:

- Lisansın varlığı doğrulanmış olmalıdır.
- Lisansın ilgili görsele ait olduğu doğrulanmalıdır.
- Hak sahibi veya yetkili lisans veren hakkında yeterli kanıt bulunmalıdır.
- Ticari kullanım izni doğrulanmalıdır.
- Gerekli değiştirme ve uyarlama izinleri doğrulanmalıdır.
- İçeriğin kullanım amacı lisansla uyumlu olmalıdır.
- Atıf bilgileri eksiksiz hazırlanabilmelidir.
- Kaynak ve lisans verilerinde çelişki bulunmamalıdır.
- Güncel politika sürümü otomatik onaya izin vermelidir.

Otomatik onay yalnızca tanımlanmış kanıt eşiklerini sağlayan durumlarda mümkündür.

## 4. Karar tablosu

| Durum | Karar |
|---|---|
| Lisans bulunmadığı doğrulandı | REJECT |
| Lisans bilgisi eksik | REVIEW |
| Lisans kaynağı doğrulanamıyor | REVIEW |
| Hak sahibi belirsiz | REVIEW |
| Ticari kullanım yasak | REJECT |
| Gerekli değiştirme izni yok | Kullanım senaryosuna göre REJECT |
| Kaynak ve lisans çelişkili | REVIEW |
| Yeterli hak ve lisans kanıtı mevcut | ACCEPT |
| Atıf yükümlülüğü tamamlanamıyor | REVIEW |
| Lisans sonradan değişmiş veya iptal edilmiş | Yeniden değerlendirme |

## 5. Sistem akışı

```mermaid
flowchart TD
    A["Görsel Araştırması"] --> B["Görsel Adayı Oluşturma"]
    B --> C["Kaynak ve Metadata Toplama"]
    C --> D["Lisans Bilgisi Kontrolü"]

    D --> E{"Lisans mevcut mu?"}

    E -->|Hayır, yokluğu doğrulandı| R["Otomatik Ret"]
    E -->|Evet| F["Hak ve Lisans Kanıtı Doğrulama"]
    E -->|Belirsiz| H["İnsan İncelemesi"]

    F --> G{"Kanıtlar yeterli mi?"}

    G -->|Eksik veya çelişkili| H
    G -->|Yeterli| I["Kullanım Koşullarını Değerlendir"]

    I --> J{"Kullanım uygun mu?"}

    J -->|Hayır| R
    J -->|Belirsiz| H
    J -->|Evet| K["Otomatik Onay"]

    K --> L["Atıf ve Lisans Yükümlülükleri"]
    L --> M["Kalite Kontrolü"]
    M --> N["Yayın Uygunluğu Kontrolü"]
    N --> O["Seyahat Ajandası Entegrasyonu"]

    H --> P["İnsan Kararı ve Denetim Kaydı"]
    P --> Q{"Karar"}
    Q -->|Onay| L
    Q -->|Ret| R

    R --> S["Ret Gerekçesi ve Kanıt Arşivi"]
```

## 6. Ajanların güvenlik sorumlulukları

### Research Agent

- Kaynakların güvenilirliğini değerlendirir.
- Kaynak bilgilerini ve araştırma kanıtlarını toplar.
- Doğrulanamayan bilgileri kesin bilgi olarak sunmaz.

### Image Agent

- Uygun görsel kaynaklarını araştırır.
- Görsel metadata bilgilerini toplar.
- Görselleri güvenli şekilde indirir.
- Dosya bütünlüğünü ve teknik özelliklerini kontrol eder.
- Lisans bilgilerini Copyright Agent'a iletir.

### Copyright Agent

- Lisans türünü ve kullanım koşullarını değerlendirir.
- Hak ve izin kanıtlarını kontrol eder.
- Otomatik ACCEPT, REVIEW veya REJECT kararı üretir.
- Karar gerekçelerini ve politika sürümünü kaydeder.
- Atıf yükümlülüklerini oluşturur.
- Lisans değişikliklerini takip eder.

### Quality Agent

- Görselin destinasyonla uyumunu değerlendirir.
- Teknik görüntü kalitesini kontrol eder.
- İçerik ile görsel arasında tutarlılık arar.
- Güvenlik kontrollerini geçmemiş görselin yayın aşamasına geçmesine izin vermez.

### Orchestrator

- Ajanların görev sırasını yönetir.
- Zorunlu kontroller tamamlanmadan yayın sürecini başlatmaz.
- Başarısız kontrollerde güvenli duruma geçer.
- Bütün süreçlerin izlenebilirliğini sağlar.

## 7. Görsel hak kanıtlarının yönetimi

Her görsel için mümkün olduğunca aşağıdaki bilgiler saklanmalıdır:

| Alan | Açıklama |
|---|---|
| Source provider | Görselin bulunduğu sağlayıcı |
| Source page URL | Orijinal kaynak sayfası |
| Image URL | Görselin orijinal adresi |
| Photographer | Fotoğrafçı veya eser sahibi |
| Rights holder | Hak sahibi |
| License code | Lisans kodu |
| License name | Lisans adı |
| License URL | Lisansın resmî adresi |
| Commercial use | Ticari kullanım izni |
| Modification | Değiştirme izni |
| Attribution | Atıf yükümlülüğü |
| Attribution text | Oluşturulmuş atıf metni |
| Permission evidence | İzin kanıtları |
| Metadata snapshot | Değerlendirme anındaki metadata |
| SHA-256 | İndirilen dosyanın bütünlük özeti |
| Policy version | Kullanılan politika sürümü |
| Decision | Son karar |
| Decision reasons | Karar gerekçeleri |
| Reviewed at | Değerlendirme zamanı |

Kanıtlar yalnızca sağlayıcı etiketinden ibaret olmamalı; kaynak sayfası, API verisi, lisans metni ve gerekiyorsa ek izin belgeleriyle desteklenmelidir.

## 8. Lisans değişiklikleri ve yeniden değerlendirme

Bir görselin lisans veya hak bilgileri değiştiğinde sistem:

1. Değişen metadata'yı tespit eder.
2. Önceki metadata ile karşılaştırır.
3. İlgili değerlendirmeyi geçersiz veya yeniden değerlendirme gerektirir hâle getirir.
4. Yeni politika değerlendirmesi oluşturur.
5. Daha önce kullanılmış içerikleri tespit eder.
6. Gerekirse ilgili görselleri yayın kullanımından çıkarır.
7. İşlemin denetim kaydını saklar.

Önceki onaylar, yeni lisans koşullarının otomatik olarak geçerli olduğu anlamına gelmez.

## 9. Yayın güvenlik kapısı

Yayın aşamasına geçiş için:

- Copyright kararı uygun olmalıdır.
- Gerekli insan incelemesi tamamlanmış olmalıdır.
- Atıf ve lisans yükümlülükleri hazırlanmış olmalıdır.
- Metadata güncel olmalıdır.
- Görsel kalite kontrolü tamamlanmış olmalıdır.
- Yayın için gereken bütün kontroller başarılı olmalıdır.

Herhangi bir zorunlu kontrol başarısızsa yayın engellenir.

## 10. Denetim ve izlenebilirlik

Sistem aşağıdaki olayları kaydetmelidir:

- Görsel araması başlatılması.
- Görsel adayının oluşturulması.
- Kaynak ve lisans bilgilerinin alınması.
- Metadata değişiklikleri.
- Politika değerlendirmeleri.
- Otomatik kararlar.
- İnsan incelemeleri.
- Onay ve ret gerekçeleri.
- Görsel indirme işlemleri.
- Yayına aktarım.
- Yeniden değerlendirme ve yayından kaldırma.

Karar geçmişi geriye dönük olarak değiştirilememelidir. Yeni değerlendirmeler yeni kayıtlar olarak saklanmalıdır.

## 11. Güvenlik ve teknik kontroller

- Yalnızca izin verilen kaynaklardan güvenli indirme yapılmalıdır.
- HTTPS ve kaynak doğrulaması zorunlu olmalıdır.
- Dosya boyutu ve görsel boyutları sınırlandırılmalıdır.
- Dosya formatı içerikten doğrulanmalıdır.
- Zararlı dosya ve SSRF riskleri engellenmelidir.
- Metadata ve dosya bütünlüğü kontrol edilmelidir.
- Kaynak değişiklikleri ve indirme hataları kaydedilmelidir.
- Üretim ortamında güvenli ağ çıkış politikaları uygulanmalıdır.

## 12. Başarı ölçütleri

Projenin başarısı yalnızca bulunan görsel sayısıyla ölçülmemelidir.

Takip edilecek metrikler:

- Bulunan toplam görsel adayı.
- Lisansı doğrulanmış görsel oranı.
- Otomatik kabul oranı.
- Otomatik ret oranı.
- İnsan incelemesine gönderilen aday oranı.
- Eksik kanıt oranı.
- Metadata çelişki oranı.
- Yeniden değerlendirme sayısı.
- Hatalı otomatik kabul sayısı.
- Yayına aktarılan uygun görsel sayısı.

En önemli güvenlik metriği: **Yetersiz kanıtla otomatik kabul edilen görsel sayısı sıfır olmalıdır.**

## 13. Uygulama yol haritası

| Aşama | Çalışma |
|---|---|
| 1 | Mevcut lisans politikası ve modellerin denetimi |
| 2 | Otomatik hak kanıtı doğrulama servisi |
| 3 | ACCEPT / REVIEW / REJECT karar motorunun geliştirilmesi |
| 4 | Otomatik karar ve denetim kayıtları |
| 5 | Atıf ve lisans yükümlülükleri |
| 6 | Metadata değişikliği ve yeniden değerlendirme |
| 7 | Galata Kulesi pilot testi |
| 8 | Farklı görsel sağlayıcılarının entegrasyonu |
| 9 | Toplu görsel araştırması ve otomasyon |
| 10 | Seyahat Ajandası yayın entegrasyonu |

## 14. Nihai mimari kararı

Travel Content AI Agent için görsel hakları ve telif güvenliği, bütün içerik üretim sürecinin zorunlu kontrol katmanıdır.

İnsan incelemesi istisna, kanıta dayalı otomasyon varsayılan işleyiştir.

Lisansı bulunmadığı doğrulanan görseller reddedilir. Lisans bilgisi eksik veya belirsiz olan görseller incelemeye gönderilir. Hak ve lisans kanıtları yeterli ve doğrulanmış görseller otomatik onaylanabilir.

Hiçbir ajan, güvenlik kontrollerini atlayarak görseli yayına aktaramaz.

**Temel ilke: Önce güven, sonra otomasyon, ardından ölçek.**

---

## Sürüm geçmişi

| Sürüm | Tarih | Açıklama |
|---|---|---|
| 1.0.0 | 2026-11-30 | İlk mimari güvenlik ve görsel hakları politikası oluşturuldu. Otomatik karar sınıfları ve yayın güvenlik kapısı tanımlandı. |

# Travel Content AI Agent – Project Progress

**Doküman sürümü:** 0.2  
**Son güncelleme:** 26.11.2026  
**Proje:** Travel Content AI Agent  
**Hedef entegrasyon:** Seyahat Ajandası (Django)

---

## 1. Project Overview

### Purpose

Seyahat destinasyonlarını araştıran, güvenilir kaynaklardan kanıt toplayan, içerik ve görsel üreten, görsel lisanslarını değerlendiren ve çıktı kalitesini kontrol eden AI destekli modüler bir sistem geliştirmek.

Sistem, manuel içerik araştırma ve hazırlama işlemlerini azaltmayı; yöneticinin ise ürün kapsamını, içerik kalitesini ve nihai onayı yönetmesini amaçlar.

### Product Goals

- Popüler ve değerli destinasyonları otomatik keşfetmek.
- Destinasyonlar hakkında güvenilir kaynaklardan araştırma yapmak.
- Araştırma sonuçlarını kanıtlarıyla birlikte saklamak.
- Tarihî, kültürel ve doğal içerikleri yapılandırılmış biçimde üretmek.
- Uygun destinasyon görsellerini bulmak.
- Her görselin lisans ve telif durumunu ayrı ayrı değerlendirmek.
- Üretilen içerik ve görsellerin kalitesini kontrol etmek.
- Yönetici onayı olmadan nihai çıktı oluşturmamak.
- Seyahat Ajandası'na aktarılabilecek JSON paketleri hazırlamak.

### Initial Scope

| Alan | Karar |
|---|---|
| İlk ülke | Türkiye |
| İlk keşif kapsamı | İstanbul destinasyonları |
| İlk keşif hedefi | 50 aday |
| Uzman ajan pilot destinasyonu | Galata Kulesi |
| İlk dil | Türkçe (tr) |
| İlk çıktı formatı | JSON |
| Hedef entegrasyon | Seyahat Ajandası Django uygulaması |
| Yayınlama | Otomatik yayınlama yok |
| Nihai onay | İnsan onayı zorunlu |

---

## 2. System Architecture

Sistem, merkezi bir Orchestrator tarafından yönetilen modüler bir mimariye sahip olacaktır.

### 2.1. Discovery Module

Discovery, uzman ajanlardan önce çalışan bağımsız bir keşif modülüdür. Altıncı bir uzman ajan değildir.

Sorumlulukları:

- Belirlenen ülke, şehir ve içerik türüne göre aday aramak.
- Turistik popülerliği ve kullanıcı ilgisini değerlendirmek.
- Kaynak güvenilirliğini ve kanıt yeterliliğini değerlendirmek.
- İçerik zenginliğini ve Seyahat Ajandası açısından ürün değerini değerlendirmek.
- Mükerrer kayıtları tespit etmek.
- Adayları puanlayarak yönetici incelemesine sunmak.
- Yönetici tarafından seçilen adayları uzman ajanların iş akışına aktarmaya hazırlamak.

Discovery, destinasyonun ayrıntılı hikâyesini yazmaz, görsel seçmez ve telif incelemesi yapmaz. Bunlar uzman ajanların sorumluluğundadır.

### 2.2. Specialist Agents

| Agent | Sorumluluk | Tasarım durumu |
|---|---|---|
| Research Agent | Destinasyon hakkında güvenilir kaynaklardan araştırma ve kanıt toplama | Tasarım tamamlandı |
| Content Agent | Araştırma verilerinden yapılandırılmış içerik üretme | Tasarım tamamlandı |
| Image Agent | Uygun görsel adaylarını bulma ve değerlendirme | Tasarım tamamlandı |
| Copyright Agent | Görsellerin lisans ve telif durumunu inceleme | Tas
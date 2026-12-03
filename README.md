# Masaüstü Gadget Oluşturucu

Masaüstüne metalik, neon ya da buğlu cam çerçeveli gadget'lar ekleyen Windows uygulaması.

## Gadget türleri
- **Görsel**, **GIF**, **Metin**
- **Saat** (dijital veya analog), **Takvim**
- **Ses**: seçtiğin bir ses dosyasını arka planda çalar, biterse baştan başlar, ses seviyesi ayarlanabilir

## Özellikler
- Çerçeve: altın, gümüş, bronz, mat siyah, ahşap ve renk seçici; metal, mat, düz, neon ve buğlu yüzeyler
- Şekil: dikdörtgen, daire, kalp, yıldız
- Yazı tipi: piksel, düz, basic, el yazısı ya da bilgisayardan seçilen font
- Tüm gadget'lar tek süreçte çalışır, görev çubuğunda görünmez ve bildirim alanındaki simgeyle yönetilir
- İstersen Windows açılınca gadget'lar otomatik başlar

## Kurulum
1. **Releases** bölümünden en son sürümü aç.
2. **DesktopGadgetMaker-Setup.exe** dosyasını indir ve çalıştır.

Windows SmartScreen uyarı verirse **Ek bilgi → Yine de çalıştır** seçeneğini kullan. Uygulama imzalı olmadığı için bu uyarı normaldir.

Gadget'ları ve ayarları `%APPDATA%\DesktopGadgetMaker` klasöründe saklanır.

## Kaynak koddan çalıştırma
```
pip install -r requirements.txt
python desktop_gadget_maker.py
```

## Yeni sürüm yayınlama
```
git tag v1.0.1
git push origin v1.0.1
```

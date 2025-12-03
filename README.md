# Türkiye Haritası Görselleştirme Projesi

Bu proje, Türkiye haritasını farklı yöntemlerle görselleştiren Python scriptlerini içerir.

## Özellikler

1. **İnteraktif İl Haritası**: Türkiye'nin tüm illerini GeoJSON verisi kullanarak interaktif bir harita üzerinde gösterir
2. **Basit Şehir Haritası**: Matplotlib kullanarak önemli şehirleri koordinat sisteminde gösterir
3. **Detaylı Şehir Haritası**: Plotly ile nüfus bazlı interaktif şehir haritası oluşturur

## Kurulum

Gerekli paketleri yüklemek için:

```bash
pip install -r requirements.txt
```

## Kullanım

Scripti çalıştırmak için:

```bash
python turkey_map.py
```

Bu komut 3 farklı harita oluşturur:
- `turkey_map_interactive.html` - İnteraktif il haritası (tarayıcıda açılabilir)
- `turkey_map_simple.png` - Basit şehir haritası (statik görsel)
- `turkey_map_cities.html` - Nüfus bazlı şehir haritası (tarayıcıda açılabilir)

## Çıktı Dosyaları

### 1. İnteraktif İl Haritası
- Türkiye'nin tüm illerini gösterir
- Her ile hover yaparak bilgi alabilirsiniz
- Renk kodlaması ile verileri görselleştirir

### 2. Basit Şehir Haritası
- 15 önemli şehri gösterir
- Koordinat sistemi ile konum bilgisi verir
- PNG formatında kaydedilir

### 3. Detaylı Şehir Haritası
- 20 önemli şehri nüfus verisiyle gösterir
- İnteraktif OpenStreetMap üzerinde görselleştirilir
- Nüfusa göre büyüklük ve renk kodlaması kullanır

## Teknolojiler

- **Plotly**: İnteraktif haritalar için
- **Matplotlib**: Statik haritalar için
- **Pandas**: Veri işleme için
- **NumPy**: Sayısal hesaplamalar için

## Veri Kaynağı

İl sınırları GeoJSON verisi: [tr-geojson](https://github.com/cihadturhan/tr-geojson)

## Lisans

MIT License

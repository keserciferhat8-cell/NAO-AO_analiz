#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Türkiye Haritası Görselleştirme
Bu script Türkiye'nin interaktif haritasını oluşturur.
"""

import plotly.graph_objects as go
import json
import urllib.request

def turkiye_haritasi_ciz():
    """
    Türkiye'nin il bazında interaktif haritasını çizer.
    """

    # Türkiye GeoJSON verisi - il sınırları
    geojson_url = "https://raw.githubusercontent.com/cihadturhan/tr-geojson/master/geo/tr-cities-utf8.json"

    try:
        with urllib.request.urlopen(geojson_url) as response:
            turkey_geojson = json.loads(response.read().decode())
    except Exception as e:
        print(f"GeoJSON verisi yüklenemedi: {e}")
        print("Alternatif basit harita çiziliyor...")
        basit_harita_ciz()
        return

    # Örnek veri - her il için rastgele değer
    iller = []
    for feature in turkey_geojson['features']:
        iller.append(feature['properties']['name'])

    # Örnek veri - nüfus veya başka bir metrik simüle ediliyor
    import random
    veriler = [random.randint(100000, 15000000) for _ in iller]

    # Harita oluştur
    fig = go.Figure(go.Choroplethmapbox(
        geojson=turkey_geojson,
        locations=iller,
        z=veriler,
        featureidkey="properties.name",
        colorscale="Viridis",
        colorbar=dict(title="Değer"),
        marker_opacity=0.7,
        marker_line_width=1,
        text=iller,
        hovertemplate='<b>%{text}</b><br>Değer: %{z}<extra></extra>'
    ))

    # Harita ayarları
    fig.update_layout(
        mapbox_style="carto-positron",
        mapbox_zoom=5,
        mapbox_center={"lat": 39.0, "lon": 35.0},
        title="Türkiye İller Haritası",
        height=700,
        width=1000
    )

    # HTML olarak kaydet
    fig.write_html("turkey_map_interactive.html")
    print("✓ İnteraktif harita 'turkey_map_interactive.html' olarak kaydedildi")

    # PNG olarak kaydet
    try:
        fig.write_image("turkey_map.png", width=1200, height=800)
        print("✓ Harita 'turkey_map.png' olarak kaydedildi")
    except Exception as e:
        print(f"PNG kaydedilemedi (kaleido gerekli): {e}")

    fig.show()


def basit_harita_ciz():
    """
    Matplotlib ile basit Türkiye haritası çizer.
    """
    import matplotlib.pyplot as plt
    import numpy as np

    # Türkiye'nin ana şehirlerinin koordinatları
    sehirler = {
        'İstanbul': (41.0082, 28.9784),
        'Ankara': (39.9334, 32.8597),
        'İzmir': (38.4237, 27.1428),
        'Antalya': (36.8969, 30.7133),
        'Bursa': (40.1826, 29.0665),
        'Adana': (37.0000, 35.3213),
        'Gaziantep': (37.0662, 37.3833),
        'Konya': (37.8667, 32.4833),
        'Diyarbakır': (37.9144, 40.2306),
        'Trabzon': (41.0015, 39.7178),
        'Erzurum': (39.9000, 41.2700),
        'Van': (38.4891, 43.4089),
        'Samsun': (41.2867, 36.3300),
        'Kayseri': (38.7205, 35.4826),
        'Eskişehir': (39.7767, 30.5206)
    }

    fig, ax = plt.subplots(figsize=(14, 10))

    # Şehirleri işaretle
    for sehir, (lat, lon) in sehirler.items():
        ax.scatter(lon, lat, s=200, c='red', alpha=0.6, edgecolors='black', linewidth=2)
        ax.annotate(sehir, (lon, lat), xytext=(5, 5), textcoords='offset points',
                   fontsize=10, fontweight='bold')

    # Türkiye'nin yaklaşık sınırları
    ax.set_xlim(25, 45)
    ax.set_ylim(35, 43)
    ax.set_xlabel('Boylam', fontsize=12)
    ax.set_ylabel('Enlem', fontsize=12)
    ax.set_title('Türkiye Şehirler Haritası', fontsize=16, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.set_aspect('equal')

    plt.tight_layout()
    plt.savefig('turkey_map_simple.png', dpi=300, bbox_inches='tight')
    print("✓ Basit harita 'turkey_map_simple.png' olarak kaydedildi")
    plt.show()


def detayli_harita_ciz():
    """
    Plotly ile daha detaylı bir Türkiye haritası çizer (scatter mapbox kullanarak).
    """
    import plotly.express as px
    import pandas as pd

    # Türkiye'nin önemli şehirleri ve koordinatları
    sehirler_data = {
        'Şehir': ['İstanbul', 'Ankara', 'İzmir', 'Antalya', 'Bursa', 'Adana',
                  'Gaziantep', 'Konya', 'Diyarbakır', 'Trabzon', 'Erzurum',
                  'Van', 'Samsun', 'Kayseri', 'Eskişehir', 'Malatya', 'Mersin',
                  'Denizli', 'Şanlıurfa', 'Mardin'],
        'Enlem': [41.0082, 39.9334, 38.4237, 36.8969, 40.1826, 37.0000,
                  37.0662, 37.8667, 37.9144, 41.0015, 39.9000, 38.4891,
                  41.2867, 38.7205, 39.7767, 38.3552, 36.8121, 37.7765,
                  37.1591, 37.3122],
        'Boylam': [28.9784, 32.8597, 27.1428, 30.7133, 29.0665, 35.3213,
                   37.3833, 32.4833, 40.2306, 39.7178, 41.2700, 43.4089,
                   36.3300, 35.4826, 30.5206, 38.3095, 34.6415, 29.0864,
                   38.7969, 40.7245],
        'Nüfus': [15840000, 5747000, 4425000, 2619000, 3147000, 2258000,
                  2101000, 2232000, 1783000, 811000, 762000, 1136000,
                  1371000, 1421000, 888000, 803000, 1891000, 1040000,
                  2170000, 866000]
    }

    df = pd.DataFrame(sehirler_data)

    fig = px.scatter_mapbox(df,
                            lat="Enlem",
                            lon="Boylam",
                            hover_name="Şehir",
                            hover_data={"Nüfus": ':,', "Enlem": False, "Boylam": False},
                            size="Nüfus",
                            color="Nüfus",
                            color_continuous_scale="Viridis",
                            size_max=30,
                            zoom=5,
                            height=700,
                            width=1000)

    fig.update_layout(
        mapbox_style="open-street-map",
        title="Türkiye Şehirler Haritası - Nüfus Bazlı",
        mapbox=dict(
            center=dict(lat=39.0, lon=35.0),
            zoom=5
        )
    )

    fig.write_html("turkey_map_cities.html")
    print("✓ Şehir haritası 'turkey_map_cities.html' olarak kaydedildi")
    fig.show()


if __name__ == "__main__":
    print("=" * 60)
    print("TÜRKİYE HARİTASI GÖRSELLEŞTİRME")
    print("=" * 60)
    print()

    print("1. İnteraktif il haritası oluşturuluyor...")
    try:
        turkiye_haritasi_ciz()
    except Exception as e:
        print(f"Hata: {e}")
        print("Alternatif harita denenecek...")

    print("\n2. Basit koordinat haritası oluşturuluyor...")
    try:
        basit_harita_ciz()
    except Exception as e:
        print(f"Hata: {e}")

    print("\n3. Detaylı şehir haritası oluşturuluyor...")
    try:
        detayli_harita_ciz()
    except Exception as e:
        print(f"Hata: {e}")

    print("\n" + "=" * 60)
    print("Haritalar oluşturuldu!")
    print("=" * 60)

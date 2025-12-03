#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Türkiye Haritası - Daha Görsel Yaklaşım
Screenshot için optimize edilmiş harita
"""

import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import Polygon
import numpy as np

# Türkiye'nin basitleştirilmiş koordinatları (ana kıyı hatları ve sınırlar)
turkey_outline = np.array([
    [26.0, 36.0], [27.0, 36.5], [28.0, 37.0], [29.0, 36.7],
    [30.0, 36.5], [31.5, 36.3], [32.5, 36.0], [33.5, 36.0],
    [34.5, 36.2], [35.5, 36.5], [36.0, 36.0], [36.2, 36.2],
    [36.0, 36.8], [36.5, 37.0], [38.0, 37.5], [39.0, 38.0],
    [40.0, 38.5], [41.0, 39.0], [42.0, 39.5], [43.0, 40.0],
    [44.0, 39.5], [44.5, 39.0], [44.0, 38.5], [43.5, 38.0],
    [43.0, 37.5], [42.5, 37.0], [42.0, 37.0], [41.5, 37.5],
    [41.0, 38.0], [40.5, 39.0], [40.0, 40.0], [39.5, 41.0],
    [40.0, 41.5], [41.0, 42.0], [41.5, 42.0], [42.0, 41.5],
    [42.5, 41.0], [43.0, 40.8], [43.5, 41.0], [44.0, 41.2],
    [44.5, 41.0], [44.8, 40.5], [44.5, 40.0], [44.0, 39.8],
    [43.5, 40.2], [43.0, 40.5], [42.5, 41.0], [42.0, 41.3],
    [41.5, 41.5], [41.0, 41.8], [40.5, 42.0], [40.0, 42.0],
    [39.0, 41.8], [38.0, 41.5], [37.0, 41.3], [36.0, 41.0],
    [35.0, 41.2], [34.0, 41.5], [33.0, 42.0], [32.0, 42.0],
    [31.0, 41.8], [30.0, 41.5], [29.5, 41.2], [29.0, 41.0],
    [28.5, 41.2], [28.0, 41.5], [27.5, 41.3], [27.0, 41.0],
    [26.5, 40.5], [26.3, 40.0], [26.2, 39.5], [26.0, 39.0],
    [26.5, 38.5], [27.0, 38.3], [27.5, 38.5], [28.0, 39.0],
    [28.5, 39.5], [29.0, 40.0], [29.5, 40.5], [30.0, 40.8],
    [29.5, 40.5], [29.0, 40.2], [28.5, 40.0], [28.0, 40.2],
    [27.5, 40.0], [27.0, 39.5], [26.5, 39.0], [26.2, 38.5],
    [26.0, 38.0], [26.2, 37.5], [26.5, 37.0], [26.0, 36.5],
    [26.0, 36.0]
])

# Şehirler ve koordinatları
cities = {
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
    'Eskişehir': (39.7767, 30.5206),
    'Malatya': (38.3552, 38.3095),
    'Mersin': (36.8121, 34.6415),
    'Denizli': (37.7765, 29.0864),
    'Şanlıurfa': (37.1591, 38.7969),
    'Mardin': (37.3122, 40.7245)
}

def create_turkey_map():
    """Gelişmiş Türkiye haritası oluştur"""

    # Figür oluştur
    fig, ax = plt.subplots(figsize=(20, 14))
    fig.patch.set_facecolor('#e8f4f8')
    ax.set_facecolor('#cce7f0')

    # Türkiye ana hatları
    poly = Polygon(turkey_outline,
                   facecolor='#90EE90',
                   edgecolor='#2F4F2F',
                   linewidth=3,
                   alpha=0.8)
    ax.add_patch(poly)

    # Şehirleri işaretle
    for city, (lat, lon) in cities.items():
        # Şehir noktası
        ax.scatter(lon, lat, s=500, c='red', alpha=0.7,
                  edgecolors='darkred', linewidth=2, zorder=5)

        # Şehir ismi
        ax.annotate(city, (lon, lat),
                   xytext=(8, 8),
                   textcoords='offset points',
                   fontsize=14,
                   fontweight='bold',
                   bbox=dict(boxstyle='round,pad=0.5',
                           facecolor='yellow',
                           edgecolor='black',
                           alpha=0.8),
                   zorder=6)

    # Başlık ve etiketler
    ax.set_xlabel('Boylam (°)', fontsize=16, fontweight='bold')
    ax.set_ylabel('Enlem (°)', fontsize=16, fontweight='bold')
    ax.set_title('TÜRKİYE CUMHURİYETİ HARİTASI\n20 Önemli Şehir',
                fontsize=24, fontweight='bold', pad=20)

    # Grid
    ax.grid(True, alpha=0.3, linestyle='--', linewidth=0.5)

    # Sınırlar
    ax.set_xlim(25.5, 45)
    ax.set_ylim(35.5, 42.5)

    # Aspect ratio
    ax.set_aspect('equal')

    # Lejant
    legend_elements = [
        patches.Patch(facecolor='#90EE90', edgecolor='#2F4F2F', label='Türkiye'),
        plt.scatter([], [], s=200, c='red', edgecolors='darkred', label='Şehirler')
    ]
    ax.legend(handles=legend_elements, loc='upper left', fontsize=14)

    plt.tight_layout()

    # Kaydet
    plt.savefig('turkey_map_detailed.png', dpi=300, bbox_inches='tight',
                facecolor=fig.get_facecolor())
    print("✓ Detaylı harita 'turkey_map_detailed.png' olarak kaydedildi")

    return fig

def create_turkey_regions():
    """Bölgeler bazında Türkiye haritası"""

    fig, ax = plt.subplots(figsize=(18, 12))

    # Bölgeler ve renkleri
    regions = {
        'Marmara': {'color': '#FF6B6B', 'cities': ['İstanbul', 'Bursa', 'Eskişehir']},
        'Ege': {'color': '#4ECDC4', 'cities': ['İzmir', 'Denizli']},
        'Akdeniz': {'color': '#FFE66D', 'cities': ['Antalya', 'Adana', 'Mersin']},
        'İç Anadolu': {'color': '#95E1D3', 'cities': ['Ankara', 'Konya', 'Kayseri']},
        'Karadeniz': {'color': '#A8E6CF', 'cities': ['Trabzon', 'Samsun']},
        'Doğu Anadolu': {'color': '#C7CEEA', 'cities': ['Erzurum', 'Van', 'Malatya']},
        'Güneydoğu': {'color': '#FFDAC1', 'cities': ['Gaziantep', 'Diyarbakır', 'Şanlıurfa', 'Mardin']}
    }

    # Türkiye haritası tabanı
    poly = Polygon(turkey_outline,
                   facecolor='lightgray',
                   edgecolor='black',
                   linewidth=3,
                   alpha=0.3)
    ax.add_patch(poly)

    # Şehirleri bölgelere göre işaretle
    for region, data in regions.items():
        region_cities = [(city, cities[city]) for city in data['cities'] if city in cities]

        for city, (lat, lon) in region_cities:
            ax.scatter(lon, lat, s=600, c=data['color'],
                      alpha=0.8, edgecolors='black', linewidth=2.5, zorder=5)
            ax.annotate(city, (lon, lat),
                       xytext=(10, 10),
                       textcoords='offset points',
                       fontsize=13,
                       fontweight='bold',
                       bbox=dict(boxstyle='round,pad=0.6',
                               facecolor='white',
                               edgecolor=data['color'],
                               linewidth=2,
                               alpha=0.9),
                       zorder=6)

    # Lejant
    legend_elements = [patches.Patch(facecolor=data['color'],
                                     edgecolor='black',
                                     label=region)
                      for region, data in regions.items()]
    ax.legend(handles=legend_elements, loc='upper left',
             fontsize=13, title='Bölgeler', title_fontsize=14)

    ax.set_xlabel('Boylam (°)', fontsize=15, fontweight='bold')
    ax.set_ylabel('Enlem (°)', fontsize=15, fontweight='bold')
    ax.set_title('TÜRKİYE - BÖLGELER VE ŞEHİRLER',
                fontsize=22, fontweight='bold', pad=20)

    ax.grid(True, alpha=0.3, linestyle='--')
    ax.set_xlim(25.5, 45)
    ax.set_ylim(35.5, 42.5)
    ax.set_aspect('equal')

    plt.tight_layout()
    plt.savefig('turkey_map_regions.png', dpi=300, bbox_inches='tight')
    print("✓ Bölge haritası 'turkey_map_regions.png' olarak kaydedildi")

    return fig

if __name__ == "__main__":
    print("=" * 70)
    print("TÜRKİYE HARİTASI GÖRSELLEŞTİRME - GELİŞMİŞ VERSİYON")
    print("=" * 70)
    print()

    print("1. Detaylı Türkiye haritası oluşturuluyor...")
    fig1 = create_turkey_map()
    plt.close(fig1)

    print("\n2. Bölgesel Türkiye haritası oluşturuluyor...")
    fig2 = create_turkey_regions()
    plt.close(fig2)

    print("\n" + "=" * 70)
    print("Haritalar başarıyla oluşturuldu!")
    print("- turkey_map_detailed.png")
    print("- turkey_map_regions.png")
    print("=" * 70)

# IEEE 14 Baralı Sistemde N-1 Güvenlik Analizi

Gebze Teknik Üniversitesi, Elektronik Mühendisliği, Lisans Bitirme Çalışması II

**Elektrik İletim Şebekelerinde Arıza Senaryolarının Modellenmesi ve Risk Analizi**

Hazırlayanlar: Emre Koyakbaşı, Mert Cünlü
Danışman: Doç. Dr. Tuba GÖZEL

## Araç ne yapıyor?

`n1_analysis.py`, PyPSA ve Streamlit ile yazılmış web arayüzlü bir N-1 analiz aracıdır.

- Şebeke; bara, jeneratör, yük, hat, transformatör ve şönt tablolarıyla tanımlanır.
- Her hat ve transformatör sırayla devre dışı bırakılır, yük akışı yeniden çözülür.
- Jeneratörlerin reaktif güç sınırları uygulanır (PV→PQ geçişi).
- Yüklenme ve gerilim ihlalleri, ayrılan baralar ve çözümsüz durumlar raporlanır.
- IEEE 14 baralı sistem hazır gelir ve PowerWorld Simulator sonuçlarıyla karşılaştırılır.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `n1_analysis.py` | N-1 analiz aracı (Bitirme Çalışması II) |
| `busanalysis.py` | İlk IEEE 14 modeli, taban durum yük akışı (Bitirme Çalışması I) |
| `n_1.py` | İlk modelde N-1 taraması (Bitirme Çalışması I) |
| `requirements.txt` | Gerekli Python paketleri |

## Kurulum ve çalıştırma

Python 3.13 ile denenmiştir.

```bash
pip install -r requirements.txt
streamlit run n1_analysis.py
```

Araç tarayıcıda açılır. IEEE 14 sistemi için "Hazır sistem" listesinden **IEEE 14 Bara** seçilir, **Sistemi Yükle** ve ardından **N-1 Analizini Çalıştır** düğmelerine basılır.

## Hazır IEEE 14 sistemi

Hazır sistem, tezdeki S4 (düşük üretim) senaryosudur: yükler standart değerin 1,2 katı, G2 = 40 MW, G3 = 10 MW, G6 = 5 MW, G8 = 5 MW. Hat limitleri (50, 100 ve 200 MVA) çalışmanın kabulüdür; standart veri setinde limit yoktur.

| Açılan eleman | En yüksek yüklenme (%) | En düşük gerilim (p.u.) |
|---|---|---|
| Yok (N-0) | 91,71 | 1,010 |
| Hat 1–2 | Çözümsüz | Çözümsüz |
| Hat 1–5 | 139,95 | 0,956 |
| Hat 2–3 | 115,96 | 0,890 |
| Trafo 5–6 | 140,58 | 0,916 |

## Bitirme Çalışması I kodları hakkında

`busanalysis.py` ve `n_1.py` ilk modelin özgün hâlidir. Bu modelde jeneratörlere `control="PV"` tanımı verilmediği için gerilimler gerçekte olduğundan düşük çıkar ve altı açma yakınsamaz. Kodlar, tezde anlatılan model düzeltmesini göstermek için saklanmıştır; sonuç üretmek için kullanılmamalıdır.

## Sınırlılıklar

Araç yalnızca kararlı durum yük akışını inceler. Geçici hal kararlılığı, koruma koordinasyonu ve jeneratör açmaları arayüzde yer almaz.

## Veri kaynağı

IEEE 14 bus test case, University of Washington Power Systems Test Case Archive: https://labs.ece.uw.edu/pstca/pf14/ieee14cdf.txt

import pypsa
import pandas as pd
import numpy as np

print("======================================================")
print(" IEEE 14 ŞEBEKESİ N-1 RİSK ANALİZİ  ")
print("======================================================\n")

# =============================================================================
# 1. GERÇEK IEEE 14 ŞEBEKESİNİN KURULUMU (Sağlıklı Temel Model)
# =============================================================================
network = pypsa.Network()
S_base = 100
V_base = 138
Z_base = (V_base**2) / S_base

for i in range(1, 15):
    network.add("Bus", f"Bara_{i}", v_nom=V_base)

network.add("Generator", "Gen_1", bus="Bara_1", control="Slack")
network.add("Generator", "Gen_2", bus="Bara_2", p_set=40)
network.add("Generator", "Gen_3", bus="Bara_3", p_set=0)
network.add("Generator", "Gen_6", bus="Bara_6", p_set=0)
network.add("Generator", "Gen_8", bus="Bara_8", p_set=0)

loads = [(2, 21.7, 12.7), (3, 94.2, 19.0), (4, 47.8, -3.9), (5, 7.6, 1.6),
         (6, 11.2, 7.5), (9, 29.5, 16.6), (10, 9.0, 5.8), (11, 3.5, 1.8),
         (12, 6.1, 1.6), (13, 13.5, 5.8), (14, 14.9, 5.0)]
for bus_id, p, q in loads:
    network.add("Load", f"Yuk_{bus_id}", bus=f"Bara_{bus_id}", p_set=p, q_set=q)

lines = [(1, 2, 0.01938, 0.05917), (1, 5, 0.05403, 0.22304), (2, 3, 0.04699, 0.19797),
         (2, 4, 0.05811, 0.17632), (2, 5, 0.05695, 0.17388), (3, 4, 0.06701, 0.17103),
         (4, 5, 0.01335, 0.04211), (4, 7, 0.00000, 0.20912), (4, 9, 0.00000, 0.55618),
         (5, 6, 0.00000, 0.25202), (6, 11, 0.09498, 0.19890), (6, 12, 0.12291, 0.25581),
         (6, 13, 0.06615, 0.13027), (7, 8, 0.00000, 0.17615), (7, 9, 0.00000, 0.11001),
         (9, 10, 0.03181, 0.08450), (9, 14, 0.12711, 0.27038), (10, 11, 0.08205, 0.19207),
         (12, 13, 0.22092, 0.19988), (13, 14, 0.17093, 0.34802)]

for f, t, r_pu, x_pu in lines:
    network.add("Line", f"Hat_{f}_{t}", bus0=f"Bara_{f}", bus1=f"Bara_{t}",
                r=(r_pu * Z_base), x=(x_pu * Z_base), s_nom=300) # Tüm hat kapasiteleri 300 MVA

# =============================================================================
# 2. N-1 DÖNGÜSÜ (Simülasyon)
# =============================================================================
n1_sonuclari = []

# Sistemdeki her bir hattı sırayla test ediyoruz
for kopan_hat in network.lines.index:
    print(f"Simüle Ediliyor: {kopan_hat} devre dışı bırakıldı...")

    # Orijinal modeli bozmamak için şebekenin kopyasını alıyoruz
    n_test = network.copy()

    # Hattı koparıyoruz (Sistemden tamamen siliyoruz)
    n_test.remove("Line", kopan_hat)

    try:
        # Kopuk sistemde Yük Akışını çözmeyi deniyoruz
        n_test.pf()

        # Eğer sistem çökmediyse, kalan hatların yüklenme oranlarına bakıyoruz
        s_abs = np.sqrt(n_test.lines_t.p0.iloc[0]**2 + n_test.lines_t.q0.iloc[0]**2)
        yuklenme_yuzdesi = (s_abs / n_test.lines.s_nom) * 100

        max_yuklenme = yuklenme_yuzdesi.max() # Kalanlar arasında en çok yüklenen hattın yüzdesi
        darbogaz_hatti = yuklenme_yuzdesi.idxmax() # O en çok yüklenen hattın adı
        min_voltaj = n_test.buses_t.v_mag_pu.iloc[0].min() # Şebekedeki en düşük voltaj

        # %100'ü geçen hat varsa sistemi "Aşırı Yüklü" ilan ediyoruz
        durum = "Sorunsuz" if max_yuklenme <= 100 else "AŞIRI YÜKLENME"

        n1_sonuclari.append({
            "Kopan Hat (N-1)": kopan_hat,
            "Sistem Durumu": durum,
            "En Yüksek Yüklenme (%)": round(max_yuklenme, 2),
            "Darboğaz Hattı": darbogaz_hatti,
            "Min Bara Voltajı (pu)": round(min_voltaj, 4)
        })

    except Exception as e:
        # Eğer hattın kopması sistemi izole ettiyse veya matematiği çökerttiyse (Blackout)
        n1_sonuclari.append({
            "Kopan Hat (N-1)": kopan_hat,
            "Sistem Durumu": "SİSTEM İFLASI",
            "En Yüksek Yüklenme (%)": "-",
            "Darboğaz Hattı": "-",
            "Min Bara Voltajı (pu)": "-"
        })

# =============================================================================
# 3. SONUÇLARI PANDAS İLE TABLOLA VE EXCEL'E YAZ
# =============================================================================
df_n1 = pd.DataFrame(n1_sonuclari)

print("\n\n======================================================")
print("              N-1 RİSK ANALİZİ SONUÇLARI ")
print("======================================================")
print(df_n1.to_string(index=False))

excel_dosya = "IEEE14_N-1_Risk_Analizi.xlsx"
df_n1.to_excel(excel_dosya, index=False)
print(f"\nTüm N-1 analiz senaryoları başarıyla '{excel_dosya}' dosyasına kaydedildi.")

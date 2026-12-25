import pypsa
import pandas as pd
import numpy as np

# =============================================================================
# 1. GERÇEK IEEE 14 ŞEBEKESİNİ İNŞA ET
# =============================================================================
network = pypsa.Network()
S_base = 100 # MVA
V_base = 138 # kV
Z_base = (V_base**2) / S_base

# Baralar (Gerçek IEEE 14 baraları: Bara_1, Bara_2...)
for i in range(1, 15):
    network.add("Bus", f"Bara_{i}", v_nom=V_base)

# Jeneratörler
network.add("Generator", "Gen_1", bus="Bara_1", control="Slack")
network.add("Generator", "Gen_2", bus="Bara_2", p_set=40)
network.add("Generator", "Gen_3", bus="Bara_3", p_set=0)
network.add("Generator", "Gen_6", bus="Bara_6", p_set=0)
network.add("Generator", "Gen_8", bus="Bara_8", p_set=0)

# Yükler (internetteki verilerden çekilmiştir.)
# parametre biçimi (X. bara, Çekilen Aktif Güç P, Çekilen reaktif güç Q)
loads = [(2, 21.7, 12.7), (3, 94.2, 19.0), (4, 47.8, -3.9), (5, 7.6, 1.6),
         (6, 11.2, 7.5), (9, 29.5, 16.6), (10, 9.0, 5.8), (11, 3.5, 1.8),
         (12, 6.1, 1.6), (13, 13.5, 5.8), (14, 14.9, 5.0)]
for bus_id, p, q in loads:
    network.add("Load", f"Yuk_{bus_id}", bus=f"Bara_{bus_id}", p_set=p, q_set=q)

# Hatlar (internette verilen birbiriyle bağlantılı hatlar çekilmiştir.)
# parametre biçimi (başlangıç, bitiş,  hattın direnci R, hattın reaktansı X)
lines = [(1, 2, 0.01938, 0.05917), (1, 5, 0.05403, 0.22304), (2, 3, 0.04699, 0.19797),
         (2, 4, 0.05811, 0.17632), (2, 5, 0.05695, 0.17388), (3, 4, 0.06701, 0.17103),
         (4, 5, 0.01335, 0.04211), (4, 7, 0.00000, 0.20912), (4, 9, 0.00000, 0.55618),
         (5, 6, 0.00000, 0.25202), (6, 11, 0.09498, 0.19890), (6, 12, 0.12291, 0.25581),
         (6, 13, 0.06615, 0.13027), (7, 8, 0.00000, 0.17615), (7, 9, 0.00000, 0.11001),
         (9, 10, 0.03181, 0.08450), (9, 14, 0.12711, 0.27038), (10, 11, 0.08205, 0.19207),
         (12, 13, 0.22092, 0.19988), (13, 14, 0.17093, 0.34802)]
for f, t, r_pu, x_pu in lines:
    network.add("Line", f"Hat_{f}_{t}", bus0=f"Bara_{f}", bus1=f"Bara_{t}",
                r=(r_pu * Z_base), x=(x_pu * Z_base), s_nom=300)

# =============================================================================
# 2. YÜK AKIŞINI ÇALIŞTIR VE TABLOLARI OLUŞTUR
# =============================================================================
network.pf()

# Bara Tablosu
p_load_per_bus = network.loads_t.p.loc["now"].groupby(network.loads.bus).sum()
p_gen_per_bus = network.generators_t.p.loc["now"].groupby(network.generators.bus).sum()

df_bara = pd.DataFrame({
    'Bara No': network.buses.index,
    'V_bara (pu)': network.buses_t.v_mag_pu.loc["now"],
    'Delta (Derece)': np.degrees(network.buses_t.v_ang.loc["now"]),
    'P_load (MW)': p_load_per_bus.reindex(network.buses.index, fill_value=0),
    'P_gen (MW)': p_gen_per_bus.reindex(network.buses.index, fill_value=0)
}).round(4)

# Hat Tablosu
p_loss = (network.lines_t.p0.loc["now"] + network.lines_t.p1.loc["now"]).abs()
q_loss = (network.lines_t.q0.loc["now"] + network.lines_t.q1.loc["now"]).abs()
s_abs = np.sqrt(network.lines_t.p0.loc["now"]**2 + network.lines_t.q0.loc["now"]**2)
loading = (s_abs / network.lines.s_nom) * 100

df_hat = pd.DataFrame({
    'Hattın Başı': network.lines.bus0,
    'Hattın Sonu': network.lines.bus1,
    'P_loss (MW)': p_loss,
    'Q_loss (MVAr)': q_loss,
    '% Loading': loading
}).round(4)

# =============================================================================
# 3. KONSOLA YAZDIR
# =============================================================================
print("\n" + "="*50)
print("     GERÇEK IEEE 14 BARA ANALİZ SONUÇLARI ")
print("="*50)
print("\n--- BARA VERİLERİ (V, Delta, P) ---")
print(df_bara.to_string(index=False))

print("\n--- HAT VERİLERİ VE KAYIPLAR (P_loss, Q_loss, %MVA) ---")
print(df_hat.to_string(index=False))

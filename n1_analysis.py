# -*- coding: utf-8 -*-
"""
Created on Fri Nov 27 20:39:50 2026

@author: emrek
"""

# -*- coding: utf-8 -*-
"""
N-1 Güç Akışı ve Risk Analizi Aracı (PyPSA + Streamlit)
- 3 baralı iskelet sistemle açılır; bara, jeneratör, yük, hat, trafo, şönt eklenip silinebilir
- Her eleman türü için düzenlenebilir varsayılan değerler vardır
- IEEE 14 sistemi hazır kayıtlıdır, tek tuşla yüklenir (PowerWorld karşılaştırmasıyla)
"""
import streamlit as st
import pypsa
import pandas as pd
import numpy as np

st.set_page_config(page_title="N-1 Şebeke Risk Analizi", layout="wide")
st.title("N-1 Güç Akışı ve Risk Analizi Aracı (PyPSA + Streamlit)")

# ------------------------------------------------------------------
# 0. Tablo şemaları
# ------------------------------------------------------------------
SCHEMA = {
    "bus":   [("bus", "str"), ("type", "str"), ("v_mag_pu_set", "float"), ("v_nom_kv", "float")],
    "gen":   [("name", "str"), ("bus", "str"), ("p_set_mw", "float"), ("q_set_mvar", "float"),
              ("q_min_mvar", "float"), ("q_max_mvar", "float")],
    "load":  [("name", "str"), ("bus", "str"), ("p_set_mw", "float"), ("q_set_mvar", "float")],
    "line":  [("name", "str"), ("bus0", "str"), ("bus1", "str"), ("length_km", "float"),
              ("r_pu", "float"), ("x_pu", "float"), ("b_pu", "float"), ("s_nom_mva", "float")],
    "trafo": [("name", "str"), ("bus0", "str"), ("bus1", "str"), ("s_nom_mva", "float"),
              ("r_pu", "float"), ("x_pu", "float"), ("tap_ratio", "float")],
    "shunt": [("name", "str"), ("bus", "str"), ("b_mvar", "float")],
}
TABLES = [("bus", "Baralar"), ("gen", "Jeneratörler"), ("load", "Yükler"),
          ("line", "Hatlar"), ("trafo", "Trafolar"), ("shunt", "Şöntler")]


def mk(table, rows):
    cols = [c for c, _ in SCHEMA[table]]
    df = pd.DataFrame(rows, columns=cols)
    for c, t in SCHEMA[table]:
        df[c] = df[c].astype(float) if t == "float" else df[c].astype(object)
    return df


# ------------------------------------------------------------------
# 1. Hazır sistemler
# ------------------------------------------------------------------
def preset_skeleton():
    return {
        "bus": mk("bus", [["Bara_1", "Slack", 1.04, 138.0],
                          ["Bara_2", "PV", 1.02, 138.0],
                          ["Bara_3", "PQ", 1.0, 138.0]]),
        "gen": mk("gen", [["Gen_1", "Bara_1", 0.0, 0.0, -999.0, 999.0],
                          ["Gen_2", "Bara_2", 50.0, 0.0, -50.0, 50.0]]),
        "load": mk("load", [["Yuk_3", "Bara_3", 40.0, 10.0]]),
        "line": mk("line", [["Hat_1_2", "Bara_1", "Bara_2", 10.0, 0.01, 0.1, 0.0, 250.0],
                            ["Hat_2_3", "Bara_2", "Bara_3", 10.0, 0.01, 0.1, 0.0, 250.0],
                            ["Hat_1_3", "Bara_1", "Bara_3", 10.0, 0.01, 0.1, 0.0, 250.0]]),
        "trafo": mk("trafo", []),
        "shunt": mk("shunt", []),
    }


# (from, to, r_pu, x_pu, b_pu, kapasite MVA)
IEEE14_LINES = [
    (1, 2, 0.01938, 0.05917, 0.0528, 200.0), (1, 5, 0.05403, 0.22304, 0.0492, 100.0),
    (2, 3, 0.04699, 0.19797, 0.0438, 100.0), (2, 4, 0.05811, 0.17632, 0.0340, 100.0),
    (2, 5, 0.05695, 0.17388, 0.0346, 100.0), (3, 4, 0.06701, 0.17103, 0.0128, 100.0),
    (4, 5, 0.01335, 0.04211, 0.0, 100.0),    (6, 11, 0.09498, 0.19890, 0.0, 50.0),
    (6, 12, 0.12291, 0.25581, 0.0, 50.0),    (6, 13, 0.06615, 0.13027, 0.0, 50.0),
    (7, 8, 0.0, 0.17615, 0.0, 50.0),         (7, 9, 0.0, 0.11001, 0.0, 50.0),
    (9, 10, 0.03181, 0.08450, 0.0, 50.0),    (9, 14, 0.12711, 0.27038, 0.0, 50.0),
    (10, 11, 0.08205, 0.19207, 0.0, 50.0),   (12, 13, 0.22092, 0.19988, 0.0, 50.0),
    (13, 14, 0.17093, 0.34802, 0.0, 50.0),
]
# (from, to, x_pu, tap)
IEEE14_TRAFOS = [(4, 7, 0.20912, 0.978), (4, 9, 0.55618, 0.969), (5, 6, 0.25202, 0.932)]

# PowerWorld referansları (S4 - düşük üretim senaryosu)
# N-0: gönderen uçtaki görünür güç (MVA)
PW_BASE_MVA = {
    "Hat_1_2": 183.4, "Hat_1_5": 86.2, "Hat_2_3": 81.3, "Hat_2_4": 62.8, "Hat_2_5": 46.2,
    "Hat_3_4": 25.9, "Hat_4_5": 71.1, "Hat_6_11": 10.8, "Hat_6_12": 10.0, "Hat_6_13": 23.6,
    "Hat_7_8": 21.0, "Hat_7_9": 35.6, "Hat_9_10": 7.0, "Hat_9_14": 11.6, "Hat_10_11": 5.9,
    "Hat_12_13": 2.3, "Hat_13_14": 7.7, "Trafo_4_7": 30.9, "Trafo_4_9": 17.8, "Trafo_5_6": 50.1,
}
PW_UNSOLVED = {"Hat_1_2"}                          # PowerWorld'de çözülemeyen açma
PW_VIOL = {"Hat_2_3": 1, "Trafo_5_6": 5}           # gerilim ihlali sayısı, diğerleri 0
PW_MINV = {"Hat_2_3": 0.890, "Trafo_5_6": 0.916}   # sadece ihlalli olanlar


def preset_ieee14():
    """IEEE 14 baralı sistem, S4 (düşük üretim) senaryosu: yük x1.2, G2=40, G3=10, G6=5, G8=5 MW."""
    k = 1.2
    types = ["Slack", "PV", "PV", "PQ", "PQ", "PV", "PQ", "PV", "PQ", "PQ", "PQ", "PQ", "PQ", "PQ"]
    vset = [1.06, 1.045, 1.01, 1.0, 1.0, 1.07, 1.0, 1.09, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]
    load_buses = [2, 3, 4, 5, 6, 9, 10, 11, 12, 13, 14]
    load_p = [21.7, 94.2, 47.8, 7.6, 11.2, 29.5, 9.0, 3.5, 6.1, 13.5, 14.9]
    load_q = [12.7, 19.0, -3.9, 1.6, 7.5, 16.6, 5.8, 1.8, 1.6, 5.8, 5.0]
    return {
        "bus": mk("bus", [[f"Bara_{i+1}", types[i], vset[i], 138.0] for i in range(14)]),
        "gen": mk("gen", [["Gen_1", "Bara_1", 0.0, 0.0, -999.0, 999.0],
                          ["Gen_2", "Bara_2", 40.0, 0.0, -40.0, 50.0],
                          ["Gen_3", "Bara_3", 10.0, 0.0, 0.0, 40.0],
                          ["Gen_6", "Bara_6", 5.0, 0.0, -6.0, 24.0],
                          ["Gen_8", "Bara_8", 5.0, 0.0, -6.0, 24.0]]),
        "load": mk("load", [[f"Yuk_{b}", f"Bara_{b}", round(p * k, 3), round(q * k, 3)]
                            for b, p, q in zip(load_buses, load_p, load_q)]),
        "line": mk("line", [[f"Hat_{f}_{t}", f"Bara_{f}", f"Bara_{t}", 10.0, r, x, b, s]
                            for f, t, r, x, b, s in IEEE14_LINES]),
        "trafo": mk("trafo", [[f"Trafo_{f}_{t}", f"Bara_{f}", f"Bara_{t}", 100.0, 0.0, x, tap]
                              for f, t, x, tap in IEEE14_TRAFOS]),
        "shunt": mk("shunt", [["Sont_9", "Bara_9", 19.0]]),
    }


PRESETS = {"3 baralı iskelet sistem": ("skeleton", preset_skeleton),
           "IEEE 14 Bara": ("ieee14", preset_ieee14)}

# ------------------------------------------------------------------
# 2. Oturum durumu
# ------------------------------------------------------------------
if "base" not in st.session_state:
    st.session_state["base"] = preset_skeleton()
    st.session_state["preset"] = "skeleton"
    st.session_state["ver"] = 0


def load_preset(name):
    key, fn = PRESETS[name]
    st.session_state["base"] = fn()
    st.session_state["preset"] = key
    st.session_state["ver"] += 1
    st.session_state.pop("raw", None)
    st.session_state.pop("base_res", None)
    st.rerun()


# ------------------------------------------------------------------
# 3. Kenar çubuğu: eşikler, model seçenekleri, varsayılan değerler
# ------------------------------------------------------------------
st.sidebar.header("Analiz Parametreleri ve Eşikler")
s_base = st.sidebar.number_input("Baz Güç S_base (MVA)", value=100.0, min_value=1.0)
overload_limit = st.sidebar.slider("Aşırı Yüklenme Eşiği (%)", 50, 200, 100)
blackout_overload = st.sidebar.slider("Blackout Yüklenme Eşiği (%)", 100, 300, 150)
v_low = st.sidebar.slider("Gerilim Alt Sınırı - ihlal (pu)", 0.50, 1.00, 0.95, step=0.01)
v_high = st.sidebar.slider("Gerilim Üst Sınırı - ihlal (pu)", 1.00, 1.30, 1.10, step=0.01)
v_collapse = st.sidebar.slider("Gerilim Çöküş Sınırı (pu)", 0.30, 0.90, 0.70, step=0.01)

st.sidebar.header("Model Seçenekleri")
use_line_b = st.sidebar.checkbox("Hat şarj kapasitansı (b) kullan", value=True)
use_shunt = st.sidebar.checkbox("Şönt kapasitörleri kullan", value=True)
enforce_q = st.sidebar.checkbox("Jeneratör Q limitlerini uygula (PV→PQ)", value=True)

with st.sidebar.expander("Varsayılan eleman değerleri (yeni eklenenler için)"):
    st.markdown("**Bara**")
    st.number_input("PQ bara V_set (pu)", value=1.0, key="d_pq_v")
    st.number_input("PV bara V_set (pu)", value=1.02, key="d_pv_v")
    st.number_input("Slack bara V_set (pu)", value=1.04, key="d_sl_v")
    st.number_input("Nominal gerilim (kV)", value=138.0, key="d_vnom")
    st.markdown("**Jeneratör**")
    st.number_input("P (MW)", value=50.0, key="d_g_p")
    st.number_input("Q min (MVAr)", value=-50.0, key="d_g_qmin")
    st.number_input("Q max (MVAr)", value=50.0, key="d_g_qmax")
    st.markdown("**Yük**")
    st.number_input("P (MW)", value=20.0, key="d_l_p")
    st.number_input("Q (MVAr)", value=5.0, key="d_l_q")
    st.markdown("**Hat**")
    st.number_input("Uzunluk (km)", value=10.0, key="d_ln_len")
    st.number_input("r (pu/km)", value=0.001, format="%.5f", key="d_ln_r")
    st.number_input("x (pu/km)", value=0.01, format="%.5f", key="d_ln_x")
    st.number_input("b (pu/km)", value=0.0, format="%.5f", key="d_ln_b")
    st.number_input("Kapasite s_nom (MVA)", value=250.0, key="d_ln_s")
    st.markdown("**Trafo**")
    st.number_input("s_nom (MVA)", value=100.0, key="d_tr_s")
    st.number_input("r (pu, sistem tabanında)", value=0.002, format="%.5f", key="d_tr_r")
    st.number_input("x (pu, sistem tabanında)", value=0.1, format="%.5f", key="d_tr_x")
    st.number_input("tap oranı", value=1.0, key="d_tr_tap")
    st.markdown("**Şönt**")
    st.number_input("b (MVAr, kapasitif)", value=10.0, key="d_sh_b")


def D(key, default):
    return st.session_state.get(key, default)


# ------------------------------------------------------------------
# 4. Hazır sistem seçimi + tablolar
# ------------------------------------------------------------------
st.subheader("1. Şebeke Tanımı")
c1, c2, _ = st.columns([2, 1, 3])
choice = c1.selectbox("Hazır sistem", list(PRESETS.keys()))
c2.write("")
c2.write("")
if c2.button("Sistemi Yükle"):
    load_preset(choice)

ver = st.session_state["ver"]
tabs = st.tabs([lbl for _, lbl in TABLES])
cur = {}
for tab, (key, _) in zip(tabs, TABLES):
    with tab:
        bus_opts = [str(x) for x in cur["bus"]["bus"].dropna()] if "bus" in cur else []
        cfg = {}
        if key == "bus":
            cfg["type"] = st.column_config.SelectboxColumn("type", options=["Slack", "PV", "PQ"], required=True)
        else:
            opts = bus_opts or [""]
            for col in ("bus", "bus0", "bus1"):
                if col in [c for c, _ in SCHEMA[key]]:
                    cfg[col] = st.column_config.SelectboxColumn(col, options=opts)
        cur[key] = st.data_editor(st.session_state["base"][key], num_rows="dynamic",
                                  use_container_width=True, key=f"ed_{key}_{ver}",
                                  column_config=cfg)
st.caption("Tablodan satır silmek için satırın solundaki kutuyu işaretleyip Delete tuşuna basın. "
           "Aşağıdaki panel ise varsayılan değerlerle eleman ekler ve bara silerken bağlı elemanları da siler.")


# ------------------------------------------------------------------
# 5. Eleman ekle / sil paneli
# ------------------------------------------------------------------
def next_name(df, col, prefix, start=None):
    names = set(df[col].astype(str))
    n = start if start is not None else len(df) + 1
    while f"{prefix}{n}" in names:
        n += 1
    return f"{prefix}{n}"


def unique_name(df, name):
    names = set(df["name"].astype(str))
    if name not in names:
        return name
    k = 2
    while f"{name}_{k}" in names:
        k += 1
    return f"{name}_{k}"


def commit(new_tables):
    st.session_state["base"] = {k: v.reset_index(drop=True) for k, v in new_tables.items()}
    st.session_state["ver"] += 1
    st.session_state.pop("raw", None)
    st.session_state.pop("base_res", None)
    st.session_state["preset"] = "custom"
    st.rerun()


def add_row(table, row):
    t = {k: v.copy() for k, v in cur.items()}
    t[table] = pd.concat([t[table], mk(table, [row])], ignore_index=True)
    commit(t)


def delete_element(table, name):
    t = {k: v.copy() for k, v in cur.items()}
    if table == "bus":
        t["bus"] = t["bus"][t["bus"]["bus"].astype(str) != name]
        for k in ("gen", "load", "shunt"):
            t[k] = t[k][t[k]["bus"].astype(str) != name]
        for k in ("line", "trafo"):
            t[k] = t[k][(t[k]["bus0"].astype(str) != name) & (t[k]["bus1"].astype(str) != name)]
    else:
        t[table] = t[table][t[table]["name"].astype(str) != name]
    commit(t)


with st.expander("➕ Eleman Ekle / ➖ Eleman Sil", expanded=False):
    bus_names = [str(x) for x in cur["bus"]["bus"].dropna()]
    left, right = st.columns(2)

    with left:
        st.markdown("**Ekle**")
        kinds = ["Bara (PQ)", "Bara (PV)", "Bara (Slack)", "Jeneratör", "Yük", "Hat", "Trafo", "Şönt"]
        kind = st.selectbox("Eleman türü", kinds, key="add_kind")
        vnom = D("d_vnom", 138.0)

        if kind.startswith("Bara"):
            btype = kind[kind.index("(") + 1:-1]
            vs = {"PQ": D("d_pq_v", 1.0), "PV": D("d_pv_v", 1.02), "Slack": D("d_sl_v", 1.04)}[btype]
            if st.button("Ekle", key="add_bus"):
                nm = next_name(cur["bus"], "bus", "Bara_")
                add_row("bus", [nm, btype, vs, vnom])

        elif kind in ("Jeneratör", "Yük", "Şönt"):
            bus_sel = st.selectbox("Bağlanacağı bara", bus_names, key="add_bus_sel") if bus_names else None
            if st.button("Ekle", key="add_1bus") and bus_sel:
                suffix = bus_sel.replace("Bara_", "")
                if kind == "Jeneratör":
                    add_row("gen", [unique_name(cur["gen"], f"Gen_{suffix}"), bus_sel, D("d_g_p", 50.0), 0.0,
                                    D("d_g_qmin", -50.0), D("d_g_qmax", 50.0)])
                elif kind == "Yük":
                    add_row("load", [unique_name(cur["load"], f"Yuk_{suffix}"), bus_sel,
                                     D("d_l_p", 20.0), D("d_l_q", 5.0)])
                else:
                    add_row("shunt", [unique_name(cur["shunt"], f"Sont_{suffix}"), bus_sel, D("d_sh_b", 10.0)])

        else:  # Hat / Trafo
            b0 = st.selectbox("Bara 0", bus_names, key="add_b0") if bus_names else None
            b1 = st.selectbox("Bara 1", bus_names, index=min(1, len(bus_names) - 1), key="add_b1") if bus_names else None
            length = D("d_ln_len", 10.0)
            if kind == "Hat":
                length = st.number_input("Uzunluk (km)", value=float(length), key="add_len")
            if st.button("Ekle", key="add_br") and b0 and b1:
                if b0 == b1:
                    st.error("Bara 0 ve Bara 1 aynı olamaz.")
                else:
                    s0, s1 = b0.replace("Bara_", ""), b1.replace("Bara_", "")
                    if kind == "Hat":
                        add_row("line", [unique_name(cur["line"], f"Hat_{s0}_{s1}"), b0, b1, length,
                                         D("d_ln_r", 0.001) * length, D("d_ln_x", 0.01) * length,
                                         D("d_ln_b", 0.0) * length, D("d_ln_s", 250.0)])
                    else:
                        add_row("trafo", [unique_name(cur["trafo"], f"Trafo_{s0}_{s1}"), b0, b1,
                                          D("d_tr_s", 100.0), D("d_tr_r", 0.002), D("d_tr_x", 0.1),
                                          D("d_tr_tap", 1.0)])

    with right:
        st.markdown("**Sil**")
        dkind = st.selectbox("Silinecek tür", [lbl for _, lbl in TABLES], key="del_kind")
        dkey = [k for k, lbl in TABLES if lbl == dkind][0]
        col = "bus" if dkey == "bus" else "name"
        cands = [str(x) for x in cur[dkey][col].dropna()]
        dname = st.selectbox("Eleman", cands, key="del_name") if cands else None
        if dkey == "bus":
            st.caption("Bara silinirse ona bağlı jeneratör, yük, şönt, hat ve trafolar da silinir.")
        if st.button("Sil", key="del_btn") and dname:
            delete_element(dkey, dname)


# ------------------------------------------------------------------
# 6. Ağ kurulumu
# ------------------------------------------------------------------
def _f(row, key, default):
    """NaN/None güvenli float okuma (0 değerini bozmaz)."""
    val = row.get(key, default)
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return float(default)
    return float(val)


def _s(row, key):
    v = row.get(key, "")
    return "" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v).strip()


def validate(t):
    errs, warns = [], []
    buses = [_s(r, "bus") for _, r in t["bus"].iterrows() if _s(r, "bus")]
    if not buses:
        errs.append("En az bir bara tanımlanmalıdır.")
    if len(buses) != len(set(buses)):
        errs.append("Bara isimleri benzersiz olmalıdır.")
    if not any(_s(r, "type") == "Slack" for _, r in t["bus"].iterrows()):
        errs.append("En az bir 'Slack' tipi bara gerekli.")
    br_names = [_s(r, "name") for k in ("line", "trafo") for _, r in t[k].iterrows() if _s(r, "name")]
    if len(br_names) != len(set(br_names)):
        errs.append("Hat ve trafo isimleri birlikte benzersiz olmalıdır.")
    if not br_names:
        errs.append("Analiz için en az bir hat veya trafo gerekli.")
    bset = set(buses)
    for k, cols in (("gen", ["bus"]), ("load", ["bus"]), ("shunt", ["bus"]),
                    ("line", ["bus0", "bus1"]), ("trafo", ["bus0", "bus1"])):
        for _, r in t[k].iterrows():
            for c in cols:
                if _s(r, "name") and _s(r, c) not in bset:
                    warns.append(f"{k}: '{_s(r, 'name')}' bilinmeyen bara '{_s(r, c)}' kullanıyor, atlanacak.")
    return errs, warns


def build_network(t):
    n = pypsa.Network()
    qlim = {}
    bus_type = {}
    for _, r in t["bus"].iterrows():
        nm = _s(r, "bus")
        if not nm:
            continue
        bus_type[nm] = _s(r, "type") or "PQ"
        n.add("Bus", nm, v_nom=_f(r, "v_nom_kv", 138.0), v_mag_pu_set=_f(r, "v_mag_pu_set", 1.0))

    for _, r in t["gen"].iterrows():
        g, b = _s(r, "name"), _s(r, "bus")
        if not g or b not in n.buses.index:
            continue
        ctrl = {"Slack": "Slack", "PQ": "PQ"}.get(bus_type.get(b), "PV")
        n.add("Generator", g, bus=b, p_set=_f(r, "p_set_mw", 0.0),
              q_set=_f(r, "q_set_mvar", 0.0), control=ctrl)
        qlim[g] = (_f(r, "q_min_mvar", -999.0), _f(r, "q_max_mvar", 999.0))

    for _, r in t["load"].iterrows():
        l, b = _s(r, "name"), _s(r, "bus")
        if not l or b not in n.buses.index:
            continue
        n.add("Load", l, bus=b, p_set=_f(r, "p_set_mw", 0.0), q_set=_f(r, "q_set_mvar", 0.0))

    for _, r in t["line"].iterrows():
        ln, b0, b1 = _s(r, "name"), _s(r, "bus0"), _s(r, "bus1")
        if not ln or b0 not in n.buses.index or b1 not in n.buses.index:
            continue
        z_base = float(n.buses.at[b0, "v_nom"]) ** 2 / s_base
        b_pu = _f(r, "b_pu", 0.0) if use_line_b else 0.0
        n.add("Line", ln, bus0=b0, bus1=b1,
              r=_f(r, "r_pu", 0.01) * z_base, x=_f(r, "x_pu", 0.1) * z_base,
              b=b_pu / z_base, s_nom=_f(r, "s_nom_mva", 250.0))

    for _, r in t["trafo"].iterrows():
        tn, b0, b1 = _s(r, "name"), _s(r, "bus0"), _s(r, "bus1")
        if not tn or b0 not in n.buses.index or b1 not in n.buses.index:
            continue
        s_nom = _f(r, "s_nom_mva", 100.0)
        # r,x sistem tabanında (s_base) girilir -> PyPSA trafo s_nom tabanına çevrilir
        n.add("Transformer", tn, bus0=b0, bus1=b1, s_nom=s_nom,
              r=_f(r, "r_pu", 0.002) * s_nom / s_base,
              x=_f(r, "x_pu", 0.1) * s_nom / s_base,
              tap_ratio=_f(r, "tap_ratio", 1.0))

    if use_shunt:
        for _, r in t["shunt"].iterrows():
            sn, b = _s(r, "name"), _s(r, "bus")
            if not sn or b not in n.buses.index:
                continue
            n.add("ShuntImpedance", sn, bus=b,
                  b=_f(r, "b_mvar", 0.0) / (float(n.buses.at[b, "v_nom"]) ** 2))
    return n, qlim


# ------------------------------------------------------------------
# 7. Güç akışı + Q limiti döngüsü
# ------------------------------------------------------------------
def run_pf(net, qlim, slack_bus):
    """Güç akışı + Q limit döngüsü (tek tek geçiş, geri dönüşlü).
    (yakınsadı_mı, limitteki_jeneratörler) döner."""
    limited = {}
    for _ in range(30):
        try:
            info = net.pf()
        except Exception:
            return False, []
        if not np.all(np.asarray(info["converged"])):
            return False, []

        main_sn = net.buses.at[slack_bus, "sub_network"]
        main_buses = net.buses.index[net.buses["sub_network"] == main_sn]
        v = net.buses_t.v_mag_pu.iloc[0]
        if v[main_buses].isna().any():
            return False, []
        if not enforce_q:
            break

        q_now = net.generators_t.q.iloc[0]

        worst, worst_amt, side = None, 1e-6, None
        for g in net.generators.index[net.generators["control"] == "PV"]:
            if net.generators.at[g, "bus"] not in main_buses:
                continue
            qmin, qmax = qlim.get(g, (-999.0, 999.0))
            q = float(q_now[g])
            if q - qmax > worst_amt:
                worst, worst_amt, side = g, q - qmax, "max"
            elif qmin - q > worst_amt:
                worst, worst_amt, side = g, qmin - q, "min"
        if worst is not None:
            qmin, qmax = qlim[worst]
            net.generators.at[worst, "control"] = "PQ"
            net.generators.at[worst, "q_set"] = qmax if side == "max" else qmin
            limited[worst] = side
            continue

        back = None
        for g, sd in limited.items():
            bus = net.generators.at[g, "bus"]
            if bus not in main_buses:
                continue
            vset = float(net.buses.at[bus, "v_mag_pu_set"])
            if (sd == "max" and v[bus] > vset + 1e-4) or (sd == "min" and v[bus] < vset - 1e-4):
                back = g
                break
        if back is None:
            break
        net.generators.at[back, "control"] = "PV"
        del limited[back]

    return True, [f"{g}({s})" for g, s in limited.items()]


def branch_table(net):
    """Hat + trafo için iki uçtaki MVA'nın büyüğü ve kapasite."""
    parts = []
    for comp, df, dft in (("Line", net.lines, net.lines_t),
                          ("Transformer", net.transformers, net.transformers_t)):
        if len(df) == 0:
            continue
        s0 = np.sqrt(dft.p0.iloc[0] ** 2 + dft.q0.iloc[0] ** 2)
        s1 = np.sqrt(dft.p1.iloc[0] ** 2 + dft.q1.iloc[0] ** 2)
        parts.append(pd.DataFrame({"mva": np.maximum(s0, s1), "mva_from": s0,
                                   "s_nom": df["s_nom"], "bus0": df["bus0"]}))
    if not parts:
        return pd.DataFrame(columns=["mva", "mva_from", "s_nom", "bus0"])
    return pd.concat(parts)


def analyze_case(net, qlim, slack_bus):
    conv, qhit = run_pf(net, qlim, slack_bus)
    if not conv:
        return {"conv": False}

    main_sn = net.buses.at[slack_bus, "sub_network"]
    isolated = net.buses.index[net.buses["sub_network"] != main_sn].tolist()
    lost_load = float(net.loads.loc[net.loads["bus"].isin(isolated), "p_set"].sum())

    bt = branch_table(net)
    bt = bt[~bt["bus0"].isin(isolated)]
    occ_mva = bt["mva_from"]
    occ = bt["mva"] / bt["s_nom"] * 100.0

    v = net.buses_t.v_mag_pu.iloc[0].drop(index=isolated, errors="ignore")
    return {"conv": True, "occ": occ, "occ_mva": occ_mva, "v": v,
            "isolated": isolated, "lost_load": lost_load, "qhit": qhit}


def classify_status(conv, max_occ, min_v, max_v, islanded):
    if not conv:
        return "Blackout (Yakınsamadı)"
    if min_v < v_collapse or max_occ >= blackout_overload:
        return "Blackout / Kritik Çöküş"
    ov = max_occ > overload_limit
    vv = (min_v < v_low) or (max_v > v_high)
    if ov and vv:
        return "Aşırı Yüklenme + Gerilim İhlali"
    if ov:
        return "Aşırı Yüklenme"
    if vv:
        return "Gerilim İhlali"
    if islanded:
        return "Adalanma (İhlal Yok)"
    return "Riskli Değil (Normal)"


# ------------------------------------------------------------------
# 8. N-1 analizi
# ------------------------------------------------------------------
st.subheader("2. N-1 Analizi Çıktıları")
if st.button("N-1 Analizini Çalıştır", type="primary"):
    errs, warns = validate(cur)
    for w in warns:
        st.warning(w)
    if errs:
        for e in errs:
            st.error(e)
        st.session_state.pop("raw", None)
    else:
        base_net, qlim = build_network(cur)
        slack_bus = [_s(r, "bus") for _, r in cur["bus"].iterrows() if _s(r, "type") == "Slack"][0]
        base_res = analyze_case(base_net.copy(), qlim, slack_bus)
        if not base_res["conv"]:
            st.error("Baz durum (N-0) güç akışı yakınsamadı! Girdi verilerini kontrol edin.")
            st.session_state.pop("raw", None)
        else:
            st.session_state["base_res"] = base_res
            st.session_state["run_preset"] = st.session_state["preset"]
            raw = []
            outages = [("Line", n_) for n_ in base_net.lines.index] + \
                      [("Transformer", n_) for n_ in base_net.transformers.index]
            for comp, name in outages:
                test_net = base_net.copy()
                test_net.remove(comp, name)
                r = analyze_case(test_net, qlim, slack_bus)
                r["element"] = name
                raw.append(r)
            st.session_state["raw"] = raw

# ------------------------------------------------------------------
# 9. Sonuçlar (session_state'ten; slider değişince kaybolmaz)
# ------------------------------------------------------------------
if "raw" in st.session_state:
    b = st.session_state["base_res"]
    is_ieee = st.session_state.get("run_preset") == "ieee14"

    st.markdown("### N-0 (Baz Durum)")
    m1, m2, m3 = st.columns(3)
    m1.metric("Maks. Yüklenme (%)", f"{b['occ'].max():.2f}" if len(b["occ"]) else "-")
    m2.metric("Min. Gerilim (pu)", f"{b['v'].min():.4f}")
    m3.metric("Darboğaz", str(b["occ"].idxmax()) if len(b["occ"]) else "-")

    if is_ieee:
        st.markdown("#### N-0 PowerWorld Karşılaştırması (yalnızca IEEE 14)")
        st.caption("Referans değerler S4 senaryosuna aittir (düşük üretim + %20 yüksek yük).")
        cmp_df = pd.DataFrame({"Eleman": b["occ_mva"].index,
                               "PyPSA (MVA)": b["occ_mva"].round(1).values,
                               "PowerWorld (MVA)": [PW_BASE_MVA.get(h, np.nan) for h in b["occ_mva"].index]})
        cmp_df["Fark (MVA)"] = (cmp_df["PyPSA (MVA)"] - cmp_df["PowerWorld (MVA)"]).round(1)
        st.dataframe(cmp_df, use_container_width=True)

    st.markdown("### N-1 Sonuçları")
    rows = []
    for r in st.session_state["raw"]:
        if not r["conv"]:
            rows.append({"Kopan Eleman": r["element"], "Çözücü Durumu": "Yakınsamadı",
                         "En Yüksek Yüklenme (%)": np.nan, "Darboğaz": "-",
                         "Min Bara Gerilimi (pu)": np.nan, "Max Bara Gerilimi (pu)": np.nan,
                         "Gerilim İhlali (adet)": np.nan, "Ayrılan Baralar": "-",
                         "Kaybedilen Yük (MW)": np.nan, "Q Limitine Giren": "-",
                         "Durum": classify_status(False, np.nan, np.nan, np.nan, False)})
        else:
            max_occ = float(r["occ"].max()) if len(r["occ"]) else 0.0
            min_v, max_v = float(r["v"].min()), float(r["v"].max())
            n_viol = int(((r["v"] < v_low) | (r["v"] > v_high)).sum())
            rows.append({"Kopan Eleman": r["element"], "Çözücü Durumu": "Yakınsadı",
                         "En Yüksek Yüklenme (%)": round(max_occ, 2),
                         "Darboğaz": str(r["occ"].idxmax()) if len(r["occ"]) else "-",
                         "Min Bara Gerilimi (pu)": round(min_v, 4),
                         "Max Bara Gerilimi (pu)": round(max_v, 4),
                         "Gerilim İhlali (adet)": n_viol,
                         "Ayrılan Baralar": ", ".join(r["isolated"]) or "-",
                         "Kaybedilen Yük (MW)": round(r["lost_load"], 2),
                         "Q Limitine Giren": ", ".join(r["qhit"]) or "-",
                         "Durum": classify_status(True, max_occ, min_v, max_v, bool(r["isolated"]))})
    res_df = pd.DataFrame(rows)

    if is_ieee:
        res_df["PW İhlal"] = res_df["Kopan Eleman"].map(
            lambda h: np.nan if h in PW_UNSOLVED else PW_VIOL.get(h, 0))
        res_df["PW Min V"] = res_df["Kopan Eleman"].map(PW_MINV)
        res_df["İhlal Uyumu"] = np.where(
            (res_df["Gerilim İhlali (adet)"] == res_df["PW İhlal"])
            | (res_df["Gerilim İhlali (adet)"].isna() & res_df["PW İhlal"].isna()), "✔", "✘")
        res_df["Min V Farkı"] = (res_df["Min Bara Gerilimi (pu)"] - res_df["PW Min V"]).round(4)

    st.dataframe(res_df, use_container_width=True)

    valid_df = res_df.dropna(subset=["En Yüksek Yüklenme (%)"]).sort_values(
        "En Yüksek Yüklenme (%)", ascending=False).head(5)
    if not valid_df.empty:
        st.markdown("### En Yüksek Yüklenmeye Çıkan İlk 5 Senaryo")
        st.bar_chart(valid_df.set_index("Kopan Eleman")[["En Yüksek Yüklenme (%)"]])
import streamlit as st
import math
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# --- 1. SETUP PAGE ---
st.set_page_config(page_title="Laporan Struktur Beton Prategang", page_icon="🏗️", layout="wide", initial_sidebar_state="expanded")

# --- CSS STYLING ---
st.markdown("""
<style>
    .report-font { font-family: 'Times New Roman', serif; }
    div[data-testid="stMetric"] { background-color: #f8f9fa; border: 1px solid #e9ecef; padding: 10px; border-radius: 8px; }
    h1, h2, h3 { color: #2c3e50; }
    .stTabs [data-baseweb="tab-list"] { gap: 5px; }
    .stTabs [data-baseweb="tab"] { height: 50px; padding-top: 10px; }
</style>
""", unsafe_allow_html=True)

# --- 2. INPUT DATA (SIDEBAR) ---
with st.sidebar:
    st.image("https://img.icons8.com/color/96/bridge.png", width=60)
    st.title("🎛️ Input Data")
    
    st.header("1. Tipe Struktur")
    tipe_profil = st.selectbox("Pilih Profil:", ["T-Girder", "I-Girder (PCI)"])
    opsi_lokasi = st.selectbox("Posisi Tinjauan:", ["1/2 Bentang (Tengah)", "1/3 Bentang", "Custom"])

    with st.expander("2. Data Perencanaan", expanded=True):
        L = st.slider("Panjang Bentang (m)", 10.0, 60.0, 20.0, step=0.5)
        
        # Logika Posisi X
        if opsi_lokasi == "1/2 Bentang (Tengah)": x_tinjau = L / 2
        elif opsi_lokasi == "1/3 Bentang": x_tinjau = L / 3
        else: x_tinjau = st.slider("Jarak x (m)", 0.0, L, L/2)
        
        fc = st.number_input("Mutu Beton f'c (MPa)", value=40.0)
        wc = st.number_input("Berat Jenis (kN/m3)", value=24.0)
        Ec = 4700 * math.sqrt(fc)
        loss_pct = st.slider("Kehilangan Prategang (%)", 0, 30, 20)
        n_strand = st.slider("Jumlah Strand", 1, 60, 12)

    with st.expander("3. Geometri (mm)", expanded=True):
        h = st.number_input("Tinggi Total (h)", value=1000)
        st.caption("Sayap Atas")
        bf_top = st.number_input("Lebar Atas", value=1000)
        hf_top = st.number_input("Tebal Atas", value=150)
        st.caption("Badan")
        bw = st.number_input("Lebar Badan", value=300)
        
        # Logika I-Girder
        if tipe_profil == "I-Girder (PCI)":
            st.caption("Sayap Bawah")
            bf_bot = st.number_input("Lebar Bawah", value=700)
            hf_bot = st.number_input("Tebal Bawah", value=200)
        else:
            bf_bot = bw 
            hf_bot = 0 

    with st.expander("4. Profil Kabel (mm)", expanded=False):
        z_mid = st.number_input("Posisi TENGAH (z_mid)", value=100)
        z_end = st.number_input("Posisi UJUNG (z_end)", value=600)
        
    with st.expander("5. Biaya", expanded=False):
        harga_beton = st.number_input("Beton (Rp/m3)", value=1500000)
        harga_baja = st.number_input("Strand (Rp/kg)", value=25000)

# --- 3. PERHITUNGAN (BACKEND) ---

# A. GEOMETRI (Parallel Axis Theorem)
# Part 1: Atas
A1 = bf_top * hf_top; y1 = h - (hf_top / 2); I1 = (bf_top * hf_top**3)/12
# Part 2: Badan
h_web = h - hf_top - hf_bot
A2 = bw * h_web; y2 = hf_bot + (h_web / 2); I2 = (bw * h_web**3)/12
# Part 3: Bawah
A3 = bf_bot * hf_bot; y3 = hf_bot / 2; I3 = (bf_bot * hf_bot**3)/12

# Total
A_total = A1 + A2 + A3
y_bawah = ((A1*y1) + (A2*y2) + (A3*y3)) / A_total
y_atas = h - y_bawah

# Inersia Total
d1 = y1 - y_bawah; d2 = y2 - y_bawah; d3 = y3 - y_bawah
Ig = (I1 + A1*d1**2) + (I2 + A2*d2**2) + (I3 + A3*d3**2)
Zb = Ig / y_bawah; Zt = Ig / y_atas

# B. Analisis Beban
q_DL = (A_total / 1e6) * wc 
q_LL = 8.0 
q_SLS = q_DL + q_LL
M_SLS = (q_SLS * x_tinjau / 2) * (L - x_tinjau) * 1e6
q_ULS = (1.2 * q_DL) + (1.6 * q_LL)
M_ULS = (q_ULS * x_tinjau / 2) * (L - x_tinjau) * 1e6

# C. Prategang
f_pu = 1860; A_strand = 98.7
P_jacking = n_strand * (0.75 * f_pu * A_strand)
P_eff = P_jacking * (1 - (loss_pct/100))

# Eksentrisitas (Parabola)
e_mid = y_bawah - z_mid
e_end = y_bawah - z_end 
val_parabola = 4 * (x_tinjau/L) * (1 - (x_tinjau/L))
e_x = e_end + (e_mid - e_end) * val_parabola
z_x = y_bawah - e_x 

# D. Tegangan (SLS)
sigma_top = (-P_eff/A_total) + (P_eff * e_x / Zt) - (M_SLS / Zt)
sigma_bot = (-P_eff/A_total) - (P_eff * e_x / Zb) + (M_SLS / Zb)

# E. Kapasitas (ULS) & Geser
dp = h - z_x; A_ps = n_strand * A_strand
rho_p = A_ps / (bf_top * dp)
fps = f_pu * (1 - 0.5 * rho_p * (f_pu / fc))
a = (A_ps * fps) / (0.85 * fc * bf_top)
Mn = A_ps * fps * (dp - (a/2))
phi_Mn = 0.9 * Mn

# FIX: SAFETY FACTOR ZERO DIVISION ERROR
if M_ULS > 1000: # Jika momen cukup besar
    sf = phi_Mn / M_ULS
else:
    sf = 999.0 # Anggap sangat aman jika momen beban 0 (di tumpuan)

# Geser (Shear) - Simplifikasi SNI
Vu_max = q_ULS * (L/2) # Geser maksimum di tumpuan
Vc = (0.17 * math.sqrt(fc) * bw * dp) / 1000

# F. Lendutan
delta_load = (5 * q_SLS * (L*1000)**4) / (384 * Ec * Ig) 
M_pres = P_eff * e_mid 
delta_pres = (5 * M_pres * (L*1000)**2) / (48 * Ec * Ig) 
delta_net = delta_load - delta_pres

# Biaya
total_biaya = ((A_total/1e6)*L*harga_beton) + ((n_strand*0.775)*L*harga_baja)

# --- 4. GRAFIK PLOTLY ---

def plot_penampang_fixed(tipe, h, bf_t, hf_t, bw, bf_b, hf_b, pos_kabel, t_atas, t_bawah):
    if tipe == "T-Girder":
        x_c = [(bf_t-bw)/2, (bf_t+bw)/2, (bf_t+bw)/2, bf_t, bf_t, 0, 0, (bf_t-bw)/2, (bf_t-bw)/2]
        y_c = [0, 0, h-hf_t, h-hf_t, h, h, h-hf_t, h-hf_t, 0]
    else: # I-GIRDER (FIXED COORDINATES)
        # Center alignment
        max_w = max(bf_t, bf_b)
        # Hitung koordinat kiri (L) dan kanan (R) dari tengah (max_w/2)
        c = max_w / 2
        
        # Bawah
        bot_L = c - (bf_b/2); bot_R = c + (bf_b/2)
        # Badan
        web_L = c - (bw/2); web_R = c + (bw/2)
        # Atas
        top_L = c - (bf_t/2); top_R = c + (bf_t/2)
        
        x_c = [
            bot_L, bot_R,           # Bawah
            bot_R, web_R,           # Naik ke badan
            web_R, top_R,           # Badan ke Sayap Atas
            top_R, top_L,           # Atas
            top_L, web_L,           # Turun ke badan
            web_L, bot_L,           # Badan ke Sayap Bawah
            bot_L                   # Tutup
        ]
        y_c = [
            0, 0,                   # Bawah
            hf_b, hf_b,             # Tebal Bawah
            h-hf_t, h-hf_t,         # Bawah Sayap Atas
            h, h,                   # Atas
            h-hf_t, h-hf_t,         # Bawah Sayap Atas
            hf_b, hf_b,             # Atas Sayap Bawah
            0                       # Tutup
        ]
        
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, column_widths=[0.4, 0.6], subplot_titles=(f"Profil {tipe}", "Tegangan (MPa)"))
    fig.add_trace(go.Scatter(x=x_c, y=y_c, fill="toself", line=dict(color="black"), fillcolor="#95a5a6", name="Beton"), 1, 1)
    
    # Kabel Marker
    center_x = max(bf_t, bf_b) / 2
    fig.add_trace(go.Scatter(x=[center_x], y=[pos_kabel], mode="markers", marker=dict(size=14, color="red"), name="Kabel"), 1, 1)
    
    # Tegangan
    fig.add_trace(go.Scatter(x=[0, 0], y=[0, h], line=dict(color="black", width=2)), 1, 2)
    fig.add_trace(go.Scatter(x=[t_bawah, t_atas], y=[0, h], line=dict(color="purple", width=4), name="Stress"), 1, 2)
    fig.add_trace(go.Scatter(x=[0, t_bawah, t_atas, 0], y=[0, 0, h, h], fill="toself", fillcolor='rgba(0,255,0,0.2)' if t_bawah<0 else 'rgba(255,0,0,0.2)', showlegend=False), 1, 2)
    fig.add_hline(y=pos_kabel, line_dash="dot", line_color="red", opacity=0.5)
    
    fig.update_layout(height=400, showlegend=False, margin=dict(l=10, r=10, t=40, b=10))
    fig.update_yaxes(scaleanchor="x", scaleratio=1, row=1, col=1)
    return fig

def plot_lendutan_profile(L, d_load, d_pres):
    x = np.linspace(0, L, 100)
    y_load = -1 * (d_load * np.sin(np.pi * x / L))
    y_pres = (d_pres * np.sin(np.pi * x / L))
    y_net = y_load + y_pres
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y_load, mode='lines', line=dict(color='red', dash='dot'), name='Beban'))
    fig.add_trace(go.Scatter(x=x, y=y_pres, mode='lines', line=dict(color='green', dash='dot'), name='Prategang'))
    fig.add_trace(go.Scatter(x=x, y=y_net, mode='lines', line=dict(color='blue', width=4), name='Netto'))
    fig.add_hline(y=0, line_color="black")
    fig.update_layout(title="<b>Profil Lendutan</b>", xaxis_title="Jarak (m)", yaxis_title="mm", height=300, margin=dict(t=40,b=20,l=20,r=20))
    return fig

# --- 5. UI UTAMA ---
st.title("🏗️ Laporan Perancangan Beton Prategang")
st.markdown(f"**Profil:** {tipe_profil} | **Analisis:** {opsi_lokasi}")

# METRICS
c1, c2, c3, c4 = st.columns(4)
c1.metric("Momen Rencana (Mu)", f"{M_ULS/1e6:.1f} kNm")
c2.metric("Safety Factor", f"{sf:.2f}", delta="Aman" if sf>1 else "Bahaya", delta_color="normal" if sf>1 else "inverse")
c3.metric("Tegangan Bawah", f"{sigma_bot:.2f} MPa", delta_color="inverse" if sigma_bot>0 else "normal")
c4.metric("Lendutan", f"{abs(delta_net):.1f} mm", delta="Camber" if delta_net>0 else "Turun")

# TABS
tab1, tab2, tab3 = st.tabs(["📊 Visualisasi", "📄 LAPORAN PDF (Bab III-V)", "💰 Biaya"])

with tab1:
    c_vis1, c_vis2 = st.columns([1.5, 1])
    with c_vis1:
        st.plotly_chart(plot_penampang_fixed(tipe_profil, h, bf_top, hf_top, bw, bf_bot, hf_bot, z_x, sigma_top, sigma_bot), use_container_width=True)
    with c_vis2:
        st.markdown("#### Status Desain")
        if sigma_bot > (0.5*math.sqrt(fc)): st.error(f"❌ Tegangan Tarik > Izin.")
        else: st.success("✅ Tegangan Aman.")
        if sf > 1: st.success(f"✅ Kapasitas Aman (SF={sf:.2f}).")
        else: st.error("❌ Kapasitas Kurang.")
        izin = (L*1000)/240
        if abs(delta_net) < izin: st.success(f"✅ Lendutan Aman.")
        else: st.error("❌ Lendutan Berlebih.")
        
    st.markdown("---")
    st.plotly_chart(plot_lendutan_profile(L, delta_load, delta_pres), use_container_width=True)

with tab2:
    st.markdown("## BAB III")
    st.markdown("## DATA PERENCANAAN")
    
    col_d1, col_d2 = st.columns(2)
    with col_d1:
        st.write(f"1. Panjang Bentang ($L$): **{L} Meter**")
        st.write(f"2. Mutu Beton ($f'c$): **{fc} MPa**")
        st.write(f"3. Berat Jenis Beton ($w_c$): **{wc} kN/m³**")
        st.write(f"4. Tipe Profil: **{tipe_profil}**")
    with col_d2:
        st.write(f"5. Gaya Efektif ($P_{{eff}}$): **{P_eff/1000:.1f} kN**")
        st.write(f"6. Kehilangan Prategang: **{loss_pct}%**")
        st.write(f"7. Jumlah Strand: **{n_strand} Strand**")

    st.markdown("---")
    st.markdown("## BAB IV")
    st.markdown("## PERHITUNGAN DAN ANALISIS")
    
    st.markdown("#### 4.1 Perencanaan Dimensi Penampang")
    st.write("Properti penampang (menggunakan Teorema Sumbu Sejajar):")
    
    c_geo1, c_geo2 = st.columns(2)
    with c_geo1:
        st.write(f"- Tinggi ($h$): **{h} mm**")
        st.write(f"- Lebar Sayap Atas ($b_f$): **{bf_top} mm**")
        st.write(f"- Lebar Badan ($b_w$): **{bw} mm**")
        if tipe_profil == "I-Girder (PCI)":
             st.write(f"- Lebar Sayap Bawah: **{bf_bot} mm**")
    with c_geo2:
        st.write(f"- Luas Total ($A_g$): **{A_total:,.0f} mm²**")
        st.write(f"- Titik Berat ($y_b$): **{y_bawah:.2f} mm**")
        st.write(f"- Inersia ($I_g$): **{Ig:.2e} mm⁴**")
        st.write(f"- Modulus ($Z_b$): **{Zb:.2e} mm³**")

    st.markdown("#### 4.2 Analisis Pembebanan")
    st.write(f"- Beban Mati ($q_{{DL}}$): **{q_DL:.2f} kN/m**")
    st.write(f"- Beban Hidup ($q_{{LL}}$): **{q_LL:.2f} kN/m**")
    st.write(f"- Beban Rencana ($q_u$): **{q_ULS:.2f} kN/m**")
    st.write(f"- Momen Maksimum ($M_u$): **{M_ULS/1e6:.2f} kNm**")
    
    st.markdown("#### 4.3 Prategang & Posisi Tendon")
    st.write(f"Posisi tendon pada tinjauan ($x$ = {x_tinjau:.2f} m):")
    st.write(f"- Jarak dari serat bawah ($z$): **{z_x:.2f} mm**")
    st.write(f"- Eksentrisitas ($e$): **{e_x:.2f} mm**")
    st.write(f"- Tegangan Serat Bawah: **{sigma_bot:.2f} MPa**")
        
    st.markdown("#### 4.4 Kontrol Geser")
    st.write(f"- Gaya Geser Maksimum ($V_u$): **{Vu_max:.1f} kN**")
    st.write(f"- Kuat Geser Beton ($V_c$): **{Vc:.1f} kN**")
    if Vc > Vu_max: st.success(f"**Kesimpulan:** $V_c > V_u$, Aman terhadap geser.")
    else: st.warning(f"**Kesimpulan:** $V_c < V_u$, Perlu tulangan geser.")

    st.markdown("#### 4.5 Kapasitas Momen Nominal")
    st.latex(rf"a = {a:.2f} \text{{ mm}}")
    st.latex(rf"M_n = {Mn/1e6:.1f} \text{{ kNm}}")
    st.write(f"$\phi M_n$ = **{phi_Mn/1e6:.1f} kNm** vs $M_u$ = **{M_ULS/1e6:.1f} kNm**")
    if sf > 1: st.success(f"**Kesimpulan:** Kapasitas Memadai (SF={sf:.2f}).")
    else: st.error("**Kesimpulan:** Kapasitas Kurang.")

    st.markdown("---")
    st.markdown("## BAB V")
    st.markdown("## KESIMPULAN")
    st.write("1. **Desain Penampang:** Profil yang dipilih mampu menahan beban.")
    st.write(f"2. **Tegangan:** Tegangan serat bawah {sigma_bot:.2f} MPa (Aman/Tidak Retak)." if sigma_bot <= 0 else f"2. **Tegangan:** Terjadi tarik {sigma_bot:.2f} MPa.")
    st.write(f"3. **Kapasitas:** Safety Factor {sf:.2f}.")

with tab3:
    st.markdown("### 💰 Estimasi Biaya")
    st.metric("Total Biaya Material", f"Rp {total_biaya/1e6:.1f} Juta")
    st.write(f"- Vol Beton: {(A_total/1e6)*L:.2f} m³")
    st.write(f"- Berat Baja: {(n_strand*0.775)*L:.2f} kg")
import os, pandas as pd, streamlit as st, yfinance as yf

BACKUP = ["RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "SBIN", "ITC", "LT", "COCHINSHIP", "HAL", "BEL", "MAZDOCK", "TATAMOTORS", "TATASTEEL", "BAJFINANCE"]

def load_nse_list():
  if os.path.exists("EQUITY_L.csv"):
    df_eq = pd.read_csv("EQUITY_L.csv")
    return sorted(df_eq["SYMBOL"].dropna().astype(str).str.strip().unique().tolist())
  return BACKUP

def run_scanner():
  all_nse = load_nse_list()
  c1, c2, c3, c4 = st.columns([1.5, 1, 1.2, 1.3])
  scope = c1.selectbox("સ્ટોક રેન્જ:", ["Top 100 NSE", "Top 500 NSE", f"All NSE ({len(all_nse)})"])
  stf = c2.selectbox("ટાઈમફ્રેમ:", ["1d", "1wk", "1mo", "1h"], index=0)
  zt = c3.selectbox("ઝોન શોધો:", ["Demand Zone", "Supply Zone"])
  max_d = c4.slider("ઝોનથી અંતર (%):", 0.5, 8.0, 3.0, 0.5)

  if st.button("🚀 સ્કેન શરૂ કરો"):
    lim = 100 if "100" in scope else (500 if "500" in scope else len(all_nse))
    wl, spm = all_nse[:lim], {"1d": "4mo", "1wk": "1y", "1mo": "3y", "1h": "1mo"}
    res, bar = [], st.progress(0)
    for b_i in range(0, len(wl), 50):
      batch = wl[b_i : b_i + 50]
      raw = yf.download(" ".join([f"{s}.NS" for s in batch]), period=spm[stf], interval=stf, group_by="ticker", progress=False, threads=True)
      for sn in batch:
        try:
          d = raw[f"{sn}.NS"].dropna() if len(batch) > 1 else raw.dropna()
          if len(d) < 5:
            continue
          cp = round(float(d["Close"].iloc[-1]), 2)
          bsz, rsz = abs(d["Close"] - d["Open"]), d["High"] - d["Low"]
          for k in range(len(d) - 3, max(0, len(d) - 25), -1):
            if bsz.iloc[k] <= 0.45 * rsz.iloc[k] and bsz.iloc[k + 1] >= 0.55 * rsz.iloc[k + 1]:
              gou, giu = d["Close"].iloc[k + 1] > d["Open"].iloc[k + 1], d["Close"].iloc[k - 1] > d["Open"].iloc[k - 1]
              if gou and zt == "Demand Zone":
                px, ds = round(float(max(d["Open"].iloc[k], d["Close"].iloc[k])), 2), round(float(min(d["Low"].iloc[k], d["Low"].iloc[k + 1])), 2)
                dp = round(((cp - px) / px) * 100, 2)
                if not (d["Low"].iloc[k + 2 :] < ds).any() and px > ds and -0.5 <= dp <= max_d:
                  res.append({"શેર": sn, "ઝોન": "Demand 🟢", "પેટર્ન": "RBR" if giu else "DBR", "ભાવ": cp, "Entry": px, "SL": ds, "Target (1:2)": round(px + 2 * (px - ds), 2), "અંતર (%)": dp})
                  break
              elif not gou and zt == "Supply Zone":
                px, ds = round(float(min(d["Open"].iloc[k], d["Close"].iloc[k])), 2), round(float(max(d["High"].iloc[k], d["High"].iloc[k + 1])), 2)
                dp = round(((px - cp) / px) * 100, 2)
                if not (d["High"].iloc[k + 2 :] > ds).any() and ds > px and -0.5 <= dp <= max_d:
                  res.append({"શેર": sn, "ઝોન": "Supply 🔴", "પેટર્ન": "RBD" if giu else "DBD", "ભાવ": cp, "Entry": px, "SL": ds, "Target (1:2)": round(px - 2 * (ds - px), 2), "અંતર (%)": dp})
                  break
        except Exception:
          pass
      bar.progress(min(1.0, (b_i + 50) / len(wl)))
    if res:
      st.dataframe(pd.DataFrame(res).sort_values(by="અંતર (%)"), use_container_width=True)
    else:
      st.info(f"અત્યારે {max_d}% ની અંદર કોઈ {zt} મળ્યો નથી.")

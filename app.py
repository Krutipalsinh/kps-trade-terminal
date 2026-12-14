import pandas as pd, plotly.graph_objects as go, requests, streamlit as st, yfinance as yf
from scanner import run_scanner

st.set_page_config(page_title="GTF Pro Terminal", layout="wide")


def get_sym(q):
  q = q.strip().upper()
  try:
    r = requests.get(
        f"https://yahoo.com{q}",
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=3,
    ).json()
    for it in r.get("quotes", []):
      if it.get("symbol", "").endswith(".NS"):
        return it["symbol"].replace(".NS", "")
  except Exception:
    pass
  return q.replace(" ", "")


t1, t2 = st.tabs(["📈 GTF ચાર્ટ + ટૂલબાર", "🔍 All NSE સ્કેનર"])

with t1:
  c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
  sym = get_sym(c1.text_input("શેર:", "COCHINSHIP"))
  tf = c2.selectbox("ટાઈમફ્રેમ:", ["1mo", "1wk", "1d", "1h", "15m"], index=2)
  max_b = c3.slider("Base:", 1, 3, 2)
  fresh = c4.checkbox("ફક્ત Fresh", value=True)
  pm = {"1mo": "5y", "1wk": "2y", "1d": "1y", "1h": "1mo", "15m": "5d"}
  df = yf.download(f"{sym}.NS", period=pm[tf], interval=tf, progress=False)

  if not df.empty:
    if isinstance(df.columns, pd.MultiIndex):
      df.columns = df.columns.get_level_values(0)
    df = df.reset_index()
    dc = "Datetime" if "Datetime" in df.columns else "Date"
    df[dc] = pd.to_datetime(df[dc]).dt.tz_localize(None)

    if tf in ["1wk", "1mo"]:
      dl = yf.download(
          f"{sym}.NS", period="1mo", interval="1d", progress=False
      )
      if not dl.empty:
        if isinstance(dl.columns, pd.MultiIndex):
          dl.columns = dl.columns.get_level_values(0)
        dl = dl.reset_index()
        dl["Date"] = pd.to_datetime(dl["Date"]).dt.tz_localize(None)
        cm = pd.Timestamp.now().to_period("M")
        nd = (
            dl[dl["Date"] > df[dc].iloc[-1] + pd.Timedelta(days=4)]
            if tf == "1wk"
            else (
                dl[dl["Date"].dt.to_period("M") == cm]
                if df[dc].iloc[-1].to_period("M") < cm
                else pd.DataFrame()
            )
        )
        if not nd.empty:
          cw = pd.DataFrame([{
              dc: nd["Date"].iloc[0],
              "Open": nd["Open"].iloc[0],
              "High": nd["High"].max(),
              "Low": nd["Low"].min(),
              "Close": nd["Close"].iloc[-1],
          }])
          df = pd.concat([df, cw], ignore_index=True)

    df = df.drop_duplicates(subset=[dc]).sort_values(dc).reset_index(drop=True)
    df["Lbl"] = (
        df[dc].dt.strftime("%d-%b %H:%M")
        if tf in ["1h", "15m"]
        else (
            df[dc].dt.strftime("%b-%Y")
            if tf == "1mo"
            else df[dc].dt.strftime("%d-%b-%y")
        )
    )
    df["E20"], df["E50"], df["E200"] = (
        df["Close"].ewm(span=20).mean(),
        df["Close"].ewm(span=50).mean(),
        df["Close"].ewm(span=200).mean(),
    )
    df["B"], df["R"] = abs(df["Close"] - df["Open"]), df["High"] - df["Low"]
    df["Base"] = (df["B"] <= 0.45 * df["R"]) & (df["R"] > 0)
    df["Exc"] = (df["B"] >= 0.55 * df["R"]) & (df["R"] > 0)
    df["Grn"] = df["Close"] > df["Open"]

    zones, i = [], 1
    while i < len(df) - 1:
      if df.iloc[i]["Base"] and df.iloc[i - 1]["Exc"]:
        li, bs, j = df.iloc[i - 1], [df.iloc[i]], i + 1
        while j < len(df) - 1 and len(bs) < max_b and df.iloc[j]["Base"]:
          bs.append(df.iloc[j])
          j += 1
        if j < len(df) and df.iloc[j]["Exc"]:
          lo, bdf, fut = df.iloc[j], pd.DataFrame(bs), df.iloc[j + 1 :]
          if lo["Grn"] and lo["B"] > bdf["B"].max():
            px, ds = round(
                max(bdf["Open"].max(), bdf["Close"].max()), 2
            ), round(min(bdf["Low"].min(), lo["Low"]), 2)
            stz = (
                "Broken"
                if (not fut.empty and (fut["Low"] < ds).any())
                else (
                    "Tested"
                    if (not fut.empty and (fut["Low"] <= px).any())
                    else "Fresh"
                )
            )
            if not fresh or stz == "Fresh":
              zones.append({
                  "T": "Demand",
                  "P": "RBR" if li["Grn"] else "DBR",
                  "SIdx": bdf.index[0],
                  "Px": px,
                  "Ds": ds,
                  "F": "rgba(8,153,129,0.28)",
                  "L": "#089981",
              })
          elif not lo["Grn"] and lo["B"] > bdf["B"].max():
            px, ds = round(
                min(bdf["Open"].min(), bdf["Close"].min()), 2
            ), round(max(bdf["High"].max(), lo["High"]), 2)
            stz = (
                "Broken"
                if (not fut.empty and (fut["High"] > ds).any())
                else (
                    "Tested"
                    if (not fut.empty and (fut["High"] >= px).any())
                    else "Fresh"
                )
            )
            if not fresh or stz == "Fresh":
              zones.append({
                  "T": "Supply",
                  "P": "RBD" if li["Grn"] else "DBD",
                  "SIdx": bdf.index[0],
                  "Px": px,
                  "Ds": ds,
                  "F": "rgba(242,54,69,0.28)",
                  "L": "#f23645",
              })
          i = j
          continue
      i += 1

    fig = go.Figure([
        go.Candlestick(
            x=df.index,
            open=df["Open"],
            high=df["High"],
            low=df["Low"],
            close=df["Close"],
            increasing_line_color="#089981",
            decreasing_line_color="#f23645",
            increasing_fillcolor="#089981",
            decreasing_fillcolor="#f23645",
            name=sym,
        ),
        go.Scatter(
            x=df.index,
            y=df["E20"],
            name="20 EMA",
            line=dict(color="#2962ff", width=1.5),
        ),
        go.Scatter(
            x=df.index,
            y=df["E50"],
            name="50 EMA",
            line=dict(color="#9598a1", width=1.5),
        ),
        go.Scatter(
            x=df.index,
            y=df["E200"],
            name="200 EMA",
            line=dict(color="#f23645", width=2),
        ),
    ])
    for z in zones[-6:]:
      y0, y1 = (
          (z["Ds"], z["Px"]) if z["T"] == "Demand" else (z["Px"], z["Ds"])
      )
      fig.add_shape(
          type="rect",
          x0=z["SIdx"],
          y0=y0,
          x1=len(df) - 1,
          y1=y1,
          fillcolor=z["F"],
          line=dict(color=z["L"], width=1.5),
      )
      fig.add_annotation(
          x=len(df) - 1,
          y=z["Px"],
          text=f" {z['P']} ₹{z['Px']}",
          showarrow=False,
          xanchor="left",
          font=dict(color="#ffffff", size=11),
      )

    stp = max(1, len(df) // 12)
    fig.update_layout(
        template="plotly_dark",
        plot_bgcolor="#131722",
        paper_bgcolor="#131722",
        dragmode="pan",
        xaxis_rangeslider_visible=False,
        height=660,
        hovermode="x",
        font=dict(color="#ffffff", size=12),
        legend=dict(font=dict(color="#ffffff", size=12), x=0.05, y=0.99),
        newshape=dict(
            line_color="#ffeb3b",
            line_width=2,
            fillcolor="rgba(255,235,59,0.15)",
        ),
        modebar=dict(
            orientation="v",
            bgcolor="#1e222d",
            color="#ffffff",
            activecolor="#2962ff",
        ),
        margin=dict(r=110, t=50, b=45, l=50),
        xaxis=dict(
            showgrid=True,
            gridcolor="#1e222d",
            tickfont=dict(color="#ffffff", size=12),
            tickmode="array",
            tickvals=df.index[::stp],
            ticktext=df["Lbl"].iloc[::stp],
            showspikes=True,
            spikemode="across",
            spikesnap="cursor",
            spikecolor="#ffffff",
            spikethickness=1,
            spikedash="dash",
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="#1e222d",
            side="right",
            fixedrange=False,
            tickfont=dict(color="#ffffff", size=12),
            showspikes=True,
            spikemode="across",
            spikesnap="cursor",
            spikecolor="#ffffff",
            spikethickness=1,
            spikedash="dash",
        ),
        title=dict(
            text=f"{sym} • {tf} • ₹{df['Close'].iloc[-1]:.2f}",
            font=dict(color="#ffffff", size=16),
            x=0.05,
        ),
    )
    cfg = {
        "scrollZoom": True,
        "displayModeBar": True,
        "displaylogo": False,
        "modeBarButtonsToAdd": [
            "drawline",
            "drawrect",
            "drawopenpath",
            "drawcircle",
            "eraseshape",
        ],
    }
    st.plotly_chart(fig, use_container_width=True, config=cfg)

with t2:
  run_scanner()

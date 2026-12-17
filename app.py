import time
from datetime import datetime, timezone
import requests
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="XAUUSD Trend Monitor", page_icon="📈", layout="wide")

st.markdown("""
<style>
.block-container{padding-top:1.1rem;padding-bottom:2rem;max-width:1400px}
.metric-card{border:1px solid rgba(128,128,128,.30);border-radius:14px;padding:14px 15px;min-height:150px}
.metric-label{font-size:13px;opacity:.75;font-weight:700;letter-spacing:.04em}
.metric-state{font-size:25px;font-weight:850;margin-top:6px}
.metric-sub{font-size:13px;opacity:.78;margin-top:4px}
.metric-score{font-size:23px;font-weight:750;margin-top:8px}
div[data-testid="stMetric"]{border:1px solid rgba(128,128,128,.25);padding:10px;border-radius:12px}
</style>
""", unsafe_allow_html=True)

st.title("📈 XAUUSD TREND MONITOR")
st.caption("H4 · H1 · M5 market structure and trend strength | Monitoring only — no trade signals or execution")

with st.sidebar:
    st.header("Dashboard settings")
    symbol = st.text_input("Market symbol", "XAUUSD").strip().upper()
    refresh_seconds = st.select_slider("Refresh interval", options=[15, 30, 60, 120], value=30)
    pivot_left = st.slider("Swing bars on left", 2, 8, 3)
    pivot_right = st.slider("Swing bars on right", 2, 8, 3)
    st.caption("Only completed candles are analysed. Swings are confirmed after the selected right-side candles close.")
    st.divider()
    st.markdown("**Market data provider**")
    st.caption("biquote public market-data API. Its XAUUSD feed may differ slightly from your own broker's quote.")
    st.markdown("[Provider documentation](https://biquote.io/docs/)")

st_autorefresh(interval=refresh_seconds * 1000, key="refresh")

API = "https://biquote.io/api"

@st.cache_data(ttl=15, show_spinner=False)
def get_bars(sym, interval):
    url = f"{API}/{sym}/ohlc"
    response = requests.get(url, params={"interval": interval, "limit": 1000}, timeout=20)
    response.raise_for_status()
    payload = response.json()
    if "bars" not in payload or not payload["bars"]:
        raise ValueError(f"No candle data returned for {sym} {interval}.")
    df = pd.DataFrame(payload["bars"])
    required = ["openTime", "open", "high", "low", "close"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Data response is missing fields: {missing}")
    df["time"] = pd.to_datetime(df["openTime"], utc=True, errors="coerce")
    for c in ["open", "high", "low", "close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if "isOpen" in df.columns:
        df = df[df["isOpen"] == False].copy()
    df = df.dropna(subset=["time","open","high","low","close"])
    df = df.sort_values("time").drop_duplicates("time").reset_index(drop=True)
    if len(df) < 60:
        raise ValueError(f"Only {len(df)} completed candles available for {interval}; at least 60 are needed.")
    return df, payload.get("symbol", sym)

def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()

def adx_calc(df, n=14):
    h,l,c=df.high,df.low,df.close
    up=h.diff()
    down=-l.diff()
    pdm=pd.Series(np.where((up>down)&(up>0),up,0.0),index=df.index)
    mdm=pd.Series(np.where((down>up)&(down>0),down,0.0),index=df.index)
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/n,adjust=False).mean()
    pdi=100*pdm.ewm(alpha=1/n,adjust=False).mean()/atr.replace(0,np.nan)
    mdi=100*mdm.ewm(alpha=1/n,adjust=False).mean()/atr.replace(0,np.nan)
    dx=100*(pdi-mdi).abs()/(pdi+mdi).replace(0,np.nan)
    adx=dx.ewm(alpha=1/n,adjust=False).mean()
    return adx.fillna(0),pdi.fillna(0),mdi.fillna(0),atr.fillna(0)

def pivots(series, left, right, high=True):
    a=series.to_numpy()
    found=[]
    for i in range(left,len(a)-right):
        w=a[i-left:i+right+1]
        if high:
            ok=a[i]==np.max(w) and np.sum(w==a[i])==1
        else:
            ok=a[i]==np.min(w) and np.sum(w==a[i])==1
        if ok:
            found.append((i,float(a[i])))
    return found

def structure(df,left,right):
    hs=pivots(df.high,left,right,True)
    ls=pivots(df.low,left,right,False)
    h2=hs[-2:]; l2=ls[-2:]
    hh=len(h2)==2 and h2[-1][1]>h2[-2][1]
    lh=len(h2)==2 and h2[-1][1]<h2[-2][1]
    hl=len(l2)==2 and l2[-1][1]>l2[-2][1]
    ll=len(l2)==2 and l2[-1][1]<l2[-2][1]
    if hh and hl: d,label=1,"HH / HL"
    elif lh and ll: d,label=-1,"LH / LL"
    else: d,label=0,"Mixed structure"
    return d,label,hs,ls

def classify(df, tf, left, right):
    d=df.copy().reset_index(drop=True)
    d["ema20"]=ema(d.close,20)
    d["ema50"]=ema(d.close,50)
    d["ema200"]=ema(d.close,200)
    d["adx"],d["pdi"],d["mdi"],d["atr"]=adx_calc(d)
    direction_s,structure_label,hs,ls=structure(d,left,right)
    x=d.iloc[-1]
    ema_dir=1 if x.ema20>x.ema50>x.ema200 else -1 if x.ema20<x.ema50<x.ema200 else 0
    adx_strength=float(np.clip((x.adx-10)/30,0,1))
    if direction_s and ema_dir==direction_s:
        direction=direction_s
        score=50+30+20*adx_strength
    elif direction_s:
        direction=direction_s
        score=50+10*adx_strength
    elif ema_dir:
        direction=ema_dir
        score=30+20*adx_strength
    else:
        direction=0
        score=0
    trend="BULLISH" if direction==1 else "BEARISH" if direction==-1 else "SIDEWAYS / MIXED"
    strength="Very weak" if x.adx<15 else "Weak" if x.adx<20 else "Developing" if x.adx<25 else "Strong" if x.adx<40 else "Very strong"

    # Approximate previous directional structure from an earlier window, to identify a confirmed change.
    prev_dir,_,_,_=structure(d.iloc[:-max(right+3,10)],left,right) if len(d)>right+15 else (0,"",[],[])
    if direction==0:
        state="SIDEWAYS"
    elif direction_s and prev_dir and direction_s != prev_dir:
        state="REVERSAL CONFIRMED"
    elif direction_s and direction_s==prev_dir:
        state="CONTINUATION"
    elif direction_s:
        state="DEVELOPING TREND"
    else:
        state="TRANSITION"

    return {
        "tf":tf,"df":d,"direction":direction,"trend":trend,"score":int(round(min(score,100))),
        "strength":strength,"adx":float(x.adx),"structure":structure_label,
        "ema":"Bullish" if ema_dir==1 else "Bearish" if ema_dir==-1 else "Mixed",
        "state":state,"price":float(x.close),"atr":float(x.atr),"time":x.time,
        "swing_high":hs[-1][1] if hs else np.nan,"swing_low":ls[-1][1] if ls else np.nan,
        "bars":len(d)
    }

def overall(rs):
    a,b,c=[rs[k]["direction"] for k in ("H4","H1","M5")]
    if a==b and a!=0 and c==a:
        return ("All timeframes aligned bullish" if a==1 else "All timeframes aligned bearish","success",
                "H4, H1 and M5 currently agree.")
    if a==b and a!=0:
        return ("Higher-timeframe bullish" if a==1 else "Higher-timeframe bearish","success",
                "H4 and H1 agree; M5 is moving in the opposite direction.")
    if a and b and a!=b:
        return ("Timeframe conflict","warning","H4 and H1 disagree; the market may be transitioning.")
    return ("No clear multi-timeframe trend","info","The higher timeframes do not currently agree.")

def price_fmt(v):
    return "—" if pd.isna(v) else f"{v:,.2f}"

def make_chart(r):
    d=r["df"].tail(120)
    fig=go.Figure(go.Candlestick(x=d.time,open=d.open,high=d.high,low=d.low,close=d.close,name="XAUUSD"))
    for col,name in [("ema20","EMA 20"),("ema50","EMA 50"),("ema200","EMA 200")]:
        fig.add_trace(go.Scatter(x=d.time,y=d[col],mode="lines",name=name,line={"width":1.3}))
    fig.update_layout(height=370,margin=dict(l=5,r=5,t=25,b=5),xaxis_rangeslider_visible=False,
                      legend=dict(orientation="h",y=1.08),uirevision=r["tf"])
    return fig

try:
    results={}
    for tf,interval in [("H4","4h"),("H1","1h"),("M5","5m")]:
        raw,returned_symbol=get_bars(symbol,interval)
        results[tf]=classify(raw,tf,pivot_left,pivot_right)

    latest=results["M5"]["price"]
    last_update=max(results[t]["time"] for t in results)
    a,b,c=st.columns(3)
    a.metric("SYMBOL",symbol)
    b.metric("LATEST XAUUSD PRICE",f"{latest:,.2f}")
    c.metric("LATEST COMPLETED BAR (UTC)",last_update.strftime("%d %b %H:%M"))

    st.subheader("Multi-timeframe trend overview")
    cards=st.columns(3)
    for col,tf in zip(cards,["H4","H1","M5"]):
        r=results[tf]
        color="#229954" if r["direction"]==1 else "#D35400" if r["direction"]==-1 else "#8A8F98"
        col.markdown(f"""
        <div class="metric-card">
          <div class="metric-label">{tf}</div>
          <div class="metric-state" style="color:{color}">{r['trend']}</div>
          <div class="metric-sub">{r['strength']} · ADX {r['adx']:.1f}</div>
          <div class="metric-score">{r['score']}/100</div>
          <div class="metric-sub">{r['state']}</div>
        </div>""",unsafe_allow_html=True)

    label,kind,desc=overall(results)
    st.subheader("Overall market condition")
    if kind=="success": st.success(f"**{label}** — {desc}")
    elif kind=="warning": st.warning(f"**{label}** — {desc}")
    else: st.info(f"**{label}** — {desc}")

    st.subheader("Market structure and trend measurements")
    table=[]
    for tf in ["H4","H1","M5"]:
        r=results[tf]
        table.append({"Timeframe":tf,"Trend":r["trend"],"Structure":r["structure"],
                      "EMA alignment":r["ema"],"ADX":round(r["adx"],1),
                      "Strength":r["strength"],"Score":f"{r['score']}/100",
                      "State":r["state"],"Completed bars":r["bars"]})
    st.dataframe(pd.DataFrame(table),use_container_width=True,hide_index=True)

    st.subheader("Timeframe charts")
    tabs=st.tabs(["H4 · 4 hour","H1 · 1 hour","M5 · 5 minute"])
    for tab,tf in zip(tabs,["H4","H1","M5"]):
        with tab:
            r=results[tf]
            st.plotly_chart(make_chart(r),use_container_width=True)
            x1,x2,x3,x4=st.columns(4)
            x1.metric("Last completed candle",r["time"].strftime("%d %b %Y %H:%M UTC"))
            x2.metric("Recent swing high",price_fmt(r["swing_high"]))
            x3.metric("Recent swing low",price_fmt(r["swing_low"]))
            x4.metric("ATR (14)",f"{r['atr']:.2f}")

    st.subheader("Trend state history")
    history=[]
    for tf in ["H4","H1","M5"]:
        r=results[tf]
        history.append({"Timeframe":tf,"Current state":r["state"],"Direction":r["trend"],
                        "Structure":r["structure"],"Last completed candle (UTC)":r["time"],
                        "ADX":round(r["adx"],1)})
    st.dataframe(pd.DataFrame(history),use_container_width=True,hide_index=True)

    st.caption("Data: biquote public API. Candles are built from its mid-price feed and may differ from your broker. Only completed candles are analysed. API currently documents rolling windows of up to 168 H1 bars, 180 H4 bars and 288 M5 bars.")
    st.caption("Trend score is a heuristic quality score, not a probability. Reversal/continuation labels are rule-based and require further historical validation.")
    st.caption("Monitoring only: this application contains no order placement or trade execution.")
except requests.RequestException as e:
    st.error(f"Market data connection error: {e}")
    st.info("Try refreshing. If the provider is unavailable, the dashboard cannot update.")
except Exception as e:
    st.error(f"Dashboard could not calculate the current trend: {e}")
    st.info("Check the symbol and data provider availability, then refresh.")

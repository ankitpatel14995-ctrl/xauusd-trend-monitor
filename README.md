# XAUUSD Trend Monitor — iPhone / Cloud version

This version is designed for Streamlit Community Cloud. It does not require MT5 or a Windows computer.

## Deploy from an iPhone

You need free GitHub and Streamlit Community Cloud accounts.

1. Open https://github.com in Safari and create/sign in to your account.
2. Create a new repository named `xauusd-trend-monitor`. Set it to **Public** (the source code will be public; do not put secrets in it).
3. In the new repository choose **Add file → Upload files**.
4. Upload `app.py` and `requirements.txt` from this project folder. Commit the files to the `main` branch.
5. Open https://share.streamlit.io and sign in with GitHub.
6. Choose **Create app → Deploy a public app from GitHub**.
7. Select repository `YOUR_USERNAME/xauusd-trend-monitor`, branch `main`, and main file path `app.py`.
8. Click **Deploy**. Wait for the app to build.
9. Streamlit will give you a URL ending in `.streamlit.app`. Open it in Safari and use **Share → Add to Home Screen** to make an icon.

## Data source
The app uses the public biquote market-data API:
- https://biquote.io/api/XAUUSD/ohlc?interval=4h&limit=1000
- https://biquote.io/api/XAUUSD/ohlc?interval=1h&limit=1000
- https://biquote.io/api/XAUUSD/ohlc?interval=5m&limit=1000

Provider docs: https://biquote.io/docs/

The provider documents rolling history windows of 180 H4 bars, 168 H1 bars and 288 M5 bars. The feed may differ from your broker's XAUUSD price. Availability and latency depend on the provider. The app refreshes the dashboard at the selected interval, but does not guarantee tick-by-tick updates.

## Important
- This is a monitoring dashboard only. It does not provide entries/exits or place trades.
- The trend score is a heuristic, not a probability or proven trading edge.
- Community Cloud is free, but apps may sleep after inactivity and may take time to wake.
- The source code in your public GitHub repository can be viewed by others.

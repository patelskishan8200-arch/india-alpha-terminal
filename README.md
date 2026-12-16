# India Alpha & Institutional Signal Terminal (Auto-Updating)

This bundle gives you a **100% free, self-updating website** powered by **GitHub Pages + GitHub Actions**. Every weekday at **6:30 PM IST**, GitHub automatically runs `update_market_data.py`, recalculates NSE stock signals (21-EMA, 50-DMA, 200-DMA, 14-day ATR Stop-Loss, RSI, and Volume breakouts), updates `daily_data.json`, and refreshes your live website without any manual editing.

## Included Files
1. `index.html` — The complete interactive dashboard (Multi-Horizon Signals, Stop-Loss & Position Sizer, FII/DII Flow Tracker, and Rulebook).
2. `daily_data.json` — Live data feed read automatically by `index.html`.
3. `update_market_data.py` — Python screener script that pulls daily NSE market prices via `yfinance` and updates `daily_data.json`.
4. `requirements.txt` — Python dependencies (`yfinance`, `pandas`).
5. `.github/workflows/daily_update.yml` — Automated cron schedule running Monday–Friday at 6:30 PM IST.

## 5-Minute Setup for Your Public Auto-Updating Link
1. Create a free account at [github.com](https://github.com) and click **New repository** (name it `india-alpha-terminal`, set to **Public**).
2. Upload all files from this ZIP into the repository (preserving the `.github/workflows/daily_update.yml` folder path).
3. Go to **Settings -> Pages** -> under **Branch**, select `main` and `/ (root)`, then click **Save**.
   * Your live shareable URL will appear at `https://<your-username>.github.io/india-alpha-terminal/`.
4. Go to the **Actions** tab -> select **Daily Indian Stock Market Signal & Data Sync** -> click **Run workflow** once to verify your first automated sync.

## Optional: Google Sheets CSV Override
Inside the website's **Data Feed Settings** button (top right), you can also paste a published **Google Sheets CSV link** (`=GOOGLEFINANCE("NSE:BEL", "price")`) if you want to manage your watchlist directly from a spreadsheet.

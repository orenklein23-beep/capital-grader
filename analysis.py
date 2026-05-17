import os
import yfinance as yf
import pandas as pd
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.environ["GROQ_API_KEY"])

def get_financial_data(ticker: str) -> dict:
    stock = yf.Ticker(ticker)
    info = stock.info
    cashflow = stock.cashflow

    # Pull buybacks from cashflow statement
    buybacks = None
    try:
        if "Repurchase Of Capital Stock" in cashflow.index:
            buybacks = abs(cashflow.loc["Repurchase Of Capital Stock"].iloc[0])
        elif "Common Stock Repurchased" in cashflow.index:
            buybacks = abs(cashflow.loc["Common Stock Repurchased"].iloc[0])
    except:
        buybacks = None

    data = {
        "ticker": ticker,
        "company": info.get("longName", ticker),
        "market_cap": info.get("marketCap"),
        "fcf": info.get("freeCashflow"),
        "capex": info.get("capitalExpenditures"),
        "dividends_paid": info.get("lastDividendValue"),
        "dividend_yield": info.get("dividendYield"),
        "roic": info.get("returnOnEquity"),
        "debt_to_equity": info.get("debtToEquity"),
        "payout_ratio": info.get("payoutRatio"),
        "revenue_growth": info.get("revenueGrowth"),
        "earnings_growth": info.get("earningsGrowth"),
        "total_cash": info.get("totalCash"),
        "total_debt": info.get("totalDebt"),
        "operating_cashflow": info.get("operatingCashflow"),
        "buybacks": buybacks,
    }

    return data


def grade_capital_allocation(data: dict) -> dict:
    scores = {}

    # FCF generation (0-20)
    fcf = data.get("fcf") or 0
    mcap = data.get("market_cap") or 1
    fcf_yield = fcf / mcap
    if fcf_yield > 0.05:
        scores["FCF Generation"] = 20
    elif fcf_yield > 0.03:
        scores["FCF Generation"] = 15
    elif fcf_yield > 0.01:
        scores["FCF Generation"] = 8
    else:
        scores["FCF Generation"] = 2

    # Debt discipline (0-20)
    dte = data.get("debt_to_equity") or 0
    if dte < 30:
        scores["Debt Discipline"] = 20
    elif dte < 80:
        scores["Debt Discipline"] = 14
    elif dte < 150:
        scores["Debt Discipline"] = 8
    else:
        scores["Debt Discipline"] = 2

    # Shareholder returns via dividends (0-20)
    payout = data.get("payout_ratio") or 0
    div_yield = data.get("dividend_yield") or 0
    if 0 < payout < 0.6 and div_yield > 0.01:
        scores["Dividend Policy"] = 20
    elif div_yield > 0.01 or payout > 0:
        scores["Dividend Policy"] = 12
    else:
        scores["Dividend Policy"] = 6

    # Buybacks (0-20)
    buybacks = data.get("buybacks") or 0
    if mcap > 0:
        buyback_yield = buybacks / mcap
        if buyback_yield > 0.03:
            scores["Share Buybacks"] = 20
        elif buyback_yield > 0.01:
            scores["Share Buybacks"] = 14
        elif buyback_yield > 0:
            scores["Share Buybacks"] = 8
        else:
            scores["Share Buybacks"] = 2
    else:
        scores["Share Buybacks"] = 2

    # Reinvestment quality (0-20)
    rev_growth = data.get("revenue_growth") or 0
    earn_growth = data.get("earnings_growth") or 0
    if rev_growth > 0.1 and earn_growth > 0.1:
        scores["Reinvestment Quality"] = 20
    elif rev_growth > 0.05 or earn_growth > 0.05:
        scores["Reinvestment Quality"] = 12
    else:
        scores["Reinvestment Quality"] = 4

    total = sum(scores.values())
    if total >= 85:
        grade = "A"
    elif total >= 70:
        grade = "B"
    elif total >= 55:
        grade = "C"
    elif total >= 40:
        grade = "D"
    else:
        grade = "F"

    return {"scores": scores, "total": total, "grade": grade}


def generate_memo(data: dict, grades: dict) -> str:
    buybacks = data.get("buybacks")
    buyback_str = f"${buybacks/1e9:.2f}B" if buybacks else "N/A"
    mcap = data.get("market_cap") or 1
    buyback_yield_str = f"{(buybacks/mcap)*100:.1f}%" if buybacks else "N/A"

    prompt = f"""
You are a hedge fund analyst grading capital allocation quality.
Write a concise investment memo for {data['company']} ({data['ticker']}).

Use ONLY the data below. Be direct, specific, and critical where warranted.
End with a final verdict on whether management is a good steward of capital.

--- FINANCIAL DATA ---
- Free Cash Flow: {data.get('fcf')}
- Market Cap: {data.get('market_cap')}
- Operating Cash Flow: {data.get('operating_cashflow')}
- Total Debt: {data.get('total_debt')}
- Total Cash: {data.get('total_cash')}
- Debt to Equity: {data.get('debt_to_equity')}% 
- Dividend Yield: {data.get('dividend_yield')}
- Payout Ratio: {data.get('payout_ratio')}
- Share Buybacks (TTM): {buyback_str} ({buyback_yield_str} of market cap)
- Revenue Growth: {data.get('revenue_growth')}
- Earnings Growth: {data.get('earnings_growth')}
- ROIC (ROE proxy): {data.get('roic')}

--- GRADES ---
- FCF Generation: {grades['scores']['FCF Generation']} / 20
- Debt Discipline: {grades['scores']['Debt Discipline']} / 20
- Dividend Policy: {grades['scores']['Dividend Policy']} / 20
- Share Buybacks: {grades['scores']['Share Buybacks']} / 20
- Reinvestment Quality: {grades['scores']['Reinvestment Quality']} / 20
- Total Score: {grades['total']} / 100
- Grade: {grades['grade']}

--- FORMAT ---
## {data['ticker']} — Capital Allocation Grade: {grades['grade']}

**FCF Analysis:** ...
**Debt & Balance Sheet:** ...
**Dividend Policy:** ...
**Share Buybacks:** ...
**Reinvestment Quality:** ...
**Verdict:** ...
"""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3
    )
    return response.choices[0].message.content
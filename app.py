import streamlit as st
import plotly.express as px
import pandas as pd
from analysis import get_financial_data, grade_capital_allocation, generate_memo

st.set_page_config(page_title="Capital Grader", page_icon="💰", layout="wide")
st.title("💰 Capital Allocation Grader")
st.caption("Score how well a company deploys its cash — FCF, debt, buybacks, reinvestment")

ticker = st.text_input("Enter Ticker", placeholder="e.g. AAPL, MSFT, NOW")
run = st.button("Grade It", type="primary")

if run and ticker:
    with st.spinner("Pulling financial data..."):
        data = get_financial_data(ticker.upper())
        grades = grade_capital_allocation(data)

    st.divider()

    # Grade display
    col1, col2 = st.columns([1, 3])
    with col1:
        grade = grades["grade"]
        color = {"A": "🟢", "B": "🟡", "C": "🟠", "D": "🔴", "F": "⚫"}.get(grade, "⚪")
        st.metric("Overall Grade", f"{color} {grade}")
        st.metric("Total Score", f"{grades['total']} / 100")

    with col2:
        scores = grades["scores"]
        df = pd.DataFrame(list(scores.items()), columns=["Category", "Score"])
        fig = px.bar(
            df, x="Category", y="Score",
            title="Capital Allocation Breakdown",
            color="Score",
            color_continuous_scale="RdYlGn",
            range_y=[0, 20]
        )
        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # Raw metrics
    st.subheader("📊 Key Metrics")
    col_a, col_b, col_c, col_d, col_e = st.columns(5)
    with col_a:
        fcf = data.get("fcf")
        st.metric("Free Cash Flow", f"${fcf/1e9:.1f}B" if fcf else "N/A")
        st.metric("Operating Cash Flow", f"${data['operating_cashflow']/1e9:.1f}B" if data.get('operating_cashflow') else "N/A")
    with col_b:
        st.metric("Total Debt", f"${data['total_debt']/1e9:.1f}B" if data.get('total_debt') else "N/A")
        st.metric("Total Cash", f"${data['total_cash']/1e9:.1f}B" if data.get('total_cash') else "N/A")
    with col_c:
        dy = data.get("dividend_yield")
        st.metric("Dividend Yield", f"{dy*100:.1f}%" if dy else "N/A")
        pr = data.get("payout_ratio")
        st.metric("Payout Ratio", f"{pr*100:.1f}%" if pr else "N/A")
    with col_d:
        buybacks = data.get("buybacks")
        mcap = data.get("market_cap") or 1
        st.metric("Share Buybacks (TTM)", f"${buybacks/1e9:.1f}B" if buybacks else "N/A")
        st.metric("Buyback Yield", f"{(buybacks/mcap)*100:.1f}%" if buybacks else "N/A")
    with col_e:
        rg = data.get("revenue_growth")
        st.metric("Revenue Growth", f"{rg*100:.1f}%" if rg else "N/A")
        eg = data.get("earnings_growth")
        st.metric("Earnings Growth", f"{eg*100:.1f}%" if eg else "N/A")

    st.divider()

    # AI Memo
    st.subheader("🧠 AI Capital Allocation Memo")
    with st.spinner("Generating memo..."):
        memo = generate_memo(data, grades)
        st.markdown(memo)
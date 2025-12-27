import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from textblob import TextBlob

# ===============================
# 산업별 대표 기업 (업종 평균)
# ===============================
SECTOR_PEERS = {
    "Technology": ["AAPL", "MSFT", "GOOGL", "NVDA", "META"],
    "Financial Services": ["JPM", "BAC", "WFC", "C"],
    "Consumer Cyclical": ["AMZN", "TSLA", "HD", "MCD"],
    "Healthcare": ["JNJ", "PFE", "MRK", "ABBV"]
}

# ===============================
# 안전한 값 추출 함수
# ===============================
def safe_get(df, key):
    try:
        return df.loc[key].iloc[0]
    except:
        return None

# ===============================
# 재무 지표 계산 (분기 데이터 사용)
# ===============================
def calculate_financial_metrics(ticker):
    stock = yf.Ticker(ticker)
    info = stock.info

    # 🔑 분기 데이터 (안정적)
    f = stock.quarterly_financials
    b = stock.quarterly_balance_sheet

    net_income = safe_get(f, "Net Income")
    operating_income = safe_get(f, "Operating Income")
    assets = safe_get(b, "Total Assets")
    equity = safe_get(b, "Total Stockholder Equity")
    liabilities = safe_get(b, "Total Liab")

    roa = net_income / assets * 100 if net_income and assets else None
    roe = net_income / equity * 100 if net_income and equity else None
    roc = operating_income / (assets - liabilities) * 100 if operating_income and assets and liabilities else None
    debt_ratio = liabilities / assets * 100 if liabilities and assets else None

    return {
        "name": info.get("longName", ticker),
        "sector": info.get("sector", "Technology"),
        "ROA": round(roa, 2) if roa else None,
        "ROE": round(roe, 2) if roe else None,
        "ROC": round(roc, 2) if roc else None,
        "Debt Ratio": round(debt_ratio, 2) if debt_ratio else None,
        "PER": info.get("trailingPE"),
        "PBR": info.get("priceToBook")
    }

# ===============================
# 산업 평균 계산
# ===============================
def industry_average(sector):
    if sector not in SECTOR_PEERS:
        sector = "Technology"  # fallback

    roa_list, roe_list = [], []

    for ticker in SECTOR_PEERS[sector]:
        try:
            s = yf.Ticker(ticker)
            f = s.quarterly_financials
            b = s.quarterly_balance_sheet

            ni = safe_get(f, "Net Income")
            a = safe_get(b, "Total Assets")
            e = safe_get(b, "Total Stockholder Equity")

            if ni and a:
                roa_list.append(ni / a * 100)
            if ni and e:
                roe_list.append(ni / e * 100)
        except:
            continue

    return (
        round(np.mean(roa_list), 2) if roa_list else None,
        round(np.mean(roe_list), 2) if roe_list else None
    )

# ===============================
# 뉴스 감성 분석 (임계값 완화)
# ===============================
def analyze_news_sentiment(ticker):
    stock = yf.Ticker(ticker)
    news = stock.news[:7]

    if not news:
        return 0

    scores = []
    for n in news:
        title = n.get("title", "")
        scores.append(TextBlob(title).sentiment.polarity)

    return round(np.mean(scores), 3)

# ===============================
# 저평가 판단
# ===============================
def valuation_judgement(per, pbr):
    result = []

    if per:
        result.append(f"PER 기준: {'저평가(15 미만)' if per < 15 else '고평가(15 이상)'} (현재 PER: {round(per,2)})")
        
    else:
        result.append("PER 데이터 없음")

    if pbr:
        result.append(f"PBR 기준: {'저평가(1 미만)' if pbr < 1 else '고평가(1 이상)'} (현재 PBR: {round(pbr,2)})")
        
    else:
        result.append("PBR 데이터 없음")

    return result

# ===============================
# Streamlit UI
# ===============================
st.set_page_config(page_title="주식 성장 가능성 분석", layout="centered")
st.title("📈 주식 성장 가능성 분석 웹앱")

ticker = st.text_input("종목 코드 입력 (예: AAPL)")

if ticker:
    try:
        ticker = ticker.upper()
        metrics = calculate_financial_metrics(ticker)
        industry_roa, industry_roe = industry_average(metrics["sector"])
        sentiment = analyze_news_sentiment(ticker)

        st.subheader(f"🏢 {metrics['name']} ({ticker})")
        st.caption(f"산업 분류: {metrics['sector']}")

        # ===============================
        # 재무 지표 테이블
        # ===============================
        df = pd.DataFrame({
            "지표": ["ROA", "ROE", "ROC", "부채비율", "PER", "PBR"],
            "값": [
                metrics["ROA"],
                metrics["ROE"],
                metrics["ROC"],
                metrics["Debt Ratio"],
                metrics["PER"],
                metrics["PBR"]
            ]
        })
        st.table(df)

        # ===============================
        # ROA · ROE · PER 바 차트
        # ===============================
        st.subheader("📊 ROA · ROE · PER 비교")

        labels = ["ROA", "ROE", "PER"]
        values = [
            metrics["ROA"] or 0,
            metrics["ROE"] or 0,
            metrics["PER"] or 0
        ]

        plt.figure()
        plt.bar(labels, values)
        plt.ylabel("Value")
        st.pyplot(plt)

        # ===============================
        # 산업 평균 비교
        # ===============================
        st.subheader("🏭 산업 평균 대비 수익성")

        if industry_roa and industry_roe:
            x = np.arange(2)
            width = 0.35

            plt.figure()
            plt.bar(x - width/2, [metrics["ROA"], metrics["ROE"]], width, label="Company")
            plt.bar(x + width/2, [industry_roa, industry_roe], width, label="Industry Avg")
            plt.xticks(x, ["ROA", "ROE"])
            plt.legend()
            st.pyplot(plt)
        else:
            st.info("산업 평균 데이터가 부족합니다.")

        # ===============================
        # 저평가 판단
        # ===============================
        st.subheader("💰 저평가 여부 판단")
        for r in valuation_judgement(metrics["PER"], metrics["PBR"]):
            st.write("•", r)

        # ===============================
        # 뉴스 기반 성장 평가
        # ===============================
        st.subheader("📰 최근 뉴스 기반 성장 평가")

        if sentiment > 0.05:
            st.success(f"긍정적 ({sentiment})")
        elif sentiment < -0.05:
            st.error(f"부정적 ({sentiment})")
        else:
            st.info(f"중립 ({sentiment})")

        st.caption("※ 본 분석은 공개 데이터를 활용한 참고용 분석입니다.")
        st.caption(
            """
            **ROA**: 기업이 보유한 자산을 활용해 얼마나 효율적으로 이익을 냈는지 나타내는 지표  
            **ROE**: 주주가 투자한 자기자본 대비 수익성을 나타내는 지표  
            **ROC**: 실제 투입된 자본 대비 영업이익 창출 능력을 나타내는 지표  

            **PER**: 주가가 기업의 이익 대비 얼마나 높은지 평가하는 지표  
            **PBR**: 주가가 장부가치 대비 고평가·저평가 되었는지를 나타내는 지표  

            ※ 본 분석은 공개 재무 데이터 기반 참고용이며 투자 판단의 근거가 될 수 없습니다.
            """
        )
    except Exception as e:
        st.error(f"❌ 오류 발생: {e}")

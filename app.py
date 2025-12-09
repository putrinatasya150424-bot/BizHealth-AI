import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import os
from dotenv import load_dotenv
from groq import Groq

# Setup
st.set_page_config(page_title="SME Financial Health AI", page_icon="🏢", layout="wide")
st.title("🏢 Financial Health Analyzer – AI for SMEs")
st.write("Upload Financial Statements & get AI-driven insights!")

# Load API Key
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    st.error("🚨 API Key missing! Add it in .env or Streamlit Secrets")
    st.stop()

client = Groq(api_key=GROQ_API_KEY)

# Upload File
uploaded = st.file_uploader("📂 Upload Excel (.xlsx) - Income & Balance Sheets", type=["xlsx"])

required_income = ["Period","Revenue","COGS","OperatingExpense","InterestExpense","TaxExpense"]
required_balance = ["Period","CurrentAssets","Inventory","TotalAssets","CurrentLiabilities","TotalLiabilities","ShareholdersEquity"]

def safe_num(x):
    try: return float(x)
    except: return 0.0

if uploaded:
    xls = pd.ExcelFile(uploaded)

    if not {"IncomeStatement", "BalanceSheet"}.issubset(xls.sheet_names):
        st.error("⚠️ Sheet harus bernama: IncomeStatement & BalanceSheet")
        st.stop()

    df_inc = pd.read_excel(xls, "IncomeStatement").fillna(0)
    df_bal = pd.read_excel(xls, "BalanceSheet").fillna(0)

    # Validate Columns
    if not all(c in df_inc.columns for c in required_income):
        st.error("⚠️ IncomeSheet wajib ada kolom: " + ", ".join(required_income))
        st.stop()
    if not all(c in df_bal.columns for c in required_balance):
        st.error("⚠️ BalanceSheet wajib ada kolom: " + ", ".join(required_balance))
        st.stop()

    # Calculation
    df_inc["GrossProfit"] = df_inc["Revenue"] - df_inc["COGS"]
    df_inc["OperatingIncome"] = df_inc["GrossProfit"] - df_inc["OperatingExpense"]
    df_inc["NetIncome"] = df_inc["OperatingIncome"] - df_inc["InterestExpense"] - df_inc["TaxExpense"]

    df_inc["GrossMargin"] = df_inc["GrossProfit"] / df_inc["Revenue"]
    df_inc["NetMargin"] = df_inc["NetIncome"] / df_inc["Revenue"]

    latest = df_bal.iloc[-1]
    TA, SE, TL = latest["TotalAssets"], latest["ShareholdersEquity"], latest["TotalLiabilities"]
    df_bal["CurrentRatio"] = df_bal["CurrentAssets"] / df_bal["CurrentLiabilities"]
    df_bal["DebtToEquity"] = df_bal["TotalLiabilities"] / df_bal["ShareholdersEquity"]

    # Health Score (simple index)
    health_score = (
        (df_bal["CurrentRatio"].iloc[-1] / 2) * 40 +
        (df_inc["NetMargin"].iloc[-1] * 100) * 40 +
        (df_bal["DebtToEquity"].iloc[-1] < 2) * 20
    )
    health_score = max(0, min(100, round(health_score, 1)))

    # Show Data
    st.subheader("📊 Processed Income Statement")
    st.dataframe(df_inc)

    st.subheader("📘 Key Ratios")
    ratio_data = {
        "Current Ratio": df_bal["CurrentRatio"].iloc[-1],
        "Debt to Equity": df_bal["DebtToEquity"].iloc[-1],
        "Net Margin": df_inc["NetMargin"].iloc[-1],
        "Health Score": health_score
    }
    st.table(pd.DataFrame.from_dict(ratio_data, orient="index", columns=["Value"]))

    # Visualization
    st.subheader("📈 Profit Trend")
    fig = px.line(df_inc, x="Period", y=["Revenue","GrossProfit","NetIncome"],
                  markers=True, title="Revenue to Net Income Trend")
    st.plotly_chart(fig)

    # ====================
    # AI SUMMARY
    # ====================
    st.subheader("🤖 AI Financial Analysis Summary")
    ai_prompt = f"""
    You are an expert financial analyst.
    Provide insights based on these performance metrics:

    Income Statement:
    {df_inc.to_string(index=False)}

    Balance Ratios:
    Current Ratio: {ratio_data['Current Ratio']}
    Debt/Equity: {ratio_data['Debt to Equity']}
    Net Margin: {ratio_data['Net Margin']}
    Health Score: {health_score}

    Write insights + recommendations for SME owners (simple Bahasa Indonesia).
    """

    summary = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": ai_prompt}]
    )
    st.write(summary.choices[0].message.content)

    # ====================
    # AI Q&A
    # ====================
    st.subheader("💬 Ask AI anything about your financial data")
    question = st.text_input("Tanya AI terkait hasil keuangan kamu:")

    if question:
        q_prompt = f"""
        Data Keuangan:
        Income:
        {df_inc.to_string(index=False)}

        Rasio:
        {ratio_data}

        Pertanyaan:
        {question}
        """
        answer = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": q_prompt}]
        )
        st.success(answer.choices[0].message.content)

else:
    st.info("Unggah Excel untuk mulai analisis 📂")

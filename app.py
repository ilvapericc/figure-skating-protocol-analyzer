import re
import matplotlib.pyplot as plt
import pandas as pd
import pdfplumber
import streamlit as st

st.set_page_config(
    page_title="ISU Protocol Analyzer", page_icon="⛸️", layout="wide"
)
st.title("⛸️ ISU Figure Skating Protocol Analyzer")
st.write(
    "Upload an official ISU *Judges Details per Skater* PDF to analyze technical elements, compare skaters, and inspect judge scoring patterns."
)

uploaded_file = st.file_uploader("Upload ISU PDF protocol", type="pdf")

def parse_isu_pdf(file):
    data = []
    current_skater = "Unknown"

    with pdfplumber.open(file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text:
                continue

            for line in text.split("\n"):
                line = line.strip()

                # Prepoznavanje imena klizača i oznake pod Nation (hvata JPN, EST, GEO, ali i AIN2)
                match_skater = re.match(
                    r"^(\d+)\s+([A-Za-z\s\-\']+?)\s+([A-Z0-9]{3,4})\s+\d+\s+\d+\.\d{2}",
                    line,
                )
                if match_skater:
                    name = match_skater.group(2).strip()
                    nation = match_skater.group(3)
                    current_skater = f"{name} ({nation})"
                    continue

                # Prepoznavanje elemenata (hvata i Info oznake poput F, !, q, <, << prije Base Valuea te 'x' nakon njega)
                match_element = re.match(
                    r"^(\d+)\s+([A-Za-z0-9\+<>!*q]+)\s+(?:[A-Za-z<>!*q]+\s+)?(\d+\.\d{2})\s+(?:x\s+)?(-?\d+\.\d{2})\s+((?:-?\d\s+){9})(\d+\.\d{2})$",
                    line,
                )
                if match_element:
                    element = match_element.group(2)
                    bv = float(match_element.group(3))
                    goe = float(match_element.group(4))
                    judges = [int(x) for x in match_element.group(5).strip().split()]
                    total = float(match_element.group(6))

                    row = {
                        "Skater": current_skater,
                        "Element": element,
                        "Base Value": bv,
                        "GOE": goe,
                        "Total": total,
                    }
                    for i, score in enumerate(judges, start=1):
                        row[f"J{i}"] = score
                    data.append(row)

    return pd.DataFrame(data)

if uploaded_file is not None:
    df = parse_isu_pdf(uploaded_file)

    if df.empty:
        st.error(
            "Could not extract elements. Please upload an official ISU Judges Details PDF."
        )
    else:
        st.success(
            f"Successfully parsed {len(df)} elements across {df['Skater'].nunique()} skaters!"
        )

        # --- SEKCIJA 1: Tablica i filtriranje ---
        skaters_list = list(df["Skater"].unique())
        selected_skater = st.selectbox(
            "Filter elements by Skater:", ["All Skaters"] + skaters_list
        )
        filtered_df = (
            df
            if selected_skater == "All Skaters"
            else df[df["Skater"] == selected_skater]
        )
        st.dataframe(filtered_df, use_container_width=True)

        col1, col2 = st.columns(2)

        # --- SEKCIJA 2: Analiza sudaca ---
        with col1:
            st.subheader("Judge Panel Strictness (Average GOE)")
            judges_cols = ["J1", "J2", "J3", "J4", "J5", "J6", "J7", "J8", "J9"]
            avg_judges = filtered_df[judges_cols].mean()

            fig1, ax1 = plt.subplots(figsize=(6, 4))
            avg_judges.plot(kind="bar", color="#4A90E2", edgecolor="black", ax=ax1)
            ax1.set_ylabel("Average GOE (-5 to +5)")
            ax1.grid(axis="y", linestyle="--", alpha=0.6)
            plt.xticks(rotation=0)
            st.pyplot(fig1)

        # --- SEKCIJA 3: Usporedba Base Value vs GOE po klizaču ---
        with col2:
            st.subheader("Technical Breakdown: Base Value vs. GOE")
            summary = df.groupby("Skater")[["Base Value", "GOE"]].sum()

            fig2, ax2 = plt.subplots(figsize=(6, 4))
            summary.plot(
                kind="bar", stacked=True, color=["#2C3E50", "#18BC9C"], ax=ax2
            )
            ax2.set_ylabel("Total Element Points")
            ax2.grid(axis="y", linestyle="--", alpha=0.6)
            plt.xticks(rotation=30, ha="right")
            st.pyplot(fig2)

        # --- Preuzimanje CSV-a ---
        csv = filtered_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download Parsed Data (CSV)",
            data=csv,
            file_name="isu_skating_analysis.csv",
            mime="text/csv",
        )

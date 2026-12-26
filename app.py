import re
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pdfplumber
import streamlit as st

st.set_page_config(
    page_title="ISU Protocol Analyzer", page_icon="⛸️", layout="wide"
)
st.title("⛸️ ISU Figure Skating Protocol Analyzer")
st.write(
    "Upload an official ISU *Judges Details per Skater* PDF to inspect the full leaderboard, technical elements, Program Components (PCS), and Head-to-Head skater comparisons."
)

uploaded_file = st.file_uploader("Upload ISU PDF protocol", type="pdf")


def parse_isu_pdf(file):
    elements_data = []
    summary_data = []
    pcs_data = []

    current_skater = "Unknown"
    current_pcs = {}

    with pdfplumber.open(file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text:
                continue

            for line in text.split("\n"):
                line = line.strip()

                # 1. Zaglavlje klizača (Rank, Name, Nation, Starting Number, TSS, TES, PCS, Deductions)
                match_skater = re.match(
                    r"^(\d+)\s+([A-Za-z\s\-\']+?)\s+([A-Z0-9]{3,4})\s+(\d+)\s+(\d+\.\d{2})\s+(\d+\.\d{2})\s+(\d+\.\d{2})\s+(-?\d+\.\d{2})$",
                    line,
                )
                if match_skater:
                    rank = int(match_skater.group(1))
                    name = match_skater.group(2).strip()
                    nation = match_skater.group(3)
                    tss = float(match_skater.group(5))
                    tes = float(match_skater.group(6))
                    pcs = float(match_skater.group(7))
                    ded = float(match_skater.group(8))

                    current_skater = f"{name} ({nation})"
                    current_pcs = {"Skater": current_skater}

                    summary_data.append({
                        "Rank": rank,
                        "Skater": current_skater,
                        "Total Score": tss,
                        "Technical (TES)": tes,
                        "Components (PCS)": pcs,
                        "Deductions": ded,
                    })
                    continue

                # 2. Tehnički elementi (skokovi, piruete, koraci)
                match_element = re.match(
                    r"^(\d+)\s+([A-Za-z0-9\+<>!*q]+)\s+(?:[A-Za-z<>!*q]+\s+)?(\d+\.\d{2})\s+(?:x\s+)?(-?\d+\.\d{2})\s+((?:-?\d\s+){9})(\d+\.\d{2})$",
                    line,
                )
                if match_element:
                    element = match_element.group(2)
                    bv = float(match_element.group(3))
                    goe = float(match_element.group(4))
                    total = float(match_element.group(6))

                    elements_data.append({
                        "Skater": current_skater,
                        "Element": element,
                        "Base Value": bv,
                        "GOE": goe,
                        "Total": total,
                    })
                    continue

                # 3. Program Components (Composition, Presentation, Skating Skills)
                match_pcs = re.match(
                    r"^(Composition|Presentation|Skating Skills)\s+\d+\.\d{2}\s+(?:(?:\d+\.\d{2}\s+){9})(\d+\.\d{2})$",
                    line,
                )
                if match_pcs:
                    comp_name = match_pcs.group(1)
                    comp_avg = float(match_pcs.group(2))
                    current_pcs[comp_name] = comp_avg

                    if len(current_pcs) == 4:  # Skater + sve 3 komponente
                        pcs_data.append(current_pcs.copy())

    return (
        pd.DataFrame(summary_data),
        pd.DataFrame(elements_data),
        pd.DataFrame(pcs_data),
    )


if uploaded_file is not None:
    df_summary, df_elements, df_pcs = parse_isu_pdf(uploaded_file)

    if df_summary.empty or df_elements.empty:
        st.error(
            "Could not extract full protocol data. Please upload an official ISU Judges Details PDF."
        )
    else:
        st.success(
            f"Loaded {len(df_summary)} skaters and {len(df_elements)} executed elements!"
        )

        # --- 1. UKUPNI POREDAK (LEADERBOARD) ---
        st.header("🏆 Event Leaderboard & Score Breakdown")
        col_lead1, col_lead2 = st.columns([1.2, 1])

        with col_lead1:
            st.dataframe(df_summary, use_container_width=True, hide_index=True)

        with col_lead2:
            fig_lead, ax_lead = plt.subplots(figsize=(6, 3.8))
            plot_df = df_summary.set_index("Skater")[
                ["Technical (TES)", "Components (PCS)"]
            ]
            plot_df.plot(
                kind="bar",
                stacked=True,
                color=["#2C3E50", "#18BC9C"],
                ax=ax_lead,
            )
            ax_lead.set_ylabel("Points")
            ax_lead.set_title("TES vs. PCS Contribution")
            ax_lead.grid(axis="y", linestyle="--", alpha=0.6)
            plt.xticks(rotation=25, ha="right")
            st.pyplot(fig_lead)

        st.divider()

        # --- 2. HEAD-TO-HEAD USPOREDBA DVIJU KLIZAČICA ---
        st.header("⚔️ Head-to-Head Skater Comparison")
        skaters_list = list(df_summary["Skater"].unique())

        if len(skaters_list) >= 2:
            c1, c2 = st.columns(2)
            with c1:
                skater_a = st.selectbox(
                    "Select Skater A:", skaters_list, index=0
                )
            with c2:
                skater_b = st.selectbox(
                    "Select Skater B:", skaters_list, index=1
                )

            sum_a = df_summary[df_summary["Skater"] == skater_a].iloc[0]
            sum_b = df_summary[df_summary["Skater"] == skater_b].iloc[0]

            bv_a = df_elements[df_elements["Skater"] == skater_a][
                "Base Value"
            ].sum()
            bv_b = df_elements[df_elements["Skater"] == skater_b][
                "Base Value"
            ].sum()
            goe_a = df_elements[df_elements["Skater"] == skater_a]["GOE"].sum()
            goe_b = df_elements[df_elements["Skater"] == skater_b]["GOE"].sum()

            m1, m2, m3, m4 = st.columns(4)
            m1.metric(
                "Total Score (A vs B)",
                f"{sum_a['Total Score']:.2f}",
                f"{sum_a['Total Score'] - sum_b['Total Score']:+.2f} vs B",
            )
            m2.metric(
                "Base Value (A vs B)",
                f"{bv_a:.2f}",
                f"{bv_a - bv_b:+.2f} vs B",
            )
            m3.metric(
                "Total GOE (A vs B)",
                f"{goe_a:.2f}",
                f"{goe_a - goe_b:+.2f} vs B",
            )
            m4.metric(
                "Components PCS (A vs B)",
                f"{sum_a['Components (PCS)']:.2f}",
                f"{sum_a['Components (PCS)'] - sum_b['Components (PCS)']:+.2f} vs B",
            )

            # Usporedni graf po kategorijama + Program Components
            comp_col1, comp_col2 = st.columns(2)

            with comp_col1:
                st.subheader("Technical & PCS Comparison")
                categories = ["Base Value", "Total GOE", "Components (PCS)"]
                vals_a = [bv_a, goe_a, sum_a["Components (PCS)"]]
                vals_b = [bv_b, goe_b, sum_b["Components (PCS)"]]

                x = np.arange(len(categories))
                width = 0.35
                fig_h2h, ax_h2h = plt.subplots(figsize=(6, 4))
                ax_h2h.bar(
                    x - width / 2,
                    vals_a,
                    width,
                    label=skater_a,
                    color="#3498DB",
                )
                ax_h2h.bar(
                    x + width / 2,
                    vals_b,
                    width,
                    label=skater_b,
                    color="#E74C3C",
                )
                ax_h2h.set_xticks(x)
                ax_h2h.set_xticklabels(categories)
                ax_h2h.set_ylabel("Points")
                ax_h2h.legend()
                ax_h2h.grid(axis="y", linestyle="--", alpha=0.6)
                st.pyplot(fig_h2h)

            with comp_col2:
                st.subheader("Program Components (0–10 Scale)")
                if not df_pcs.empty:
                    pcs_a = df_pcs[df_pcs["Skater"] == skater_a].iloc[0]
                    pcs_b = df_pcs[df_pcs["Skater"] == skater_b].iloc[0]

                    pcs_cats = [
                        "Composition",
                        "Presentation",
                        "Skating Skills",
                    ]
                    p_vals_a = [pcs_a[c] for c in pcs_cats]
                    p_vals_b = [pcs_b[c] for c in pcs_cats]

                    x_p = np.arange(len(pcs_cats))
                    fig_pcs, ax_pcs = plt.subplots(figsize=(6, 4))
                    ax_pcs.bar(
                        x_p - width / 2,
                        p_vals_a,
                        width,
                        label=skater_a,
                        color="#3498DB",
                    )
                    ax_pcs.bar(
                        x_p + width / 2,
                        p_vals_b,
                        width,
                        label=skater_b,
                        color="#E74C3C",
                    )
                    ax_pcs.set_ylim(0, 10.5)
                    ax_pcs.set_xticks(x_p)
                    ax_pcs.set_xticklabels(pcs_cats)
                    ax_pcs.set_ylabel("Average Judge Mark")
                    ax_pcs.legend()
                    ax_pcs.grid(axis="y", linestyle="--", alpha=0.6)
                    st.pyplot(fig_pcs)

            # Tablice elemenata jedna pored druge
            el_col1, el_col2 = st.columns(2)
            with el_col1:
                st.markdown(f"**Elements: {skater_a}**")
                st.dataframe(
                    df_elements[df_elements["Skater"] == skater_a].drop(
                        columns=["Skater"]
),
use_container_width=True,
hide_index=True,
)
with el_col2:
st.markdown(f"Elements: {skater_b}")
st.dataframe(
df_elements[df_elements["Skater"] == skater_b].drop(
columns=["Skater"]
),
use_container_width=True,
hide_index=True,
)
st.divider()
# --- 3. SVE KOMPONENTE PROGRAMA I PREUZIMANJE ---
st.header("🎨 All Skaters: Program Components (PCS)")
if not df_pcs.empty:
st.dataframe(df_pcs, use_container_width=True, hide_index=True)
csv = df_elements.to_csv(index=False).encode("utf-8")
st.download_button(
"Download All Executed Elements (CSV)",
data=csv,
file_name="isu_protocol_elements.csv",
mime="text/csv",
)
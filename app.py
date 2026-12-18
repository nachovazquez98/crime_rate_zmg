"""Incidencia delictiva en México: punto de entrada de la app.

    streamlit run app.py
"""
import streamlit as st

st.set_page_config(page_title="Incidencia delictiva en México", page_icon=":material/query_stats:",
                   layout="wide")

from incidencia.app import main  # noqa: E402

main()

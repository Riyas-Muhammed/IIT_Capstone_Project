import sys
import json
import pandas as pd
from pathlib import Path
import streamlit as st

sys.path.insert(0, str(Path.cwd()))

config_path = Path(__file__).parent.parent / "config" / "config.json"
with open(config_path, "r") as f:
    config = json.load(f)


def order_history():
    file_path = Path(config["order_history"])
    df = pd.read_excel(file_path)
    if len(df) > 1:
        for _, row in df.iloc[::-1].iterrows():
            with st.container(height=200):
                left, midle, right = st.columns([1,2,1])
                with left:    
                    st.subheader(row["Product Name"])
                    st.write("Ordered on: ",pd.to_datetime(row["Date"]).strftime("%d-%m-%Y"))
                with midle:
                    st.write(row["Description"])
                with right:
                    raw_path = str(row["Image path"]).strip()
                    img_path = Path(raw_path)
                    if not img_path.is_absolute():
                        img_path = Path(__file__).parent.parent / img_path
                    if img_path.exists():
                        st.image(str(img_path), width="stretch")
                    else:
                        st.image("https://via.placeholder.com/300x200?text=No+Image", width="stretch")
                st.write(row["Product Type"], " > ", row["Category"], " > ", row["Sub Category"])
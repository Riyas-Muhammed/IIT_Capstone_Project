import sys
import json
import streamlit as st
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from mcpserver.mcp_server import update_points
from modules.utils import update_order_history

def marketplace_items():
    config_path = Path(__file__).parent.parent / "config" / "config.json"
    with open(config_path, "r") as f:
        config = json.load(f)

    user_name = config.get('employee')
    points = config.get('points_available')
    data_path = Path(__file__).parent.parent / config["products_DB"]
    cart_path = Path(__file__).parent.parent / config["cart_path"]

    def get_cart():
        if cart_path.exists() and cart_path.stat().st_size > 0:
            with open(cart_path, "r") as f:
                return json.load(f)
        return []
    
    def add_to_cart(product: dict):
        cart = get_cart()
        cart.append(product)
        with open(cart_path, "w") as f:
            json.dump(cart, f, indent=2)

    
    @st.dialog("Order Confirmation")
    def show_product_dialog(product):
        img_path = Path(str(product["Image path"]).strip())
        if img_path.exists():
            st.image(str(img_path), width=250)

        st.markdown(f"### {product['Product Name']}")
        st.markdown(f"**Category:** {product['Category']}")
        st.markdown(f"**Sub Category:** {product['Sub Category']}")
        st.markdown(f"**Type:** {product['Product Type']}")
        st.markdown(f"**Price:** ₹ {int(product['Price in INR']):,}")
        st.markdown(f"**Details:** {product['Description']}")
        st.divider()

        st.markdown(f"**Points available:** {points}")
        if int(points) > int(product['Price in INR']):
            st.warning("Please confirm your purchase below.")
            if st.button("Confirm Purchase", type="primary", width="stretch"):
                update_points(int(product['Price in INR']))
                update_order_history(product, "Marketplace")
                st.success("Order placed successfully!")
                st.session_state.buy_product = None
                st.rerun()
        else:
            st.warning("You dont have enough points to purchase this product.")
            return

    @st.dialog("Cart Confirmation")
    def show_cart_dialog(product):
        img_path = Path(str(product["Image path"]).strip())
        if img_path.exists():
            st.image(str(img_path), width=250)

        st.markdown(f"### {product['Product Name']}")
        st.markdown(f"**Category:** {product['Category']}")
        st.markdown(f"**Sub Category:** {product['Sub Category']}")
        st.markdown(f"**Type:** {product['Product Type']}")
        st.markdown(f"**Price:** ₹ {int(product['Price in INR']):,}")
        st.markdown(f"**Details:** {product['Description']}")
        st.divider()

        st.markdown(f"**Points available:** {points}")
        st.warning("Please proceed to add the item to cart.")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Proceed", type="primary", width="stretch"):
                add_to_cart(product)
                st.session_state.cart_product = None
                st.toast("Item added to your Cart!", icon="✅")
                st.rerun()
        with col2:
            if st.button("Cancel", width="stretch"):
                st.session_state.cart_product = None
                st.rerun()

    try:
        df = pd.read_excel(data_path)
        df.columns = df.columns.str.strip()

        if "buy_product" not in st.session_state:
            st.session_state.buy_product = None

        if "cart_product" not in st.session_state:
                    st.session_state.cart_product = None

        COLS_PER_ROW = 3
        rows = [df.iloc[i:i+COLS_PER_ROW] for i in range(0, len(df), COLS_PER_ROW)]

        for row in rows:
            cols = st.columns(COLS_PER_ROW)
            for col, (_, product) in zip(cols, row.iterrows()):
                with col:
                    raw_path = str(product["Image path"]).strip()
                    img_path = Path(raw_path)
                    if not img_path.is_absolute():
                        img_path = Path(__file__).parent.parent / img_path
                    if img_path.exists():
                        st.image(str(img_path), width="stretch")
                    else:
                        st.image("https://via.placeholder.com/300x200?text=No+Image", width="stretch")

                    st.markdown(f"**{product['Product Name']}**")
                    st.markdown(f"{product['Category']}  -  {product['Product Type']}")
                    st.markdown(f"Price: ₹ {int(product['Price in INR']):,}")
                    btn1, btn2 = st.columns(2)
                    with btn1:
                        if st.button("Add to Cart", key=f"cart_{product['Product Name']}"):
                            st.session_state.cart_product = product.to_dict()
                    with btn2:
                        if st.button("Buy Now", key=f"buy_{product['Product Name']}", type="primary"):
                            st.session_state.buy_product = product.to_dict()
                    st.markdown("---")

        if st.session_state.buy_product:
            show_product_dialog(st.session_state.buy_product)
            
        if st.session_state.cart_product:
            show_cart_dialog(st.session_state.cart_product)
            
        
    except FileNotFoundError:
        st.error("Products database not found. Please ensure `data/Products_DB.xlsx` exists.")

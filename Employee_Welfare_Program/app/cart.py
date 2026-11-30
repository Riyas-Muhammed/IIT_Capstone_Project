import sys
import json
from pathlib import Path
import streamlit as st

sys.path.insert(0, str(Path.cwd()))
from mcpserver.mcp_server import update_points
from modules.utils import update_order_history

config_path = Path(__file__).parent.parent / "config" / "config.json"
with open(config_path, "r") as f:
    config = json.load(f)


def delete_cart_item(item_index):
    """
    Delete the item from cart list based on index
    """
    file_path = Path(config["cart_path"])
    with open(file_path, "r") as f:
        cart = json.load(f)

    cart.pop(item_index)

    with open(file_path, "w") as f:
        json.dump(cart, f, indent=4)

def cart_items():
    file_path = Path(config["cart_path"])
    with open(file_path, "r") as f:
        cart_items = json.load(f)

    if len(cart_items)>0:
        for index, item in enumerate(cart_items):
            with st.container(height=300):
                left, right = st.columns([3,1])
                with left:    
                    st.subheader(item["Product Name"])
                    st.write("INR: ",str(item["Price in INR"]))
                    st.write(item["Description"])
                    st.write(item["Product Type"], " > ", item["Category"], " > ", item["Sub Category"])
                with right:
                    st.image(str(item["Image path"]), width="stretch")
                    btn1, btn2 = st.columns(2)
                    with btn1:
                        if st.button("Delete", width="stretch"):
                            delete_cart_item(index)
                            st.rerun()
                    with btn2:
                        if st.button("Buy", width="stretch"):
                            points = config.get('points_available')
                            if int(points) > int(item['Price in INR']):    
                                update_order_history(item, "Marketplace")
                                update_points(int(item["Price in INR"]))
                                delete_cart_item(index)
                                st.rerun()
                            else:
                                st.toast("You dont have enough points to purchase this product.")
import streamlit as st
import requests
import pandas as pd

# --- CONFIGURATION ---
API_URL = "http://localhost:8000"  # Ensure your backend is running on this port

st.set_page_config(
    page_title="FoodFinder App",
    page_icon="🍔",
    layout="wide"
)

# --- SESSION STATE MANAGEMENT ---
# We use session state to persist data (like the cart or selected restaurant) 
# as the user interacts with the app.
if 'page' not in st.session_state:
    st.session_state['page'] = 'home'
if 'selected_restaurant' not in st.session_state:
    st.session_state['selected_restaurant'] = None
if 'cart' not in st.session_state:
    st.session_state['cart'] = {} # Format: {itemId: {name, price, qty}}
if 'last_order_id' not in st.session_state:
    st.session_state['last_order_id'] = None

# --- NAVIGATION FUNCTIONS ---
def navigate_to(page):
    st.session_state['page'] = page

def view_restaurant(rest_id):
    st.session_state['selected_restaurant'] = rest_id
    st.session_state['cart'] = {}  # Clear cart when switching restaurants
    navigate_to('menu')

# --- API HELPER FUNCTIONS ---
def fetch_nearby_restaurants(lat, lng, radius, cuisine, limit):
    try:
        params = {
            "lat": lat, "lng": lng, 
            "radius": radius, "limit": limit
        }
        if cuisine:
            params['cuisine'] = cuisine
            
        response = requests.get(f"{API_URL}/restaurants/near", params=params)
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Error fetching restaurants: {response.text}")
            return []
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to Backend. Is main.py running?")
        return []

def fetch_restaurant_details(rest_id):
    response = requests.get(f"{API_URL}/restaurants/{rest_id}")
    if response.status_code == 200:
        return response.json()
    return None

def place_order_api(payload):
    response = requests.post(f"{API_URL}/orders/", json=payload)
    return response

# --- PAGES ---

def show_home():
    st.title("🍔 FoodFinder: Find Food Nearby")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("Search Settings")
        # Default coordinates set to New Delhi (based on your seed.py)
        lat = st.number_input("Latitude", value=30.4146, format="%.4f")
        lng = st.number_input("Longitude", value=77.9678, format="%.4f")
        radius = st.slider("Radius (meters)", 500, 10000, 5000)
        
        # Cuisine filter
        cuisine_opt = st.selectbox("Cuisine (Optional)", ["All", "Indian", "North Indian", "Punjabi", "Fast Food", "Chinese",
                                                           "Cafe", "Bakery", "Continental", "Pan-Asian", "Italian", "Mexican", "American"])
        cuisine_val = None if cuisine_opt == "All" else cuisine_opt
        
        if st.button("Find Restaurants", use_container_width=True):
            results = fetch_nearby_restaurants(lat, lng, radius, cuisine_val, 20)
            st.session_state['search_results'] = results

    with col2:
        st.subheader("Results")
        if 'search_results' in st.session_state and st.session_state['search_results']:
            results = st.session_state['search_results']
            for rest in results:
                with st.container(border=True):
                    c1, c2 = st.columns([3, 1])
                    with c1:
                        st.markdown(f"**{rest['name']}**")
                        st.caption(f"{', '.join(rest['cuisine'])} • {rest['address']}")
                        if 'dist' in rest:
                            st.caption(f"📍 {rest['dist']:.2f} meters away")
                    with c2:
                        st.markdown(f"⭐ **{rest.get('rating', 'N/A')}**")
                        if st.button("View Menu", key=rest['_id']):
                            view_restaurant(rest['_id'])
                            st.rerun()
        else:
            st.info("Adjust filters and click 'Find Restaurants' to see results.")

def show_menu():
    if not st.session_state['selected_restaurant']:
        st.warning("No restaurant selected.")
        if st.button("Go Back"):
            navigate_to('home')
            st.rerun()
        return

    # Fetch full details including menu
    rest_data = fetch_restaurant_details(st.session_state['selected_restaurant'])
    
    if not rest_data:
        st.error("Could not load restaurant details.")
        return

    st.button("← Back to Search", on_click=lambda: navigate_to('home'))
    st.title(rest_data['name'])
    st.write(f"📍 {rest_data['address']}")
    st.divider()

    col_menu, col_cart = st.columns([2, 1])

    with col_menu:
        st.subheader("Menu")
        for item in rest_data.get('menu', []):
            with st.container(border=True):
                mc1, mc2 = st.columns([3, 1])
                with mc1:
                    st.markdown(f"**{item['name']}**")
                    st.caption(item.get('desc', ''))
                    st.write(f"₹{item['price']}")
                with mc2:
                    # Quantity selector
                    current_qty = st.session_state['cart'].get(item['itemId'], {}).get('qty', 0)
                    new_qty = st.number_input("Qty", min_value=0, max_value=20, value=current_qty, key=f"qty_{item['itemId']}")
                    
                    # Update Cart Logic
                    if new_qty > 0:
                        st.session_state['cart'][item['itemId']] = {
                            "itemId": item['itemId'],
                            "name": item['name'],
                            "price": item['price'],
                            "qty": new_qty
                        }
                    elif new_qty == 0 and item['itemId'] in st.session_state['cart']:
                        del st.session_state['cart'][item['itemId']]

    with col_cart:
        st.subheader("Your Cart")
        if not st.session_state['cart']:
            st.info("Cart is empty.")
        else:
            total = 0
            for item_id, item_data in st.session_state['cart'].items():
                cost = item_data['price'] * item_data['qty']
                total += cost
                st.write(f"{item_data['name']} x{item_data['qty']} = ₹{cost}")
            
            st.divider()
            st.markdown(f"### Total: ₹{total}")

            st.subheader("Delivery Details")
            with st.form("order_form"):
                user_name = st.text_input("Name")
                phone = st.text_input("Phone Number")
                address = st.text_area("Delivery Address")
                
                submitted = st.form_submit_button("Place Order", use_container_width=True)
                
                if submitted:
                    if not user_name or not phone or not address:
                        st.error("Please fill in all details.")
                    else:
                        # Prepare Payload matching backend Pydantic model
                        items_list = [{"itemId": v['itemId'], "qty": v['qty']} for v in st.session_state['cart'].values()]
                        
                        payload = {
                            "user_name": user_name,
                            "phone": phone,
                            "restaurant_id": st.session_state['selected_restaurant'],
                            "items": items_list,
                            "delivery_address": address
                        }
                        
                        res = place_order_api(payload)
                        if res.status_code == 201:
                            st.success("Order Placed Successfully!")
                            st.session_state['last_order_id'] = res.json()['_id']
                            st.session_state['cart'] = {} # Clear cart
                            navigate_to('success')
                            st.rerun()
                        else:
                            st.error(f"Failed: {res.text}")

def show_success():
    st.balloons()
    st.title("Order Confirmed! 🚀")
    
    if st.session_state['last_order_id']:
        st.success(f"Order ID: {st.session_state['last_order_id']}")
        st.write("Keep this ID to track your order.")
    
    if st.button("Order More Food"):
        navigate_to('home')
        st.rerun()

def show_tracking():
    st.title("📦 Track Order")
    order_id = st.text_input("Enter Order ID")
    
    if st.button("Track"):
        if not order_id:
            st.warning("Please enter an ID.")
            return
            
        try:
            res = requests.get(f"{API_URL}/orders/{order_id}")
            if res.status_code == 200:
                data = res.json()
                st.divider()
                st.subheader(f"Order for {data['user_name']}")
                st.info(f"Status: {data.get('status', 'Pending')}")
                st.write(f"Total: ₹{data['total_price']}")
                
                with st.expander("Order Items"):
                    for item in data['items']:
                        st.write(f"- {item['name']} x{item['qty']}")
            else:
                st.error("Order not found.")
        except:
            st.error("Invalid ID format or server error.")

# --- MAIN APP ROUTER ---
def main():
    # Sidebar Navigation
    st.sidebar.title("Navigation")
    selection = st.sidebar.radio("Go to", ["Search Restaurants", "Track Order"])
    
    if selection == "Track Order":
        show_tracking()
    else:
        # Handle custom page flow for ordering
        if st.session_state['page'] == 'home':
            show_home()
        elif st.session_state['page'] == 'menu':
            show_menu()
        elif st.session_state['page'] == 'success':
            show_success()

if __name__ == "__main__":
    main()
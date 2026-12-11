from pathlib import Path
import base64
import html
import json
import re

import streamlit as st


st.set_page_config(page_title="Campus Vending Machine", page_icon="🥤", layout="wide")

DATA_FILE = Path(__file__).with_name("VendingMachine.json")
IMAGE_DIR = Path(__file__).parent
ROWS = "ABCD"
COLUMNS = range(1, 5)
MAX_STOCK = 10

AVAILABLE_PRODUCTS = {
    "Drinks": [
        ("Dr. Pepper", 1.50, "dp.png"), ("Coke", 1.50, "coke.jpg"),
        ("Diet Coke", 1.50, "dietCoke.jpg"), ("Coke Zero", 1.50, "cokeZero.jpg"),
        ("Sprite", 1.50, "sprite.jpg"), ("Orange Fanta", 1.50, "oFanta.jpg"),
        ("Grape Fanta", 1.50, "Gfanta.jpg"), ("Fiji Water", 1.00, "figi.jpg"),
        ("Monster Ultra White", 2.50, "monster.jpg"), ("Cold Brew Coffee", 2.50, "coffee.jpg"),
    ],
    "Snacks": [
        ("Skittles", 1.25, "skittles.jpg"), ("Nutty Buddy", 1.25, "nuttyBuddy.jpg"),
        ("M&M's", 1.50, "MnM.jpg"), ("Peanut M&M's", 1.50, "pMnM.jpg"),
        ("Doritos", 1.75, "doritos.jpg"), ("Cheetos", 1.75, "cheetos.jpg"),
        ("Lay's Classic", 1.75, "lays.jpg"), ("Reese's", 1.50, "reeses.jpg"),
        ("Cheez-Its", 1.50, "cheezit.jpg"), ("Granola Bar", 1.25, "granola.jpg"),
    ],
}
CATALOG = {
    name: (category, price, image)
    for category, items in AVAILABLE_PRODUCTS.items()
    for name, price, image in items
}


class Product:
    def __init__(self, name, quantity, price, location, category="Other", image=None):
        self.name = name
        self.quantity = int(quantity)
        self.price = float(price)
        self.location = location.upper()
        self.category = category
        self.image = image

class VendingMachine:
    version = 3
    def __init__(self, products=None, cash=0.0, cash_inventory=None):
        self.schema_version = self.version
        self.products = products if products is not None else []
        self.cash = float(cash)
        self.cash_inventory = cash_inventory or {"ones": 0, "fives": 0, "quarters": 0}

    @staticmethod
    def valid_location(location):
        return bool(re.fullmatch(r"[A-D][1-4]", location.upper()))

    def find_product(self, location):
        location = location.upper()
        return next((product for product in self.products if product.location == location), None)

    def purchase(self, location, ones=0, fives=0, quarters=0):
        product = self.find_product(location)
        if product is None:
            return False, "That slot is empty.", 0.0, {}
        if product.quantity < 1:
            return False, f"{product.name} is sold out.", 0.0, {}

        inserted = {"ones": int(ones), "fives": int(fives), "quarters": int(quarters)}
        if any(count < 0 for count in inserted.values()):
            return False, "Bill and coin counts cannot be negative.", 0.0, {}
        amount_paid_cents = inserted["ones"] * 100 + inserted["fives"] * 500 + inserted["quarters"] * 25
        price_cents = round(product.price * 100)
        if amount_paid_cents < price_cents:
            return False, f"{product.name} costs ${product.price:.2f}; the inserted amount is not enough.", 0.0, {}

        change_cents = amount_paid_cents - price_cents
        available = {key: self.cash_inventory.get(key, 0) + inserted[key] for key in inserted}
        change = {"fives": 0, "ones": 0, "quarters": 0}
        remaining = change_cents
        for denomination, value in (("fives", 500), ("ones", 100), ("quarters", 25)):
            count = min(available[denomination], remaining // value)
            change[denomination] = count
            remaining -= count * value
        if remaining:
            return False, "The machine cannot make exact change. Please use a different payment.", 0.0, {}

        for denomination in inserted:
            self.cash_inventory[denomination] = available[denomination] - change[denomination]
        product.quantity -= 1
        self.cash += product.price
        change_amount = change["fives"] * 5 + change["ones"] + change["quarters"] * 0.25
        return True, f"Enjoy your {product.name}!", round(change_amount, 2), change

    def load_change(self, ones=0, fives=0, quarters=0):
        additions = {"ones": int(ones), "fives": int(fives), "quarters": int(quarters)}
        if any(count < 0 for count in additions.values()):
            raise ValueError("Bill and coin counts cannot be negative.")
        for denomination, count in additions.items():
            self.cash_inventory[denomination] = self.cash_inventory.get(denomination, 0) + count
        self.cash += additions["ones"] + additions["fives"] * 5 + additions["quarters"] * 0.25

    def withdraw_change(self, ones=0, fives=0, quarters=0):
        removals = {"ones": int(ones), "fives": int(fives), "quarters": int(quarters)}
        if any(count < 0 for count in removals.values()):
            raise ValueError("Bill and coin counts cannot be negative.")
        if any(removals[key] > self.cash_inventory.get(key, 0) for key in removals):
            raise ValueError("The machine does not have that many bills or quarters.")
        for denomination, count in removals.items():
            self.cash_inventory[denomination] -= count
        self.cash -= removals["ones"] + removals["fives"] * 5 + removals["quarters"] * 0.25

    def withdraw_all_cash(self):
        withdrawn = self.cash
        self.cash = 0.0
        self.cash_inventory = {"ones": 0, "fives": 0, "quarters": 0}
        return withdrawn

    def restock(self, location, quantity):
        product = self.find_product(location)
        if product is None:
            raise ValueError("That slot is empty. Add a product to it first.")
        if quantity < 1 or product.quantity + quantity > MAX_STOCK:
            raise ValueError(f"Each slot can hold at most {MAX_STOCK} items.")
        product.quantity += quantity

    def add_product(self, product):
        if not self.valid_location(product.location):
            raise ValueError("Use a slot from A1 to D4 (A1 is the top-left slot).")
        if self.find_product(product.location):
            raise ValueError(f"Slot {product.location} is already occupied.")
        if not 0 <= product.quantity <= MAX_STOCK:
            raise ValueError(f"Starting stock must be between 0 and {MAX_STOCK}.")
        if any(existing.name.casefold() == product.name.casefold() for existing in self.products):
            raise ValueError("That product is already in the machine. Use another slot to stock it again.")
        self.products.append(product)

    def stock_report(self):
        return [
            {"Slot": product.location, "Category": product.category, "Product": product.name,
             "Price": product.price, "Quantity": product.quantity}
            for product in sorted(self.products, key=lambda item: item.location)
        ]

    def empty_machine(self):
        self.products.clear()


def load_machine():
    if DATA_FILE.exists():
        try:
            with DATA_FILE.open("r", encoding="utf-8") as data_file:
                saved_data = json.load(data_file)
            if (isinstance(saved_data, dict)
                    and saved_data.get("schema_version") in (2, VendingMachine.version)):
                products = [Product(**product_data) for product_data in saved_data.get("products", [])]
                cash = float(saved_data.get("cash", 0.0))
                inventory = saved_data.get("cash_inventory")
                if not isinstance(inventory, dict):
                    cents = round(cash * 100)
                    fives, cents = divmod(cents, 500)
                    ones, cents = divmod(cents, 100)
                    inventory = {"fives": fives, "ones": ones, "quarters": cents // 25}
                return VendingMachine(products, cash, inventory)
        except (OSError, json.JSONDecodeError, AttributeError, TypeError, ValueError):
            pass
    return VendingMachine()


def save_machine(machine):
    try:
        saved_data = {
            "schema_version": VendingMachine.version,
            "cash": machine.cash,
            "cash_inventory": machine.cash_inventory,
            "products": [
                {"name": product.name, "quantity": product.quantity, "price": product.price,
                 "location": product.location, "category": product.category, "image": product.image}
                for product in machine.products
            ],
        }
        with DATA_FILE.open("w", encoding="utf-8") as data_file:
            json.dump(saved_data, data_file, indent=2)
        return True
    except OSError as error:
        st.error(f"Could not save machine data: {error}")
        return False


def product_image_src(product):
    if not product.image:
        return ""
    if product.image.startswith("data:image/"):
        return product.image
    image_path = IMAGE_DIR / product.image
    if image_path.exists():
        encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
        suffix = image_path.suffix.lower()
        mime_type = "image/png" if suffix == ".png" else "image/jpeg"
        return f"data:{mime_type};base64,{encoded}"
    return ""


def render_machine(machine):
    products_by_slot = {product.location: product for product in machine.products}
    cells = []
    for row in ROWS:
        for column in COLUMNS:
            location = f"{row}{column}"
            product = products_by_slot.get(location)
            if product:
                src = product_image_src(product)
                picture = (f'<img src="{src}" alt="{html.escape(product.name)}">'
                           if src else '<div class="empty-icon">🥤</div>')
                name = html.escape(product.name)
                details = f'<b>{name}</b><small>${product.price:.2f} · {product.quantity} left</small>'
            else:
                picture = '<div class="empty-icon">·</div>'
                details = '<b>Empty</b><small>Vendor can stock this slot</small>'
            cells.append(
                f'<div class="slot"><span class="slot-code">{location}</span>{picture}{details}</div>'
            )
    slots = "".join(cells)
    return f"""
    <style>
      .machine {{ max-width: 850px; margin: 12px auto 26px; padding: 18px; display: flex;
        gap: 16px; background: linear-gradient(135deg,#d9e0e6,#9da8b2); border: 5px solid #54616c;
        border-radius: 24px; box-shadow: 0 12px 24px #17212b33; font-family: sans-serif; }}
      .machine-window {{ flex: 1; min-width: 0; padding: 12px; background: #172732; border: 5px solid #253a48;
        border-radius: 14px; }}
      .machine-label {{ margin: 0 0 10px; padding: 4px; color: white; text-align: center;
        font-weight: 800; letter-spacing: 3px; }}
      .machine-slots {{ display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 7px; }}
      .slot {{ position: relative; min-height: 125px; padding: 8px 5px 6px; overflow: hidden; display: flex;
        flex-direction: column; align-items: center; justify-content: center; text-align: center; color: #14212a;
        background: linear-gradient(#f8fbfc,#d7e1e7); border: 2px solid #71838f; border-radius: 8px; }}
      .slot img {{ width: 78%; height: 55px; object-fit: contain; }}
      .slot b {{ max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 12px; }}
      .slot small {{ margin-top: 3px; color: #475a66; font-size: 10px; }}
      .slot-code {{ position: absolute; top: 3px; left: 5px; color: #42535e; font-size: 10px; font-weight: 700; }}
      .empty-icon {{ height: 55px; display: grid; place-items: center; color: #90a0aa; font-size: 34px; }}
      .machine-panel {{ width: 135px; display: flex; flex-direction: column; align-items: center; justify-content: center;
        gap: 13px; padding: 12px 8px; background: #c4cdd3; border: 2px solid #73808a; border-radius: 14px; }}
      .panel-screen {{ width: 88px; height: 55px; border: 4px solid #36454f; border-radius: 7px;
        background: #c7e6d0; box-shadow: inset 0 0 10px #476453; }}
      .panel-keypad {{ display: grid; grid-template-columns: repeat(3,20px); gap: 7px; }}
      .panel-keypad i {{ height: 20px; border-radius: 50%; background: #394954; box-shadow: inset 0 2px 3px #fff7; }}
      .panel-door {{ width: 78px; height: 74px; margin-top: 10px; border: 4px solid #53616a; border-radius: 8px;
        background: #8997a0; }}
      @media(max-width:600px) {{ .machine {{ padding:8px; gap:7px; }} .machine-panel {{ width:75px; padding:5px; }}
        .slot {{ min-height:95px; }} .slot img,.empty-icon {{ height:40px; }} .slot b {{ font-size:9px; }}
        .slot small,.slot-code {{ font-size:8px; }} }}
    </style>
    <div class="machine"><div class="machine-window"><div class="machine-label">FRESH PICKS</div>
      <div class="machine-slots">{slots}</div></div>
      <div class="machine-panel"><div class="panel-screen"></div><div class="panel-keypad">
        <i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
        <div class="panel-door"></div></div></div>
    """


if ("machine" not in st.session_state
        or getattr(st.session_state.machine, "schema_version", None) != VendingMachine.version):
    st.session_state.machine = load_machine()
if "keypad_value" not in st.session_state:
    st.session_state.keypad_value = ""
if "selected_location" not in st.session_state:
    st.session_state.selected_location = ""
machine = st.session_state.machine

st.title("Campus Vending Machine")
st.caption("A1 is the top-left slot. Rows use letters A–D; columns use numbers 1–4.")
st.markdown(render_machine(machine), unsafe_allow_html=True)
mode = st.sidebar.radio("Choose a mode", ["Customer", "Vendor"])

if mode == "Customer":
    st.header("Choose a slot")
    if "purchase_message" in st.session_state:
        st.success(st.session_state.pop("purchase_message"))
    st.write("Enter the product's slot using the number pad, then press **Select**.")
    keypad_columns = st.columns(4)
    for index, key in enumerate(("A", "B", "C", "D", "1", "2", "3", "4")):
        with keypad_columns[index % 4]:
            if st.button(key, key=f"pad_{key}", use_container_width=True):
                if len(st.session_state.keypad_value) < 2:
                    st.session_state.keypad_value += key

    value_column, back_column, clear_column, select_column = st.columns([2, 1, 1, 1])
    value_column.markdown(f"**Selected slot code:** `{st.session_state.keypad_value or '—'}`")
    if back_column.button("⌫", use_container_width=True):
        st.session_state.keypad_value = st.session_state.keypad_value[:-1]
    if clear_column.button("Clear", use_container_width=True):
        st.session_state.keypad_value = ""
        st.session_state.selected_location = ""
    if select_column.button("Select", type="primary", use_container_width=True):
        code = st.session_state.keypad_value.upper()
        if not VendingMachine.valid_location(code):
            st.session_state.selected_location = ""
            st.error("Enter a slot from A1 to D4.")
        else:
            st.session_state.selected_location = code

    selected = machine.find_product(st.session_state.selected_location) if st.session_state.selected_location else None
    if st.session_state.selected_location:
        if selected is None:
            st.warning(f"Slot {st.session_state.selected_location} is empty.")
        elif selected.quantity == 0:
            st.warning(f"{selected.name} in slot {selected.location} is sold out.")
        else:
            st.success(f"{selected.name} — ${selected.price:.2f} · {selected.quantity} in stock")
            with st.form("purchase_form"):
                ones_inserted = st.number_input("Number of $1 bills", min_value=0, max_value=20, value=0, step=1)
                fives_inserted = st.number_input("Number of $5 bills", min_value=0, max_value=20, value=0, step=1)
                quarters_inserted = st.number_input("Number of quarters", min_value=0, max_value=40, value=0, step=1)
                submitted = st.form_submit_button("Buy one")
            if submitted:
                success, message, change_amount, change_coins = machine.purchase(
                    selected.location, ones_inserted, fives_inserted, quarters_inserted
                )
                if success:
                    save_machine(machine)
                    st.session_state.selected_location = ""
                    st.session_state.keypad_value = ""
                    change_text = (f"{change_coins['fives']} five-dollar bill(s), "
                                   f"{change_coins['ones']} one-dollar bill(s), and "
                                   f"{change_coins['quarters']} quarter(s)")
                    st.session_state.purchase_message = f"{message} Change: ${change_amount:.2f} ({change_text})."
                    st.rerun()
                else:
                    st.error(message)

else:
    st.header("Vendor tools")
    tabs = st.tabs(["Add product", "Restock", "Stock report", "Cash"])

    with tabs[0]:
        st.subheader("Place a product in the machine")
        source = st.radio("Product type", ["Catalog product", "Custom product"], horizontal=True)
        if source == "Catalog product":
            catalog_names = sorted(CATALOG)
            catalog_name = st.selectbox("Choose a product", catalog_names)
            category, default_price, catalog_image = CATALOG[catalog_name]
            new_name = catalog_name
            new_category = category
            new_image = catalog_image
            new_price = st.number_input("Price ($)", min_value=0.01, value=float(default_price), step=0.25)
        else:
            new_name = st.text_input("Product name")
            new_category = st.selectbox("Category", ["Drinks", "Snacks", "Other"])
            new_price = st.number_input("Price ($)", min_value=0.01, value=1.50, step=0.25)
            uploaded_image = st.file_uploader("Product picture (optional)", type=["png", "jpg", "jpeg"])
            new_image = None
            if uploaded_image is not None:
                encoded_image = base64.b64encode(uploaded_image.getvalue()).decode("ascii")
                new_image = f"data:{uploaded_image.type};base64,{encoded_image}"

        used_locations = {product.location for product in machine.products}
        open_locations = [f"{row}{column}" for row in ROWS for column in COLUMNS
                          if f"{row}{column}" not in used_locations]
        if open_locations:
            coordinate = st.text_input("Machine coordinate", placeholder="A1",
                                       help="Enter A1 to D4. A1 is the top-left slot; the letter selects a row and the number a column.")
            starting_quantity = st.number_input("Starting quantity", min_value=0, max_value=MAX_STOCK, value=5, step=1)
            if st.button("Place product in machine", type="primary"):
                if not new_name.strip():
                    st.error("Enter a product name.")
                elif not VendingMachine.valid_location(coordinate.strip()):
                    st.error("Enter a slot from A1 to D4.")
                elif coordinate.strip().upper() in used_locations:
                    st.error(f"Slot {coordinate.strip().upper()} is already occupied.")
                else:
                    try:
                        machine.add_product(Product(new_name.strip(), int(starting_quantity), new_price,
                                                    coordinate, new_category, new_image))
                        save_machine(machine)
                        st.success(f"Placed {new_name} in slot {coordinate}.")
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
        else:
            st.info("The machine is full. Remove products or empty the machine before adding another.")

    with tabs[1]:
        st.subheader("Restock a slot")
        in_use = [product for product in machine.products if product.quantity < MAX_STOCK]
        if in_use:
            slot = st.selectbox("Product slot", [product.location for product in in_use],
                                format_func=lambda location: f"{location} — {machine.find_product(location).name}")
            current_product = machine.find_product(slot)
            amount = st.number_input("Quantity to add", min_value=1, max_value=MAX_STOCK-current_product.quantity,
                                     value=1, step=1)
            if st.button("Restock product"):
                machine.restock(slot, int(amount))
                save_machine(machine)
                st.success(f"Restocked {current_product.name} in slot {slot}.")
                st.rerun()
        else:
            st.info("There are no products to restock, or all stocked slots are full.")

    with tabs[2]:
        st.subheader("Stock report")
        if machine.products:
            st.dataframe(machine.stock_report(), use_container_width=True, hide_index=True)
        else:
            st.info("The machine is empty.")
        if st.button("Remove all products and empty the machine"):
            machine.empty_machine()
            save_machine(machine)
            st.success("All products have been removed from the machine.")
            st.rerun()

    with tabs[3]:
        st.subheader("Cash register")
        if "cash_withdrawal_message" in st.session_state:
            st.success(st.session_state.pop("cash_withdrawal_message"))
        st.metric("Total cash in drawer", f"${machine.cash:.2f}")
        counts = machine.cash_inventory
        count_columns = st.columns(3)
        count_columns[0].metric("$1 bills", counts.get("ones", 0))
        count_columns[1].metric("$5 bills", counts.get("fives", 0))
        count_columns[2].metric("Quarters", counts.get("quarters", 0))

        if st.button("Withdraw all cash", type="secondary"):
            withdrawn = machine.withdraw_all_cash()
            save_machine(machine)
            st.session_state.cash_withdrawal_message = f"Withdrew all cash (${withdrawn:.2f}) from the machine."
            st.rerun()

        st.subheader("Load change into the machine")
        with st.form("cash_load_form"):
            load_ones = st.number_input("$1 bills to add", min_value=0, value=0, step=1, key="load_ones")
            load_fives = st.number_input("$5 bills to add", min_value=0, value=0, step=1, key="load_fives")
            load_quarters = st.number_input("Quarters to add", min_value=0, value=0, step=1, key="load_quarters")
            load_submitted = st.form_submit_button("Load cash")
        if load_submitted:
            machine.load_change(load_ones, load_fives, load_quarters)
            save_machine(machine)
            st.rerun()

        st.subheader("Withdraw bills or quarters")
        with st.form("cash_withdraw_form"):
            remove_ones = st.number_input("$1 bills to withdraw", min_value=0, value=0, step=1, key="remove_ones")
            remove_fives = st.number_input("$5 bills to withdraw", min_value=0, value=0, step=1, key="remove_fives")
            remove_quarters = st.number_input("Quarters to withdraw", min_value=0, value=0, step=1,
                                              key="remove_quarters")
            withdraw_submitted = st.form_submit_button("Withdraw cash")
        if withdraw_submitted:
            try:
                machine.withdraw_change(remove_ones, remove_fives, remove_quarters)
                save_machine(machine)
                st.rerun()
            except ValueError as error:
                st.error(str(error))

from pathlib import Path
import json

import streamlit as st


st.set_page_config(page_title="Campus Vending Machine")

DATA_FILE = Path(__file__).with_name("VendingMachine_review2.json")
ROWS = "ABCD"
COLUMNS = range(1, 5)
MAX_STOCK = 10

AVAILABLE_PRODUCTS = {
    "Drinks": [
        ("Dr. Pepper", 1.50), ("Coke", 1.50), ("Diet Coke", 1.50),
        ("Coke Zero", 1.50), ("Sprite", 1.50), ("Orange Fanta", 1.50),
        ("Grape Fanta", 1.50), ("Water", 1.00), ("Monster Ultra White", 2.50),
        ("Cold Brew Coffee", 2.50),
    ],
    "Snacks": [
        ("Skittles", 1.25), ("Nutty Buddy", 1.25), ("M&M's", 1.50),
        ("Peanut M&M's", 1.50), ("Doritos", 1.75), ("Cheetos", 1.75),
        ("Lay's Classic", 1.75), ("Reese's", 1.50), ("Cheez-Its", 1.50),
        ("Granola Bar", 1.25),
    ],
}
CATALOG = {}
for category, items in AVAILABLE_PRODUCTS.items():
    for name, price in items:
        CATALOG[name] = (category, price)


class Product:

    def __init__(self, name, quantity, price, location, category="Other", image=None):
        self.name = name
        self.quantity = int(quantity)
        self.price = float(price)
        self.location = location.upper()
        self.category = category
        self.image = image

class VendingMachine:

    version = 4

    def __init__(self, products=None, cash=0.0):
        self.schema_version = self.version
        self.products = products if products is not None else []
        self.cash = float(cash)

    @staticmethod
    def valid_location(location):
        location = location.upper()
        if len(location) != 2:
            return False
        row = location[0]
        column = location[1]
        return row in ROWS and column in "1234"

    def find_product(self, location):
        location = location.upper()
        for product in self.products:
            if product.location == location:
                return product
        return None

    def purchase(self, location, amount_paid):
        product = self.find_product(location)
        if product is None:
            return False, "That slot is empty.", 0.0
        if product.quantity < 1:
            return False, f"{product.name} is sold out.", 0.0
        if amount_paid < product.price:
            return False, f"{product.name} costs ${product.price:.2f}; the amount entered is not enough.", 0.0

        product.quantity -= 1
        self.cash += product.price
        change = round(amount_paid - product.price, 2)
        return True, f"Enjoy your {product.name}!", change

    def withdraw_all_cash(self):
        withdrawn = self.cash
        self.cash = 0.0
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
        for existing in self.products:
            if existing.name.casefold() == product.name.casefold():
                raise ValueError("That product is already in the machine. Use another slot to stock it again.")
        self.products.append(product)

    def stock_report(self):
        report = []
        for product in sorted(self.products, key=lambda item: item.location):
            row = {
                "Slot": product.location,
                "Category": product.category,
                "Product": product.name,
                "Price": product.price,
                "Quantity": product.quantity,
            }
            report.append(row)
        return report

    def empty_machine(self):
        self.products.clear()


def load_machine():
    if DATA_FILE.exists():
        try:
            with DATA_FILE.open("r", encoding="utf-8") as data_file:
                saved_data = json.load(data_file)
            if not isinstance(saved_data, dict):
                return VendingMachine()

            saved_version = saved_data.get("schema_version")
            supported_versions = (2, 3, VendingMachine.version)
            if saved_version not in supported_versions:
                return VendingMachine()

            products = []
            for product_data in saved_data.get("products", []):
                product = Product(**product_data)
                products.append(product)

            cash = float(saved_data.get("cash", 0.0))
            return VendingMachine(products, cash)
        except (OSError, json.JSONDecodeError, AttributeError, TypeError, ValueError):
            return VendingMachine()
    return VendingMachine()


def save_machine(machine):
    try:
        product_data = []
        for product in machine.products:
            product_data.append({
                "name": product.name,
                "quantity": product.quantity,
                "price": product.price,
                "location": product.location,
                "category": product.category,
                "image": product.image,
            })

        saved_data = {
            "schema_version": VendingMachine.version,
            "cash": machine.cash,
            "products": product_data,
        }
        with DATA_FILE.open("w", encoding="utf-8") as data_file:
            json.dump(saved_data, data_file, indent=2)
        return True
    except OSError as error:
        st.error(f"Could not save machine data: {error}")
        return False


if "machine" not in st.session_state:
    st.session_state.machine = load_machine()
elif getattr(st.session_state.machine, "schema_version", None) != VendingMachine.version:
    st.session_state.machine = load_machine()

if "keypad_value" not in st.session_state:
    st.session_state.keypad_value = ""
if "selected_location" not in st.session_state:
    st.session_state.selected_location = ""

machine = st.session_state.machine

st.title("Campus Vending Machine")
st.caption("A1 is the top-left slot. Rows use letters A–D; columns use numbers 1–4.")
mode = st.sidebar.radio("Choose a mode", ["Customer", "Vendor"])

if mode == "Customer":
    st.header("Choose a slot")
    if machine.products:
        st.dataframe(machine.stock_report(), use_container_width=True, hide_index=True)
    else:
        st.info("The machine is empty.")
    if "purchase_message" in st.session_state:
        st.success(st.session_state.pop("purchase_message"))
    st.write("Enter the product's slot using the number pad, then press **Select**.")
    keypad_rows = [("A", "B", "C", "D"), ("1", "2", "3", "4")]
    for keys in keypad_rows:
        keypad_columns = st.columns(4)
        for column, key in zip(keypad_columns, keys):
            with column:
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

    selected = None
    if st.session_state.selected_location:
        selected = machine.find_product(st.session_state.selected_location)
    if st.session_state.selected_location:
        if selected is None:
            st.warning(f"Slot {st.session_state.selected_location} is empty.")
        elif selected.quantity == 0:
            st.warning(f"{selected.name} in slot {selected.location} is sold out.")
        else:
            st.success(f"{selected.name} — ${selected.price:.2f} · {selected.quantity} in stock")
            with st.form("purchase_form"):
                amount_paid = st.number_input("Amount paid ($)", min_value=0.0, value=selected.price,
                                              step=0.25, format="%.2f")
                submitted = st.form_submit_button("Buy one")
            if submitted:
                success, message, change_amount = machine.purchase(selected.location, amount_paid)
                if success:
                    save_machine(machine)
                    st.session_state.selected_location = ""
                    st.session_state.keypad_value = ""
                    st.session_state.purchase_message = f"{message} Change: ${change_amount:.2f}."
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
            category, default_price = CATALOG[catalog_name]
            new_name = catalog_name
            new_category = category
            new_price = st.number_input("Price ($)", min_value=0.01, value=float(default_price), step=0.25)
        else:
            new_name = st.text_input("Product name")
            new_category = st.selectbox("Category", ["Drinks", "Snacks", "Other"])
            new_price = st.number_input("Price ($)", min_value=0.01, value=1.50, step=0.25)

        used_locations = []
        for product in machine.products:
            used_locations.append(product.location)

        open_locations = []
        for row in ROWS:
            for column in COLUMNS:
                location = f"{row}{column}"
                if location not in used_locations:
                    open_locations.append(location)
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
                                                    coordinate, new_category))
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
        if st.button("Withdraw all cash", type="secondary"):
            withdrawn = machine.withdraw_all_cash()
            save_machine(machine)
            st.session_state.cash_withdrawal_message = f"Withdrew all cash (${withdrawn:.2f}) from the machine."
            st.rerun()

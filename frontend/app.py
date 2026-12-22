"""Streamlit webes felület a Smart Inventory & Replenishment API-hoz."""

import os
import httpx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT = 10.0

st.set_page_config(
    page_title="Okos Készletnyilvántartó",
    page_icon="📦",
    layout="wide",
)


def api_get(path: str, params: dict | None = None):
    """GET kérés küldése a FastAPI backendnek."""
    with httpx.Client(timeout=REQUEST_TIMEOUT) as client:
        response = client.get(f"{BACKEND_URL}{path}", params=params)
        response.raise_for_status()
        return response.json()


def api_post(path: str, payload: dict):
    """POST kérés küldése a FastAPI backendnek."""
    with httpx.Client(timeout=REQUEST_TIMEOUT) as client:
        response = client.post(f"{BACKEND_URL}{path}", json=payload)
        response.raise_for_status()
        return response.json()


def api_patch(path: str, payload: dict):
    """PATCH kérés küldése a FastAPI backendnek."""
    with httpx.Client(timeout=REQUEST_TIMEOUT) as client:
        response = client.patch(f"{BACKEND_URL}{path}", json=payload)
        response.raise_for_status()
        return response.json()


def api_delete(path: str):
    """DELETE kérés küldése a FastAPI backendnek."""
    with httpx.Client(timeout=REQUEST_TIMEOUT) as client:
        response = client.delete(f"{BACKEND_URL}{path}")
        response.raise_for_status()


st.title("📦 Okos Készletnyilvántartó és Utánpótlás-tervező")
st.caption(f"Backend kapcsolat: `{BACKEND_URL}`")

# --- Oldalsáv: Szűrők ---
st.sidebar.header("Szűrés")
category_filter = st.sidebar.text_input("Kategória (üres = összes)").strip() or None
status_choice = st.sidebar.selectbox(
    "Státusz",
    options=["Összes", "CRITICAL", "REORDER", "OK"],
)
status_filter = None if status_choice == "Összes" else status_choice

if st.sidebar.button("🔄 Frissítés"):
    st.rerun()

# --- Adatok lekérése a backendről ---
try:
    summary = api_get("/api/summary")
    params = {}
    if category_filter:
        params["category"] = category_filter
    if status_filter:
        params["status"] = status_filter
    products = api_get("/api/products", params=params)
except httpx.HTTPError as exc:
    st.error(
        f"Nem sikerült elérni a backendet ({BACKEND_URL}). "
        f"Ellenőrizd, hogy fut-e a FastAPI szerver! Hiba: {exc}"
    )
    st.stop()

# --- Összefoglaló mutatók (KPI) ---
col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Összes termék", summary["total_products"])
col2.metric("Készletérték", f"{summary['total_inventory_value']:,.0f} Ft")
col3.metric("🔴 Kritikus", summary["critical_count"])
col4.metric("🟠 Újrarendelendő", summary["reorder_count"])
col5.metric("Javasolt rendelés", f"{summary['total_recommended_order_cost']:,.0f} Ft")

st.divider()

# --- Vizualizáció és táblázat ---
tab_overview, tab_manage = st.tabs(["📊 Áttekintés és diagramok", "➕ Termékek kezelése"])

with tab_overview:
    if not products:
        st.info(
            "Nincs megjeleníthető termék a jelenlegi szűréssel. "
            "Vegyél fel új terméket a 'Termékek kezelése' fülön!"
        )
    else:
        rows = []
        for p in products:
            ev = p["evaluation"]
            rows.append(
                {
                    "ID": p["id"],
                    "SKU": p["sku"],
                    "Név": p["name"],
                    "Kategória": p["category"],
                    "Készlet": p["quantity"],
                    "ROP": ev["reorder_point"],
                    "Bizt. készlet": p["safety_stock"],
                    "Napi fogyás": p["daily_usage"],
                    "Elegendő (nap)": ev["days_of_supply"],
                    "Státusz": ev["status"],
                    "Javasolt rendelés": ev["recommended_order_qty"],
                    "Becsült költség (Ft)": ev["estimated_order_cost"],
                }
            )
        df = pd.DataFrame(rows)

        chart_col1, chart_col2 = st.columns([2, 1])

        with chart_col1:
            st.subheader("Készletszint vs. Újrarendelési pont (ROP)")
            fig_bar = go.Figure()
            fig_bar.add_trace(
                go.Bar(
                    name="Jelenlegi készlet",
                    x=df["Név"],
                    y=df["Készlet"],
                    marker_color="#2E86DE",
                )
            )
            fig_bar.add_trace(
                go.Bar(
                    name="Újrarendelési pont (ROP)",
                    x=df["Név"],
                    y=df["ROP"],
                    marker_color="#EE5253",
                )
            )
            fig_bar.update_layout(barmode="group", xaxis_title="Termék", yaxis_title="Darabszám")
            st.plotly_chart(fig_bar, use_container_width=True)

        with chart_col2:
            st.subheader("Státusz szerinti megoszlás")
            status_counts = df["Státusz"].value_counts().reset_index()
            status_counts.columns = ["Státusz", "Darab"]
            color_map = {"CRITICAL": "#EE5253", "REORDER": "#FF9F43", "OK": "#10AC84"}
            fig_pie = px.pie(
                status_counts,
                names="Státusz",
                values="Darab",
                color="Státusz",
                color_discrete_map=color_map,
                hole=0.4,
            )
            st.plotly_chart(fig_pie, use_container_width=True)

        st.subheader("Részletes készletlista")
        st.dataframe(df, use_container_width=True, hide_index=True)

with tab_manage:
    st.subheader("Új termék felvétele")
    with st.form("create_product_form", clear_on_submit=True):
        f1, f2, f3 = st.columns(3)
        sku = f1.text_input("SKU (pl. SKU-101)")
        name = f2.text_input("Termék neve")
        category = f3.text_input("Kategória (pl. Elektronika)")

        f4, f5, f6, f7, f8 = st.columns(5)
        quantity = f4.number_input("Készlet (db)", min_value=0, value=20, step=1)
        daily_usage = f5.number_input("Napi fogyás", min_value=0.0, value=2.5, step=0.5)
        lead_time_days = f6.number_input("Szállítási idő (nap)", min_value=0, value=5, step=1)
        safety_stock = f7.number_input("Biztonsági készlet", min_value=0, value=10, step=1)
        unit_price = f8.number_input("Egységár (Ft)", min_value=0.0, value=1500.0, step=100.0)

        submitted = st.form_submit_button("Termék mentése")
        if submitted:
            if not sku or not name or not category:
                st.warning("Az SKU, a név és a kategória kitöltése kötelező.")
            else:
                try:
                    api_post(
                        "/api/products",
                        {
                            "sku": sku.strip(),
                            "name": name.strip(),
                            "category": category.strip(),
                            "quantity": int(quantity),
                            "daily_usage": float(daily_usage),
                            "lead_time_days": int(lead_time_days),
                            "safety_stock": int(safety_stock),
                            "unit_price": float(unit_price),
                        },
                    )
                    st.success(f"Sikeresen elmentve: {name} ({sku})")
                    st.rerun()
                except httpx.HTTPStatusError as exc:
                    st.error(f"Hiba a mentés során: {exc.response.text}")
                except httpx.HTTPError as exc:
                    st.error(f"Hálózati hiba: {exc}")

    st.divider()
    st.subheader("Meglévő termék módosítása vagy törlése")
    if products:
        options = {f"#{p['id']} – {p['name']} ({p['sku']})": p for p in products}
        selected_label = st.selectbox("Válassz terméket", options=list(options.keys()))
        selected_product = options[selected_label]

        m1, m2 = st.columns(2)
        with m1:
            new_qty = st.number_input(
                "Új készletmennyiség (db)",
                min_value=0,
                value=int(selected_product["quantity"]),
                step=1,
            )
            if st.button("Készlet frissítése"):
                try:
                    api_patch(f"/api/products/{selected_product['id']}", {"quantity": int(new_qty)})
                    st.success("Készlet frissítve!")
                    st.rerun()
                except httpx.HTTPError as exc:
                    st.error(f"Hiba a frissítésnél: {exc}")

        with m2:
            st.write("")
            st.write("")
            if st.button("🗑️ Termék törlése", type="primary"):
                try:
                    api_delete(f"/api/products/{selected_product['id']}")
                    st.success("Termék törölve!")
                    st.rerun()
                except httpx.HTTPError as exc:
                    st.error(f"Hiba a törlésnél: {exc}")
    else:
        st.info("Még nincs módosítható termék.")
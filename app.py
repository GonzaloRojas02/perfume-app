"""
Streamlit app for perfume price comparison in Argentina.
Compares prices across Parfumerie, Juleriaque, Bagliore, Rouge, Oasis Esencias.
"""
import streamlit as st
import pandas as pd
from scraper import search_perfumes, PerfumeProduct

# Page config - no native sidebar, we build our own filter panel
st.set_page_config(
    page_title="Perfume Price Comparison - Argentina",
    page_icon="🌸",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom CSS - Modern dark theme with violet accent
st.markdown("""
<style>
/* Hide Streamlit default UI */
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
.stDeployButton { display: none; }

/* Style the native Streamlit header (toolbar) to match our dark theme */
header[data-testid="stHeader"] {
    background: var(--bg-primary) !important;
    border-bottom: 1px solid var(--border-color) !important;
    height: 3rem !important;
}

/* Hide the Streamlit toolbar buttons */
header[data-testid="stHeader"] > div:first-child {
    display: none !important;
}

/* ===== CUSTOM FILTER PANEL STYLES ===== */
.filter-panel {
    background: #16161e !important;
    border: 1px solid var(--border-color) !important;
    border-right: 2px solid var(--accent-violet) !important;
    border-radius: var(--radius-md) !important;
    padding: 1rem !important;
    height: fit-content;
    max-height: calc(100vh - 8rem) !important;
    overflow-y: auto !important;
}

.filter-panel .sidebar-section-title {
    color: var(--text-secondary) !important;
    font-weight: 600 !important;
    font-size: 0.7rem !important;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin: 0.75rem 0 0.35rem !important;
}

.filter-panel .sidebar-section-title:first-child {
    margin-top: 0 !important;
}

/* Ensure filter panel widgets match theme */
.filter-panel .stMultiSelect > div > div,
.filter-panel .stSelectbox > div > div,
.filter-panel .stNumberInput > div > div > input {
    background-color: var(--bg-input) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius-sm) !important;
    color: var(--text-primary) !important;
}

.filter-panel .stMultiSelect > div > div:focus-within,
.filter-panel .stSelectbox > div > div:focus-within,
.filter-panel .stNumberInput > div > div > input:focus {
    border-color: var(--accent-violet-border) !important;
    box-shadow: 0 0 0 2px var(--accent-violet-light) !important;
}

.filter-panel .stCheckbox label {
    color: var(--text-primary) !important;
    font-size: 0.85rem !important;
}

/* Hamburger button styling */
button[key="toggle_filters_btn"] {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius-md) !important;
    color: var(--text-primary) !important;
    font-size: 0.85rem !important;
    font-weight: 600 !important;
    padding: 0.5rem 0.85rem !important;
    height: auto !important;
    min-height: 44px !important;
    white-space: nowrap !important;
    box-shadow: var(--shadow-sm) !important;
    transition: var(--transition) !important;
    width: 100% !important;
    justify-content: center !important;
}

button[key="toggle_filters_btn"]:hover {
    background: var(--bg-card-hover) !important;
    border-color: var(--accent-violet-border) !important;
    color: var(--accent-violet) !important;
    box-shadow: var(--shadow-md) !important;
}

button[key="toggle_filters_btn"]:focus-visible {
    outline: 2px solid var(--accent-violet) !important;
    outline-offset: 2px !important;
}

@media (max-width: 768px) {
    button[key="toggle_filters_btn"] {
        padding: 0.4rem 0.6rem !important;
        font-size: 0.75rem !important;
        min-height: 40px !important;
    }
}

/* Root variables for theme - Violet + Grays */
:root {
    --bg-primary: #0b0c10;
    --bg-card: #12141c;
    --bg-card-hover: #1a1d27;
    --bg-input: #0f1117;
    --border-color: #2a2d3a;
    --border-hover: #3a3d4e;
    --text-primary: #e8e8ec;
    --text-secondary: #9ca3af;
    --text-muted: #6b7280;
    --accent-violet: #8b5cf6;
    --accent-violet-hover: #a855f7;
    --accent-violet-light: rgba(139, 92, 246, 0.12);
    --accent-violet-border: rgba(139, 92, 246, 0.25);
    --accent-red: #EF4444;
    --accent-red-light: rgba(239, 68, 68, 0.12);
    --shadow-sm: 0 1px 2px rgba(0,0,0,0.3);
    --shadow-md: 0 4px 16px rgba(0,0,0,0.35);
    --shadow-lg: 0 12px 32px rgba(0,0,0,0.45);
    --radius-sm: 8px;
    --radius-md: 12px;
    --radius-lg: 16px;
    --transition: all 0.2s ease;
}

/* Main container - reduced top padding */
.main .block-container {
    padding-top: 0.75rem;
    padding-bottom: 2.5rem;
    max-width: 1400px;
}

/* ===== HEADER & SEARCH BAR ===== */
.app-header {
    text-align: center;
    padding: 0.5rem 1rem 0.25rem;
    margin-bottom: 0;
}

.app-title {
    font-size: 2.25rem;
    font-weight: 800;
    background: linear-gradient(135deg, var(--text-primary) 0%, var(--accent-violet) 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin: 0 0 0.25rem;
    letter-spacing: -0.02em;
}

.app-subtitle {
    font-size: 0.95rem;
    color: var(--text-secondary);
    margin: 0 0 1rem;
    font-weight: 400;
}

.search-bar-wrapper {
    max-width: 720px;
    margin: 0 auto 1.25rem;
}

.search-form {
    display: flex;
    gap: 0.5rem;
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 0.4rem;
    box-shadow: var(--shadow-md);
    transition: var(--transition);
}

.search-form:focus-within {
    border-color: var(--accent-violet-border);
    box-shadow: var(--shadow-lg), 0 0 0 3px var(--accent-violet-light);
}

.search-input-wrapper {
    flex: 1;
}

.search-input-wrapper .stTextInput > div > div > input {
    background-color: transparent !important;
    border: none !important;
    color: var(--text-primary) !important;
    font-size: 1.05rem !important;
    padding: 0.75rem 1rem !important;
    height: auto !important;
    box-shadow: none !important;
    width: 100% !important;
}

.search-input-wrapper .stTextInput > div > div > input:focus {
    outline: none !important;
    box-shadow: none !important;
}

.search-input-wrapper .stTextInput > div > div > input::placeholder {
    color: var(--text-muted) !important;
}

.search-input-wrapper .stTextInput label {
    display: none !important;
}

.search-btn-wrapper {
    flex-shrink: 0;
}

.search-btn-wrapper .stButton > button[kind="primary"] {
    background: linear-gradient(135deg, var(--accent-violet) 0%, #7c3aed 100%) !important;
    color: #0b0c10 !important;
    border: none !important;
    border-radius: var(--radius-md) !important;
    padding: 0.75rem 1.25rem !important;
    font-size: 1rem !important;
    font-weight: 700 !important;
    height: 48px !important;
    transition: var(--transition) !important;
    box-shadow: 0 4px 14px rgba(139, 92, 246, 0.3) !important;
    white-space: nowrap;
}

.search-btn-wrapper .stButton > button[kind="primary"]:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 8px 20px rgba(139, 92, 246, 0.45) !important;
    background: linear-gradient(135deg, var(--accent-violet-hover) 0%, var(--accent-violet) 100%) !important;
}

.search-btn-wrapper .stButton > button[kind="primary"]:active {
    transform: translateY(0) !important;
}

/* ===== STORE BADGES ===== */
.store-badge {
    display: inline-flex;
    align-items: center;
    padding: 0.2rem 0.65rem;
    border-radius: 9999px;
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.03em;
    text-transform: uppercase;
    border: 1px solid transparent;
    white-space: nowrap;
}

.store-parfumerie { background: rgba(254, 243, 199, 0.14); color: #FCD34D; border-color: rgba(252, 211, 77, 0.25); }
.store-juleriaque { background: rgba(219, 234, 254, 0.14); color: #60A5FA; border-color: rgba(96, 165, 250, 0.25); }
.store-bagliore { background: rgba(252, 231, 243, 0.14); color: #F472B6; border-color: rgba(244, 114, 182, 0.25); }
.store-rouge { background: rgba(255, 241, 242, 0.14); color: #FB7185; border-color: rgba(251, 113, 133, 0.25); }
.store-oasis-esencias { background: rgba(240, 253, 244, 0.14); color: #4ADE80; border-color: rgba(74, 222, 128, 0.25); }

.ml-badge {
    display: inline-flex;
    align-items: center;
    padding: 0.2rem 0.65rem;
    border-radius: 9999px;
    font-size: 0.7rem;
    font-weight: 600;
    color: var(--text-secondary);
    background: rgba(156, 163, 175, 0.12);
    border: 1px solid rgba(156, 163, 175, 0.2);
    white-space: nowrap;
}

/* ===== METRICS / SUMMARY BAR ===== */
.results-summary-bar {
    display: flex;
    align-items: center;
    gap: 1.25rem;
    flex-wrap: wrap;
    padding: 0.85rem 1rem;
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-md);
    margin-bottom: 1.25rem;
}

.summary-item {
    display: flex;
    flex-direction: column;
    gap: 0.1rem;
}

.summary-label {
    font-size: 0.6rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--text-muted);
}

.summary-value {
    font-size: 0.95rem;
    font-weight: 700;
    color: var(--text-primary);
}

.summary-value.accent {
    color: var(--accent-violet);
}

.summary-divider {
    width: 1px;
    height: 2.25rem;
    background: var(--border-color);
    margin: 0 0.15rem;
}

/* ===== METRIC CARDS ===== */
[data-testid="stMetric"] {
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-md);
    padding: 1rem 0.85rem;
    box-shadow: var(--shadow-sm);
    transition: var(--transition);
}

[data-testid="stMetric"]:hover {
    border-color: var(--accent-violet-border);
    box-shadow: var(--shadow-md);
}

[data-testid="stMetric"] > div:first-child {
    color: var(--text-secondary) !important;
    font-size: 0.65rem !important;
    font-weight: 600 !important;
    text-transform: uppercase;
    letter-spacing: 0.06em;
}

[data-testid="stMetric"] > div:nth-child(2) {
    color: var(--text-primary) !important;
    font-size: 1.4rem !important;
    font-weight: 700 !important;
}

[data-testid="stMetric"] > div:last-child {
    color: var(--accent-violet) !important;
    font-size: 0.7rem !important;
    font-weight: 500 !important;
}

[data-testid="stMetricDelta"] {
    background: var(--accent-violet-light) !important;
    border-radius: var(--radius-sm) !important;
    padding: 0.2rem 0.5rem !important;
}

/* ===== BEST PRICE CARD ===== */
.best-price-card {
    background: linear-gradient(135deg, var(--bg-card) 0%, var(--bg-card-hover) 100%);
    border: 2px solid var(--accent-violet-border);
    border-radius: var(--radius-lg);
    padding: 1.5rem;
    margin-bottom: 1.5rem;
    position: relative;
    overflow: hidden;
    box-shadow: var(--shadow-md);
}

.best-price-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 4px;
    background: linear-gradient(90deg, var(--accent-violet), var(--accent-violet-hover));
}

.best-price-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    background: var(--accent-violet-light);
    color: var(--accent-violet);
    padding: 0.3rem 0.75rem;
    border-radius: 9999px;
    font-size: 0.65rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-bottom: 0.75rem;
    border: 1px solid var(--accent-violet-border);
}

.best-price-name {
    font-size: 1.25rem;
    font-weight: 700;
    color: var(--text-primary);
    margin: 0 0 0.4rem;
    line-height: 1.3;
}

.best-price-meta {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.5rem 1rem;
    margin-bottom: 0.75rem;
    font-size: 0.8rem;
    color: var(--text-secondary);
}

.best-price-row {
    display: flex;
    align-items: baseline;
    gap: 1rem;
    flex-wrap: wrap;
    margin-bottom: 1rem;
}

.best-price-value {
    font-size: 2.25rem;
    font-weight: 800;
    color: var(--accent-violet);
    line-height: 1.1;
}

.best-price-original {
    font-size: 1rem;
    color: var(--text-muted);
    text-decoration: line-through;
}

.best-price-per-ml {
    font-size: 0.95rem;
    color: var(--text-secondary);
    font-weight: 500;
}

.discount-badge-large {
    background: linear-gradient(135deg, rgba(239, 68, 68, 0.18), rgba(220, 38, 38, 0.12));
    color: #FCA5A5;
    border: 1px solid rgba(239, 68, 68, 0.25);
    padding: 0.3rem 0.75rem;
    border-radius: var(--radius-sm);
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
}

/* Best price card image styling */
.best-price-card .stImage img {
    border-radius: 10px;
    background-color: #ffffff;
    padding: 8px;
    max-height: 180px;
    width: auto;
    object-fit: contain;
}

/* ===== PRODUCT CARDS ===== */
.product-card {
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-md);
    padding: 1.1rem;
    height: 100%;
    transition: var(--transition);
    display: flex;
    flex-direction: column;
}

.product-card:hover {
    border-color: var(--border-hover);
    box-shadow: var(--shadow-md);
    transform: translateY(-2px);
}

.product-name {
    font-size: 0.9rem;
    font-weight: 600;
    color: var(--text-primary);
    margin: 0 0 0.5rem;
    line-height: 1.4;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
}

.product-meta-row {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-bottom: 0.6rem;
}

.product-price-row {
    display: flex;
    align-items: baseline;
    gap: 0.5rem;
    flex-wrap: wrap;
    margin-bottom: 0.4rem;
}

.product-price {
    font-size: 1.4rem;
    font-weight: 800;
    color: var(--accent-violet);
    line-height: 1.2;
}

.product-original-price {
    font-size: 0.85rem;
    color: var(--text-muted);
    text-decoration: line-through;
    font-weight: 500;
}

.discount-badge {
    background: var(--accent-red-light);
    color: #FCA5A5;
    border: 1px solid rgba(239, 68, 68, 0.25);
    padding: 0.15rem 0.5rem;
    border-radius: var(--radius-sm);
    font-size: 0.65rem;
    font-weight: 700;
    text-transform: uppercase;
}

.product-price-per-ml {
    font-size: 0.75rem;
    color: var(--text-muted);
    font-weight: 500;
    margin-left: auto;
}

/* Link button in cards */
.product-card .stLinkButton > a,
.best-price-card .stLinkButton > a {
    width: 100% !important;
    justify-content: center !important;
}

.product-card .stLinkButton button,
.best-price-card .stLinkButton button {
    background: var(--bg-input) !important;
    border: 1px solid var(--border-color) !important;
    color: var(--text-primary) !important;
    border-radius: var(--radius-sm) !important;
    padding: 0.55rem 0.85rem !important;
    font-size: 0.8rem !important;
    font-weight: 600 !important;
    transition: var(--transition) !important;
    width: 100% !important;
}

.product-card .stLinkButton button:hover,
.best-price-card .stLinkButton button:hover {
    background: var(--accent-violet-light) !important;
    border-color: var(--accent-violet-border) !important;
    color: var(--accent-violet) !important;
}

/* ===== SECTION HEADERS ===== */
.section-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin: 1.5rem 0 1rem;
    padding-bottom: 0.6rem;
    border-bottom: 1px solid var(--border-color);
}

.section-title {
    font-size: 1.1rem;
    font-weight: 700;
    color: var(--text-primary);
    margin: 0;
}

.section-count {
    font-size: 0.75rem;
    color: var(--text-muted);
    font-weight: 500;
}

/* ===== EXPANDER & DATAFRAME ===== */
.streamlit-expanderHeader {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius-md) !important;
    color: var(--text-primary) !important;
    font-weight: 600 !important;
}

.streamlit-expanderContent {
    background: var(--bg-primary) !important;
    border: 1px solid var(--border-color) !important;
    border-top: none !important;
    border-radius: 0 0 var(--radius-md) var(--radius-md) !important;
}

.stDataFrame {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius-md) !important;
}

/* ===== SPINNER & ALERTS ===== */
.stSpinner > div { border-top-color: var(--accent-violet) !important; }

.stAlert {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius-md) !important;
    color: var(--text-primary) !important;
}
.stWarning { border-left: 4px solid var(--accent-violet) !important; }
.stError { border-left: 4px solid var(--accent-red) !important; }
.stInfo { border-left: 4px solid #3B82F6 !important; }

/* ===== SCROLLBAR ===== */
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: var(--bg-primary); }
::-webkit-scrollbar-thumb { background: var(--border-color); border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: var(--text-muted); }

/* ===== RESPONSIVE ===== */
@media (max-width: 768px) {
    .app-title { font-size: 1.75rem; }
    .best-price-value { font-size: 1.85rem; }
    .best-price-name { font-size: 1.1rem; }
    .product-price { font-size: 1.2rem; }
    [data-testid="stMetric"] > div:nth-child(2) { font-size: 1.2rem !important; }
    .results-summary-bar { gap: 0.85rem; }
    .summary-divider { display: none; }
    .search-form { padding: 0.35rem; }
    .search-btn-wrapper .stButton > button[kind="primary"] { padding: 0.75rem 1rem !important; font-size: 0.9rem !important; }
}
</style>
""", unsafe_allow_html=True)


def format_price(price: float) -> str:
    """Format price as ARS with thousands separator."""
    return f"${price:,.0f} ARS"


def format_price_per_ml(price_per_ml: float | None) -> str:
    """Format price per ml."""
    if price_per_ml is None:
        return "—"
    return f"${price_per_ml:,.2f} ARS/ml"


def store_to_css_class(store_name: str) -> str:
    """Convert store name to valid CSS class (lowercase, spaces to hyphens)."""
    return store_name.lower().replace(' ', '-').replace('é', 'e')


ALL_STORES = ["Parfumerie", "Juleriaque", "Bagliore", "Rouge", "Oasis Esencias"]

STORE_MAP = {
    "Parfumerie": "parfumerie",
    "Juleriaque": "juleriaque",
    "Bagliore": "bagliore",
    "Rouge": "rouge",
    "Oasis Esencias": "oasis"
}


def perform_search(query: str, stores: list[str]):
    """Execute search and store raw results in session_state."""
    # If no stores selected, search in ALL stores
    tiendas_activas = stores if stores else ALL_STORES
    scraper_stores = [STORE_MAP[s] for s in tiendas_activas if s in STORE_MAP]

    with st.spinner(f"Buscando '{query}' en {', '.join(tiendas_activas)}..."):
        products = search_perfumes(query.strip(), stores=scraper_stores)

    st.session_state.raw_products = products
    st.session_state.last_query = query.strip()
    st.session_state.last_stores = tiendas_activas  # Save the actual stores searched


def apply_filters(products: list, min_price: int, max_price: int, selected_ml: str, hide_decants: bool, sort_by: str):
    """Apply all filters and sorting to product list."""
    filtered = products

    # Price filter
    filtered = [p for p in filtered if min_price <= p.price_ars <= max_price]

    # ML filter
    if selected_ml != "Todas":
        target_ml = int(selected_ml.split()[0])
        filtered = [p for p in filtered if p.presentation_ml == target_ml]

    # Decant filter
    if hide_decants:
        filtered = [p for p in filtered if p.name and 'decant' not in p.name.lower()]

    # Sort
    if sort_by == "Precio (menor a mayor)":
        filtered.sort(key=lambda p: p.price_ars)
    elif sort_by == "Precio (mayor a menor)":
        filtered.sort(key=lambda p: p.price_ars, reverse=True)
    elif sort_by == "Precio por ml (menor a mayor)":
        filtered.sort(key=lambda p: p.price_per_ml if p.price_per_ml else float('inf'))
    elif sort_by == "Tienda":
        filtered.sort(key=lambda p: p.store)

    return filtered


def render_best_price_card(cheapest: PerfumeProduct):
    """Render the best price highlight card using only native Streamlit components."""
    with st.container(border=True):
        col_img, col_info = st.columns([1, 3.5], gap="medium")

        with col_img:
            if cheapest.image_url and cheapest.image_url.startswith("http"):
                st.markdown(
                    f'<img src="{cheapest.image_url}" width="180" '
                    'style="border-radius:10px; background:#fff; padding:8px; max-height:180px; width:auto; object-fit:contain;" '
                    'onerror="this.style.display=\'none\'">',
                    unsafe_allow_html=True
                )

        with col_info:
            st.subheader("🏆 Mejor precio encontrado")
            st.write(cheapest.name)

            # Meta row: ml badge + store badge
            meta_parts = []
            if cheapest.presentation_ml:
                meta_parts.append(f"📦 {cheapest.presentation_ml} ml")
            meta_parts.append(f"🏪 {cheapest.store}")
            st.caption("  •  ".join(meta_parts))

            # Price row
            price_str = f"**{format_price(cheapest.price_ars)}**"
            if cheapest.original_price_ars and cheapest.original_price_ars > cheapest.price_ars:
                discount_pct = round((1 - cheapest.price_ars / cheapest.original_price_ars) * 100, 1)
                price_str += f"  ~~{format_price(cheapest.original_price_ars)}~~  **{discount_pct}% OFF**"
            if cheapest.price_per_ml:
                price_str += f"  💧 {format_price_per_ml(cheapest.price_per_ml)}"
            st.markdown(price_str)

            st.link_button(f"🛒 Comprar en {cheapest.store}", cheapest.url, type="primary", use_container_width=True)


def render_product_card(p: PerfumeProduct):
    """Render a single product card using only native Streamlit components."""
    with st.container(border=True):
        # Product image
        if p.image_url and p.image_url.startswith("http"):
            st.markdown(
                f'<img src="{p.image_url}" style="width:100%; border-radius:8px; background:#fff; padding:6px; object-fit:contain;" '
                'onerror="this.style.display=\'none\'">',
                unsafe_allow_html=True
            )

        st.write(p.name)

        # Meta row: ml + store
        meta_parts = []
        if p.presentation_ml:
            meta_parts.append(f"📦 {p.presentation_ml} ml")
        meta_parts.append(f"🏪 {p.store}")
        st.caption("  •  ".join(meta_parts))

        # Price row
        price_str = f"**{format_price(p.price_ars)}**"
        if p.original_price_ars and p.original_price_ars > p.price_ars:
            discount_pct = round((1 - p.price_ars / p.original_price_ars) * 100, 1)
            price_str += f"  ~~{format_price(p.original_price_ars)}~~  **{discount_pct}% OFF**"
        if p.price_per_ml:
            price_str += f"  💧 {format_price_per_ml(p.price_per_ml)}"
        st.markdown(price_str)

        st.link_button(f"Ver en {p.store}", p.url, use_container_width=True)


def render_results(filtered_products: list, total_products: int, sort_by: str):
    """Render filtered results: summary bar, best price card, grid, dataframe, summary stats."""
    if not filtered_products:
        st.info("No hay productos que coincidan con los filtros aplicados.")
        return

    # Summary bar - updates instantly with filters
    stores_found = set(p.store for p in filtered_products)
    price_min = min(p.price_ars for p in filtered_products)
    price_max = max(p.price_ars for p in filtered_products)

    st.markdown(f'''
<div class="results-summary-bar">
    <div class="summary-item">
        <span class="summary-label">Resultados visibles</span>
        <span class="summary-value accent">{len(filtered_products)}</span>
    </div>
    <div class="summary-divider"></div>
    <div class="summary-item">
        <span class="summary-label">De {total_products} totales</span>
        <span class="summary-value">{total_products}</span>
    </div>
    <div class="summary-divider"></div>
    <div class="summary-item">
        <span class="summary-label">Rango de precios</span>
        <span class="summary-value">{format_price(price_min)} – {format_price(price_max)}</span>
    </div>
    <div class="summary-divider"></div>
    <div class="summary-item">
        <span class="summary-label">Tiendas</span>
        <span class="summary-value">{len(stores_found)}</span>
    </div>
</div>
''', unsafe_allow_html=True)

    # Best price highlight card
    cheapest = min(filtered_products, key=lambda p: p.price_ars)
    render_best_price_card(cheapest)

    # Product grid using st.columns
    st.markdown(f'''
<div class="section-header">
    <h2 class="section-title">Todas las publicaciones</h2>
    <span class="section-count">{len(filtered_products)} productos</span>
</div>
''', unsafe_allow_html=True)

    # Render products in a responsive grid (3 columns)
    for i in range(0, len(filtered_products), 3):
        cols = st.columns(3, gap="medium")
        for j, col in enumerate(cols):
            idx = i + j
            if idx < len(filtered_products):
                with col:
                    render_product_card(filtered_products[idx])

    # Also show as interactive dataframe for sorting
    with st.expander("📋 Vista tabular interactiva (ordenable)"):
        display_data = []
        for p in filtered_products:
            display_data.append({
                "Perfume": p.name,
                "Tienda": p.store,
                "Presentación (ml)": p.presentation_ml if p.presentation_ml else None,
                "Precio (ARS)": p.price_ars,
                "Precio Original (ARS)": p.original_price_ars if p.original_price_ars else None,
                "Descuento (%)": p.discount_pct if p.discount_pct else None,
                "Precio por ml (ARS)": round(p.price_per_ml, 2) if p.price_per_ml else None,
                "Enlace": p.url
            })
        display_df = pd.DataFrame(display_data)
        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Enlace": st.column_config.LinkColumn("Enlace", display_text="Ver producto"),
                "Precio (ARS)": st.column_config.NumberColumn("Precio (ARS)", format="$ %.0f"),
                "Precio Original (ARS)": st.column_config.NumberColumn("Precio Original (ARS)", format="$ %.0f"),
                "Precio por ml (ARS)": st.column_config.NumberColumn("Precio por ml (ARS)", format="$ %.2f"),
            }
        )

    # Summary stats
    st.markdown('<div class="section-header"><h2 class="section-title">Resumen</h2></div>', unsafe_allow_html=True)
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        cheapest = min(filtered_products, key=lambda p: p.price_ars)
        st.metric("Más barato", f"${cheapest.price_ars:,.0f} ARS", delta=f"{cheapest.store} - {cheapest.name[:30]}")

    with col2:
        if any(p.price_per_ml for p in filtered_products):
            best_value = min([p for p in filtered_products if p.price_per_ml], key=lambda p: p.price_per_ml)
            st.metric("Mejor precio/ml", f"${best_value.price_per_ml:,.2f} ARS/ml", delta=f"{best_value.presentation_ml} ml - {best_value.name[:30]}")

    with col3:
        avg_price = sum(p.price_ars for p in filtered_products) / len(filtered_products)
        st.metric("Precio promedio", f"${avg_price:,.0f} ARS")

    with col4:
        stores_found = set(p.store for p in filtered_products)
        st.metric("Tiendas", len(stores_found), ", ".join(stores_found))


def main():
    # Initialize session state
    if "raw_products" not in st.session_state:
        st.session_state.raw_products = []
    if "last_query" not in st.session_state:
        st.session_state.last_query = ""
    if "last_stores" not in st.session_state:
        st.session_state.last_stores = []
    if "filters_open" not in st.session_state:
        st.session_state.filters_open = True  # Start with filters open

    # Initialize filter widgets with stable keys in session_state
    if "filter_stores" not in st.session_state:
        st.session_state.filter_stores = []
    if "filter_sort_by" not in st.session_state:
        st.session_state.filter_sort_by = "Precio (menor a mayor)"
    if "filter_min_price" not in st.session_state:
        st.session_state.filter_min_price = 0
    if "filter_max_price" not in st.session_state:
        st.session_state.filter_max_price = 1000000
    if "filter_selected_ml" not in st.session_state:
        st.session_state.filter_selected_ml = "Todas"
    if "filter_hide_decants" not in st.session_state:
        st.session_state.filter_hide_decants = True

    # Top row: Hamburger button on the left, title centered
    left_col, center_col, right_col = st.columns([2, 8, 2], gap="medium")

    with left_col:
        # Hamburger button to toggle filter panel
        hamburger_label = "✕ Cerrar filtros" if st.session_state.filters_open else "☰ Filtros"
        if st.button(hamburger_label, key="toggle_filters_btn", use_container_width=True, help="Abrir/cerrar panel de filtros"):
            st.session_state.filters_open = not st.session_state.filters_open
            st.rerun()

    with center_col:
        # Header - centered
        st.markdown('''
<div class="app-header">
    <h1 class="app-title">🌸 Perfume Price Comparison</h1>
    <p class="app-subtitle">Buscá y compará precios de perfumes en tiendas de Argentina</p>
</div>
''', unsafe_allow_html=True)

    # Main layout: filter panel + results area
    if st.session_state.filters_open:
        # Split layout: filters (1/4) | results (3/4)
        col_filtros, col_resultados = st.columns([1, 3], gap="large")
    else:
        # Full width results, but we still need a placeholder for filters
        col_filtros, col_resultados = st.columns([0.001, 3], gap="large")

    # ===== FILTER PANEL =====
    with col_filtros:
        if st.session_state.filters_open:
            with st.container(border=True):
                st.markdown('<div class="filter-panel">', unsafe_allow_html=True)

                st.markdown('<div class="sidebar-section-title">Tiendas</div>', unsafe_allow_html=True)
                stores = st.multiselect(
                    "Tiendas a buscar",
                    options=ALL_STORES,
                    default=st.session_state.filter_stores,
                    help="Seleccioná una o más tiendas para comparar. Vacío = buscar en todas.",
                    label_visibility="collapsed",
                    key="filter_stores"
                )

                st.markdown('<div class="sidebar-section-title">Orden</div>', unsafe_allow_html=True)
                sort_by = st.selectbox(
                    "Ordenar por",
                    options=["Precio (menor a mayor)", "Precio (mayor a menor)", "Precio por ml (menor a mayor)", "Tienda"],
                    index=["Precio (menor a mayor)", "Precio (mayor a menor)", "Precio por ml (menor a mayor)", "Tienda"].index(st.session_state.filter_sort_by),
                    label_visibility="collapsed",
                    key="filter_sort_by"
                )

                st.markdown('<div class="sidebar-section-title">Rango de precio</div>', unsafe_allow_html=True)
                min_price = st.number_input("Precio mínimo (ARS)", min_value=0, value=st.session_state.filter_min_price, step=10000, label_visibility="collapsed", placeholder="Mínimo", key="filter_min_price")
                max_price = st.number_input("Precio máximo (ARS)", min_value=0, value=st.session_state.filter_max_price, step=10000, label_visibility="collapsed", placeholder="Máximo", key="filter_max_price")

                st.markdown('<div class="sidebar-section-title">Presentación</div>', unsafe_allow_html=True)
                ml_options = ["Todas", "15 ml", "30 ml", "50 ml", "60 ml", "75 ml", "90 ml", "100 ml", "125 ml", "150 ml", "200 ml"]
                selected_ml = st.selectbox("Filtrar por tamaño", options=ml_options, index=ml_options.index(st.session_state.filter_selected_ml), label_visibility="collapsed", key="filter_selected_ml")

                st.markdown('<div class="sidebar-section-title">Opciones</div>', unsafe_allow_html=True)
                hide_decants = st.checkbox("Ocultar decants", value=st.session_state.filter_hide_decants, help="Oculta productos que contengan 'decant' en el nombre", key="filter_hide_decants")

                st.markdown('</div>', unsafe_allow_html=True)
        else:
            # Filters closed - use stored values
            stores = st.session_state.filter_stores
            sort_by = st.session_state.filter_sort_by
            min_price = st.session_state.filter_min_price
            max_price = st.session_state.filter_max_price
            selected_ml = st.session_state.filter_selected_ml
            hide_decants = st.session_state.filter_hide_decants

    # ===== RESULTS AREA =====
    with col_resultados:
        # Main search area - single search bar with form for Enter-key support
        st.markdown('<div class="search-bar-wrapper">', unsafe_allow_html=True)
        with st.form("search_form", clear_on_submit=False):
            st.markdown('<div class="search-form">', unsafe_allow_html=True)
            col1, col2 = st.columns([5, 1])

            with col1:
                st.markdown('<div class="search-input-wrapper">', unsafe_allow_html=True)
                query = st.text_input(
                    "Buscar perfume",
                    value=st.session_state.get("search_query", ""),
                    placeholder="Ej: Dior Sauvage, Bleu de Chanel, Acqua di Gio...",
                    label_visibility="collapsed",
                    key="search_query"
                )
                st.markdown('</div>', unsafe_allow_html=True)

            with col2:
                st.markdown('<div class="search-btn-wrapper">', unsafe_allow_html=True)
                search_clicked = st.form_submit_button("🔍 Buscar", type="primary", use_container_width=True)
                st.markdown('</div>', unsafe_allow_html=True)

        st.markdown('</div>', unsafe_allow_html=True)

    # Execute search when form submitted
    if search_clicked:
        current_query = st.session_state.get("search_query", "").strip()
        if current_query:
            st.session_state.active_query = current_query
            perform_search(current_query, stores)
        else:
            st.error("⚠️ Por favor ingresá un nombre de perfume para buscar.")

    # Render results from session_state whenever we have products
    # This runs on every rerun, so filters update instantly without re-scraping
    if st.session_state.raw_products:
        filtered_products = apply_filters(
            st.session_state.raw_products,
            min_price,
            max_price,
            selected_ml,
            hide_decants,
            sort_by
        )
        render_results(filtered_products, len(st.session_state.raw_products), sort_by)

    # Footer
    st.markdown("---")
    st.markdown(
        "<div style='text-align:center; color: var(--text-muted); font-size:0.8rem; padding:1rem;'>"
        "Los precios son referenciales y pueden variar. "
        "Datos obtenidos en tiempo real de Parfumerie, Juleriaque, Bagliore, Rouge y Oasis Esencias."
        "</div>",
        unsafe_allow_html=True
    )


if __name__ == "__main__":
    main()
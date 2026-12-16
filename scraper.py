"""
Scraper module for perfume price comparison in Argentina.
Supports: Parfumerie, Juleriaque, Bagliore, Rouge, Oasis Esencias
"""
import re
import requests
import unicodedata
from bs4 import BeautifulSoup
from typing import List, Dict, Optional
from dataclasses import dataclass
import logging
import warnings

# Suppress SSL warnings for sites with cert issues
warnings.filterwarnings('ignore', message='Unverified HTTPS request')

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Common headers to avoid blocking
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/html, */*',
    'Accept-Language': 'es-AR,es;q=0.9,en;q=0.8',
}

HEADERS_JSON = {
    **HEADERS,
    'Accept': 'application/json',
}

# For VTEX sites that need www subdomain
HEADERS_VTEX = {
    **HEADERS_JSON,
    'Referer': 'https://www.perfumeriasrouge.com/',
    'Origin': 'https://www.perfumeriasrouge.com',
}

TIMEOUT = 15
TIMEOUT_VTEX = 20


@dataclass
class PerfumeProduct:
    """Represents a perfume product with price info."""
    name: str
    store: str
    presentation_ml: Optional[int]
    price_ars: float
    price_per_ml: Optional[float]
    url: str
    original_price_ars: Optional[float] = None
    discount_pct: Optional[float] = None
    image_url: Optional[str] = None

    def to_dict(self) -> Dict:
        return {
            'Perfume': self.name,
            'Tienda': self.store,
            'Presentación (ml)': self.presentation_ml,
            'Precio (ARS)': self.price_ars,
            'Precio Original (ARS)': self.original_price_ars,
            'Descuento (%)': self.discount_pct,
            'Precio por ml (ARS)': round(self.price_per_ml, 2) if self.price_per_ml else None,
            'Enlace': self.url,
            'Imagen': self.image_url
        }


def extract_product_image(card, base_url: str) -> Optional[str]:
    """
    Extract product image URL from a product card using multiple strategies.
    Prioritizes actual product photos over placeholders/spinners/logos.

    Strategies (in order):
    1. JSON-LD Product schema (image field)
    2. data-lazy-src attribute
    3. data-src attribute
    4. data-srcset attribute (first URL)
    5. picture > source tags (srcset)
    6. Standard img src attribute
    7. Meta tags (og:image, twitter:image) in card
    """
    import json

    # Helper to check if URL is a valid product image (not placeholder/logo/spinner)
    def is_valid_product_image(url: str) -> bool:
        if not url:
            return False
        url_lower = url.lower()
        # Filter out common placeholder/spinner/logo patterns
        bad_patterns = [
            'placeholder', 'spinner', 'loading', 'lazyload', 'blank',
            'transparent', 'logo', 'icon', 'sprite', 'avatar',
            'no-image', 'noimage', 'default', 'coming-soon',
            'data:image/', 'base64,', '.svg', 'pixel.gif', '1x1',
        ]
        for pattern in bad_patterns:
            if pattern in url_lower:
                return False
        # Must be a reasonable image URL
        if not (url_lower.startswith('http') or url_lower.startswith('//') or url_lower.startswith('/')):
            return False
        return True

    # Helper to normalize URL
    def normalize_url(url: str) -> str:
        if not url:
            return None
        if url.startswith('//'):
            return 'https:' + url
        if url.startswith('/'):
            return base_url.rstrip('/') + url
        if not url.startswith('http'):
            return base_url.rstrip('/') + '/' + url
        return url

    # Strategy 1: JSON-LD Product schema
    script_tags = card.find_all('script', type='application/ld+json')
    for script in script_tags:
        if script.string:
            try:
                data = json.loads(script.string)
                # Handle both single object and array
                items = data if isinstance(data, list) else [data]
                for item in items:
                    if isinstance(item, dict) and item.get('@type') == 'Product':
                        image = item.get('image')
                        if image:
                            if isinstance(image, list):
                                for img in image:
                                    if is_valid_product_image(img):
                                        return normalize_url(img)
                            elif is_valid_product_image(image):
                                return normalize_url(image)
            except:
                pass

    # Strategy 2-6: Check img tag with various attributes
    img_el = card.find('img')
    if img_el:
        # Order of preference: lazy-src, data-src, data-srcset, src
        attrs_to_check = [
            'data-lazy-src',
            'data-src',
            'data-srcset',
            'src',
        ]
        for attr in attrs_to_check:
            val = img_el.get(attr, '')
            if val:
                # For srcset, take first URL
                first_url = val.split()[0] if ' ' in val else val
                if is_valid_product_image(first_url):
                    return normalize_url(first_url)

    # Strategy 7: picture > source tags
    picture = card.find('picture')
    if picture:
        for source in picture.find_all('source'):
            srcset = source.get('srcset', '')
            if srcset:
                first_url = srcset.split()[0]
                if is_valid_product_image(first_url):
                    return normalize_url(first_url)

    # Strategy 8: Meta tags in card (og:image, twitter:image)
    for meta in card.find_all('meta'):
        prop = meta.get('property', '') or meta.get('name', '')
        if prop in ('og:image', 'twitter:image', 'og:image:url', 'twitter:image:src'):
            content = meta.get('content', '')
            if is_valid_product_image(content):
                return normalize_url(content)

    return None


def extract_ml_from_name(name: str) -> Optional[int]:
    """Extract milliliters from product name."""
    patterns = [
        r'(\d+)\s*ml',
        r'(\d+)\s*ML',
        r'(\d+)\s*Ml',
        r'(\d+)\s*mililitros?',
        r'(\d+)\s*\.?\s*ml',
    ]
    for pattern in patterns:
        match = re.search(pattern, name, re.IGNORECASE)
        if match:
            return int(match.group(1))
    return None


def parse_price_ars(price_str: str) -> Optional[float]:
    """Parse ARS price string to float."""
    if not price_str:
        return None
    # Remove currency symbols, spaces, dots (thousands), replace comma with dot
    cleaned = re.sub(r'[^\d,.]', '', price_str.replace('.', '').replace(',', '.'))
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_price_ars_from_text(text: str) -> Optional[float]:
    """Extract first valid price from text containing multiple prices."""
    # Find all price-like patterns
    prices = re.findall(r'\$[\d.,]+', text)
    for p in prices:
        # Skip obvious installment prices (smaller amounts like $4,466)
        val = parse_price_ars(p)
        if val and val > 1000:  # Main prices are typically > 1000 ARS
            return val
    return None


# Stopwords to ignore in search queries
STOPWORDS = {
    'de', 'del', 'la', 'el', 'para', 'for', 'by', 'eau', 'perfume', 'perfumes',
    'edp', 'edt', 'edc', 'edp', 'extrait', 'parfum', 'cologne', 'cologne',
    'spray', 'vaporizador', 'atomizador', 'ml', 'mls', 'mililitros',
    'hombre', 'mujer', 'unisex', 'dama', 'caballero',
    'original', 'originales', 'nuevo', 'nueva', 'sellado', 'oferta',
    'con', 'sin', 'y', 'o', 'en', 'a', 'por', 'con', 'su', 'sus',
    'the', 'and', 'or', 'in', 'on', 'at', 'to', 'from', 'with', 'without',
}


def normalize_text(text: str) -> str:
    """
    Normalize text for comparison: lowercase, remove accents, remove extra spaces.
    """
    if not text:
        return ''
    # Normalize unicode (decompose accents)
    text = unicodedata.normalize('NFKD', text)
    # Remove combining characters (accents)
    text = ''.join(c for c in text if not unicodedata.combining(c))
    # Lowercase
    text = text.lower()
    # Replace non-alphanumeric with space
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    # Collapse whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def extract_keywords(query: str) -> List[str]:
    """
    Extract meaningful keywords from search query.
    Removes stopwords and short terms (< 3 chars).
    """
    normalized = normalize_text(query)
    terms = normalized.split()
    # Filter out stopwords and short terms
    keywords = [t for t in terms if t not in STOPWORDS and len(t) >= 3]
    return keywords


def is_relevant_product(product_name: str, query: str) -> bool:
    """
    Check if a product name is relevant to the search query.
    Uses AND logic: ALL keywords from query must appear in product name/brand.
    """
    if not product_name or not query:
        return False

    # Extract keywords from query (normalized, no stopwords)
    keywords = extract_keywords(query)
    if not keywords:
        return True  # If query only has stopwords, don't filter

    # Normalize product name for matching
    product_normalized = normalize_text(product_name)

    # ALL keywords must be present in the product name (AND logic)
    for keyword in keywords:
        if keyword not in product_normalized:
            return False

    # Additional filtering: exclude obviously unrelated product types
    # These are product CATEGORIES, not perfume variations
    # Decants, samples, testers ARE relevant if they match the perfume name
    product_lower = product_name.lower()
    exclude_terms = {
        'muestra', 'sample', 'tester',
        'kit', 'set', 'cofre', 'estuche', 'bolsa', 'pouch',
        'crema', 'locion', 'lotion', 'shampoo', 'gel', 'desodorante', 'deo',
        'aftershave', 'bálsamo', 'balm', 'jabon', 'soap',
        'vela', 'candle', 'difusor', 'diffuser',
        'tarjeta', 'gift card', 'envoltorio', 'wrapping',
    }

    for exclude in exclude_terms:
        if exclude in product_lower:
            # Allow if the query explicitly mentions it
            query_normalized = normalize_text(query)
            if exclude not in query_normalized:
                return False

    return True


# Juleriaque fragrance category IDs
JULERIAQUE_FRAGRANCE_CATEGORIES = {
    '100000048',  # Fragancias
    '100000055',  # Perfumes
    '100000076',  # Premium fragrances
    '100000077',  # Men's fragrances
    '100000078',  # Women's fragrances
}


# ============================================================
# PARFUMERIE SCRAPER
# ============================================================

def scrape_parfumerie(query: str) -> List[PerfumeProduct]:
    """
    Search perfumes on Parfumerie using their search suggest API.
    Returns list of PerfumeProduct objects.
    """
    url = 'https://www.parfumerie.com.ar/search/ajax/suggest/'
    products = []
    seen_titles = set()

    # Split query into terms for broader results (like Juleriaque)
    search_terms = [query] + [t for t in query.split() if len(t) >= 3]

    try:
        for term in search_terms:
            params = {'q': term}
            resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
            resp.raise_for_status()
            data = resp.json()

            for item in data:
                if item.get('type') != 'product':
                    continue

                title = item.get('title', '')
                if title in seen_titles:
                    continue
                seen_titles.add(title)

                url_product = item.get('url', '')
                price_html = item.get('price', '')

                # Parse price from HTML
                price_ars = None
                original_price_ars = None

                soup = BeautifulSoup(price_html, 'lxml')

                # Try to get final price (data-price-amount with finalPrice)
                final_price_elem = soup.find('span', {'data-price-type': 'finalPrice'})
                if final_price_elem:
                    price_amount = final_price_elem.get('data-price-amount')
                    if price_amount:
                        price_ars = float(price_amount)

                # Try to get old price
                old_price_elem = soup.find('span', {'data-price-type': 'oldPrice'})
                if old_price_elem:
                    price_amount = old_price_elem.get('data-price-amount')
                    if price_amount:
                        original_price_ars = float(price_amount)

                # Fallback: try to extract from price text
                if price_ars is None:
                    price_text = soup.find('span', class_='price')
                    if price_text:
                        price_ars = parse_price_ars(price_text.get_text())

                if price_ars is None:
                    continue

                # Filter: only keep products relevant to the search query
                relevant = is_relevant_product(title, query)
                if not relevant:
                    print(f"DEBUG Parfumerie FILTERED OUT: {title!r} for query {query!r} (term={term!r})")
                    continue
                print(f"DEBUG Parfumerie KEPT: {title!r} for query {query!r} (term={term!r})")

                # Extract ml from title
            ml = extract_ml_from_name(title)

            # Calculate discount
            discount_pct = None
            if original_price_ars and original_price_ars > price_ars:
                discount_pct = round((1 - price_ars / original_price_ars) * 100, 1)

            # Calculate price per ml
            price_per_ml = price_ars / ml if ml else None

            # Extract image URL
            image_url = item.get('image', '') or item.get('thumbnail', '')
            if image_url and not image_url.startswith('http'):
                image_url = 'https:' + image_url if image_url.startswith('//') else 'https://www.parfumerie.com.ar' + image_url

            products.append(PerfumeProduct(
                name=title,
                store='Parfumerie',
                presentation_ml=ml,
                price_ars=price_ars,
                price_per_ml=price_per_ml,
                url=url_product,
                original_price_ars=original_price_ars,
                discount_pct=discount_pct,
                image_url=image_url if image_url else None
            ))

    except requests.RequestException as e:
        logger.error(f"Parfumerie request error: {e}")
    except Exception as e:
        logger.error(f"Parfumerie parsing error: {e}")

    return products


# ============================================================
# JULERIAQUE SCRAPER
# ============================================================

def scrape_juleriaque(query: str) -> List[PerfumeProduct]:
    """
    Search perfumes on Juleriaque using VTEX API.
    Returns list of PerfumeProduct objects.
    """
    search_terms = query.split()
    search_url = 'https://www.juleriaque.com.ar/api/catalog_system/pub/products/search/'
    products = []
    seen_product_ids = set()

    try:
        for term in search_terms:
            if len(term) < 3:
                continue
            params = {'ft': term}

            resp = requests.get(search_url, params=params, headers=HEADERS_JSON, timeout=TIMEOUT)
            if resp.status_code not in (200, 206):
                resp.raise_for_status()
            search_results = resp.json()

            for item in search_results:
                product_id = item.get('productId')
                if product_id in seen_product_ids:
                    continue

                # Filter by fragrance categories
                category_id = item.get('categoryId', '')
                if category_id not in JULERIAQUE_FRAGRANCE_CATEGORIES:
                    continue

                seen_product_ids.add(product_id)

                product_name = item.get('productName', '')
                brand = item.get('brand', '')
                link_text = item.get('linkText', '')

                if not product_id or not link_text:
                    continue

                # Construct product URL - Juleriaque uses /p suffix
                product_url = f'https://www.juleriaque.com.ar/{link_text}/p'

                # Get variations (SKUs) with prices
                variations_url = f'https://www.juleriaque.com.ar/api/catalog_system/pub/products/variations/{product_id}'
                var_resp = requests.get(variations_url, headers=HEADERS_JSON, timeout=TIMEOUT)

                if var_resp.status_code != 200:
                    continue

                variations = var_resp.json()
                skus = variations.get('skus', [])

                for sku in skus:
                    if not sku.get('available', False):
                        continue

                    sku_name = sku.get('skuname', '')
                    best_price = sku.get('bestPrice')
                    list_price = sku.get('listPrice')
                    dimensions = sku.get('dimensions', {})
                    presentation = dimensions.get('Presentación Fragancias', '')

                    # Extract ml from presentation (e.g., "60 ML", "100 ML")
                    ml = extract_ml_from_name(presentation)
                    if not ml:
                        ml = extract_ml_from_name(sku_name)

                    # Prices are in cents (divide by 100)
                    price_ars = best_price / 100 if best_price else None
                    original_price_ars = list_price / 100 if list_price and list_price > best_price else None

                    if price_ars is None:
                        continue

                    # Calculate discount
                    discount_pct = None
                    if original_price_ars and original_price_ars > price_ars:
                        discount_pct = round((1 - price_ars / original_price_ars) * 100, 1)

                    # Calculate price per ml
                    price_per_ml = price_ars / ml if ml else None

                    # Extract image URL from SKU
                    image_url = sku.get('image', '') or sku.get('thumbnail', '')
                    if not image_url:
                        # Try to get from first image in images array
                        images = sku.get('images', [])
                        if images and isinstance(images, list) and len(images) > 0:
                            image_url = images[0].get('imageUrl', '') or images[0].get('url', '')
                    if image_url and not image_url.startswith('http'):
                        image_url = 'https:' + image_url if image_url.startswith('//') else 'https://www.juleriaque.com.ar' + image_url

                    # Construct full name with brand + product name (for display)
                    full_name = f"{brand} {product_name} {sku_name}".strip()

                    # Filter: only keep products relevant to the search query
                    # Use brand + product_name for VTEX sites (brand is separate from product_name)
                    search_text = f"{brand} {product_name}".strip()
                    if not is_relevant_product(search_text, query):
                        continue

                    products.append(PerfumeProduct(
                        name=full_name,
                        store='Juleriaque',
                        presentation_ml=ml,
                        price_ars=price_ars,
                        price_per_ml=price_per_ml,
                        url=product_url,
                        original_price_ars=original_price_ars,
                        discount_pct=discount_pct,
                        image_url=image_url if image_url else None
                    ))

    except requests.RequestException as e:
        logger.error(f"Juleriaque request error: {e}")
    except Exception as e:
        logger.error(f"Juleriaque parsing error: {e}")

    return products


# ============================================================
# BAGLIORE SCRAPER (Tiendanube/Nuvemshop)
# ============================================================

def scrape_bagliore(query: str) -> List[PerfumeProduct]:
    """
    Search perfumes on Bagliore by scraping their search results page.
    Returns list of PerfumeProduct objects.
    """
    search_url = 'https://www.bagliore.com.ar/search'
    params = {'q': query}
    products = []

    try:
        resp = requests.get(search_url, params=params, headers=HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, 'lxml')

        # Find product cards with data-product-id
        product_cards = soup.find_all('div', attrs={'data-product-id': True})

        for card in product_cards:
            # Get product link
            link = card.find('a', href=True)
            if not link:
                continue

            product_url = link['href']
            if not product_url.startswith('http'):
                product_url = 'https://bagliore.com.ar' + product_url

            # Get title
            title_el = card.find(class_=re.compile(r'title|name', re.I))
            title = title_el.get_text(strip=True) if title_el else ''

            # Extract price from card text
            card_text = card.get_text()
            price_ars = parse_price_ars_from_text(card_text)

            if not price_ars or not title:
                continue

            # Extract ml from title
            ml = extract_ml_from_name(title)

            # Try to get original price (look for crossed out price)
            original_price_ars = None
            # Look for price with strikethrough or "OFF" pattern
            off_match = re.search(r'\$[\d.,]+\s*-?\d*%?OFF', card_text)
            if off_match:
                # Try to find the higher price
                prices = [parse_price_ars(p) for p in re.findall(r'\$[\d.,]+', card_text)]
                prices = [p for p in prices if p and p > price_ars]
                if prices:
                    original_price_ars = max(prices)

            # Calculate discount
            discount_pct = None
            if original_price_ars and original_price_ars > price_ars:
                discount_pct = round((1 - price_ars / original_price_ars) * 100, 1)

            # Calculate price per ml
            price_per_ml = price_ars / ml if ml else None

            # Extract image URL using robust helper
            image_url = extract_product_image(card, 'https://bagliore.com.ar')

            # Filter: only keep products relevant to the search query
            if not is_relevant_product(title, query):
                continue

            products.append(PerfumeProduct(
                name=title,
                store='Bagliore',
                presentation_ml=ml,
                price_ars=price_ars,
                price_per_ml=price_per_ml,
                url=product_url,
                original_price_ars=original_price_ars,
                discount_pct=discount_pct,
                image_url=image_url
            ))

    except requests.RequestException as e:
        logger.error(f"Bagliore request error: {e}")
    except Exception as e:
        logger.error(f"Bagliore parsing error: {e}")

    return products


# ============================================================
# ROUGE SCRAPER (VTEX - www.perfumeriasrouge.com)
# ============================================================

# Rouge fragrance category IDs (from exploration)
ROUGE_FRAGRANCE_CATEGORIES = {
    '101',  # Perfumes/Fragrances
    '102',  # Men's/Women's fragrances
    '103',  # More fragrance categories
}


def scrape_rouge(query: str) -> List[PerfumeProduct]:
    """
    Search perfumes on Rouge using VTEX API (www.perfumeriasrouge.com).
    Returns list of PerfumeProduct objects.
    """
    search_url = 'https://www.perfumeriasrouge.com/api/catalog_system/pub/products/search/'
    products = []
    seen_product_ids = set()

    try:
        # Split query into individual terms for VTEX API (full query causes 400)
        search_terms = [t for t in query.split() if len(t) >= 3]
        if not search_terms:
            search_terms = [query]

        for term in search_terms:
            params = {'ft': term}

            resp = requests.get(search_url, params=params, headers=HEADERS_VTEX, timeout=TIMEOUT_VTEX, verify=False)
            if resp.status_code not in (200, 206):
                resp.raise_for_status()
            search_results = resp.json()

            for item in search_results:
                product_id = item.get('productId')
                if product_id in seen_product_ids:
                    continue

                # Filter by fragrance categories
                category_id = str(item.get('categoryId', ''))
                if category_id not in ROUGE_FRAGRANCE_CATEGORIES:
                    continue

                seen_product_ids.add(product_id)

                product_name = item.get('productName', '')
                brand = item.get('brand', '')
                link_text = item.get('linkText', '')

                if not product_id or not link_text:
                    continue

                # Construct product URL
                product_url = f'https://www.perfumeriasrouge.com/{link_text}/p'

                # Get variations (SKUs) with prices
                variations_url = f'https://www.perfumeriasrouge.com/api/catalog_system/pub/products/variations/{product_id}'
                var_resp = requests.get(variations_url, headers=HEADERS_VTEX, timeout=TIMEOUT_VTEX, verify=False)

                if var_resp.status_code != 200:
                    continue

                variations = var_resp.json()
                skus = variations.get('skus', [])

                for sku in skus:
                    if not sku.get('available', False):
                        continue

                    sku_name = sku.get('skuname', '')
                    best_price = sku.get('bestPrice')
                    list_price = sku.get('listPrice')
                    dimensions = sku.get('dimensions', {})

                    # Extract ml from presentation (e.g., "60 ML", "100 ML")
                    presentation = ''
                    for key, val in dimensions.items():
                        if 'present' in key.lower() or 'ml' in key.lower() or 'tama' in key.lower():
                            presentation = str(val)
                            break

                    ml = extract_ml_from_name(presentation)
                    if not ml:
                        ml = extract_ml_from_name(sku_name)

                    # Prices are in cents (divide by 100) - VTEX standard
                    price_ars = best_price / 100 if best_price else None
                    original_price_ars = list_price / 100 if list_price and list_price > best_price else None

                    if price_ars is None:
                        continue

                    # Calculate discount
                    discount_pct = None
                    if original_price_ars and original_price_ars > price_ars:
                        discount_pct = round((1 - price_ars / original_price_ars) * 100, 1)

                    # Calculate price per ml
                    price_per_ml = price_ars / ml if ml else None

                    # Extract image URL from SKU
                    image_url = sku.get('image', '') or sku.get('thumbnail', '')
                    if not image_url:
                        # Try to get from first image in images array
                        images = sku.get('images', [])
                        if images and isinstance(images, list) and len(images) > 0:
                            image_url = images[0].get('imageUrl', '') or images[0].get('url', '')
                    if image_url and not image_url.startswith('http'):
                        image_url = 'https:' + image_url if image_url.startswith('//') else 'https://www.perfumeriasrouge.com' + image_url

                    # Construct full name with brand + product name (for display)
                    # Use product_name from search result which contains the perfume name
                    full_name = f"{brand} {product_name} {sku_name}".strip()

                    # Filter: only keep products relevant to the search query
                    # Use brand + product_name for VTEX sites (brand is separate from product_name)
                    search_text = f"{brand} {product_name}".strip()
                    if not is_relevant_product(search_text, query):
                        continue

                    products.append(PerfumeProduct(
                        name=full_name,
                        store='Rouge',
                        presentation_ml=ml,
                        price_ars=price_ars,
                        price_per_ml=price_per_ml,
                        url=product_url,
                        original_price_ars=original_price_ars,
                        discount_pct=discount_pct,
                        image_url=image_url if image_url else None
                    ))

    except requests.RequestException as e:
        logger.error(f"Rouge request error: {e}")
    except Exception as e:
        logger.error(f"Rouge parsing error: {e}")

    return products


# ============================================================
# OASIS ESENCIAS SCRAPER (Tiendanube/Nuvemshop)
# ============================================================

def scrape_oasis(query: str) -> List[PerfumeProduct]:
    """
    Search perfumes on Oasis Esencias by scraping their search results page.
    Returns list of PerfumeProduct objects.
    """
    search_url = 'https://esenciasoasis.com/search'
    params = {'q': query}
    products = []

    try:
        resp = requests.get(search_url, params=params, headers=HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, 'lxml')

        # Find product cards with data-product-id (Tiendanube standard)
        product_cards = soup.find_all('div', attrs={'data-product-id': True})

        for card in product_cards:
            # Get product link
            link = card.find('a', href=True)
            if not link:
                continue

            product_url = link['href']
            if not product_url.startswith('http'):
                product_url = 'https://esenciasoasis.com' + product_url

            # Get title - look for title/name elements
            title_el = card.find(class_=re.compile(r'title|name', re.I))
            title = title_el.get_text(strip=True) if title_el else ''

            # Also try to get title from link or product JSON-LD
            if not title:
                # Try from link text
                title = link.get_text(strip=True)
            if not title:
                # Try from JSON-LD product data
                script = card.find('script', type='application/ld+json')
                if script:
                    import json
                    try:
                        data = json.loads(script.string)
                        if isinstance(data, dict) and data.get('@type') == 'Product':
                            title = data.get('name', '')
                    except:
                        pass

            # Extract price from card - look for js-price-display (Tiendanube standard)
            price_ars = None
            price_el = card.find(class_=re.compile(r'js-price-display|product-item-price', re.I))
            if price_el:
                price_text = price_el.get_text(strip=True)
                price_ars = parse_price_ars(price_text)

            # Fallback: extract from card text
            if price_ars is None:
                card_text = card.get_text()
                price_ars = parse_price_ars_from_text(card_text)

            if not price_ars or not title:
                continue

            # Extract ml from title
            ml = extract_ml_from_name(title)

            # Try to get original price (compare price)
            original_price_ars = None
            compare_el = card.find(class_=re.compile(r'js-compare-price-display|product-item-price-compare', re.I))
            if compare_el:
                compare_text = compare_el.get_text(strip=True)
                original_price_ars = parse_price_ars(compare_text)
                # Validate it's actually higher
                if original_price_ars and original_price_ars <= price_ars:
                    original_price_ars = None

            # Calculate discount
            discount_pct = None
            if original_price_ars and original_price_ars > price_ars:
                discount_pct = round((1 - price_ars / original_price_ars) * 100, 1)

            # Calculate price per ml
            price_per_ml = price_ars / ml if ml else None

            # Extract image URL using robust helper
            image_url = extract_product_image(card, 'https://esenciasoasis.com')

            # Filter: only keep products relevant to the search query
            if not is_relevant_product(title, query):
                continue

            products.append(PerfumeProduct(
                name=title,
                store='Oasis Esencias',
                presentation_ml=ml,
                price_ars=price_ars,
                price_per_ml=price_per_ml,
                url=product_url,
                original_price_ars=original_price_ars,
                discount_pct=discount_pct,
                image_url=image_url
            ))

    except requests.RequestException as e:
        logger.error(f"Oasis Esencias request error: {e}")
    except Exception as e:
        logger.error(f"Oasis Esencias parsing error: {e}")

    return products


# ============================================================
# MAIN SEARCH FUNCTION
# ============================================================

def search_perfumes(query: str, stores: Optional[List[str]] = None) -> List[PerfumeProduct]:
    """
    Search perfumes across multiple stores.

    Args:
        query: Search query (e.g., "Dior Sauvage", "Bleu de Chanel")
        stores: List of stores to search. If None, searches all available stores.
                Options: 'parfumerie', 'juleriaque', 'bagliore', 'rouge', 'oasis'

    Returns:
        List of PerfumeProduct objects sorted by price (lowest first)
    """
    if stores is None:
        stores = ['parfumerie', 'juleriaque', 'bagliore', 'rouge', 'oasis']

    all_products = []

    if 'parfumerie' in stores:
        logger.info(f"Searching Parfumerie for: {query}")
        products = scrape_parfumerie(query)
        all_products.extend(products)
        logger.info(f"Found {len(products)} products from Parfumerie")

    if 'juleriaque' in stores:
        logger.info(f"Searching Juleriaque for: {query}")
        products = scrape_juleriaque(query)
        all_products.extend(products)
        logger.info(f"Found {len(products)} products from Juleriaque")

    if 'bagliore' in stores:
        logger.info(f"Searching Bagliore for: {query}")
        products = scrape_bagliore(query)
        all_products.extend(products)
        logger.info(f"Found {len(products)} products from Bagliore")

    if 'rouge' in stores:
        logger.info(f"Searching Rouge for: {query}")
        products = scrape_rouge(query)
        all_products.extend(products)
        logger.info(f"Found {len(products)} products from Rouge")

    if 'oasis' in stores:
        logger.info(f"Searching Oasis Esencias for: {query}")
        products = scrape_oasis(query)
        all_products.extend(products)
        logger.info(f"Found {len(products)} products from Oasis Esencias")

    # Sort by price (lowest first)
    all_products.sort(key=lambda p: p.price_ars)

    return all_products


# ============================================================
# TESTING
# ============================================================

if __name__ == '__main__':
    import sys

    test_query = sys.argv[1] if len(sys.argv) > 1 else 'Dior Sauvage'
    print(f"\n=== Searching for: {test_query} ===\n")

    results = search_perfumes(test_query)

    if not results:
        print("No results found.")
    else:
        for i, p in enumerate(results, 1):
            print(f"{i}. {p.name}")
            print(f"   Store: {p.store}")
            print(f"   Presentation: {p.presentation_ml} ml" if p.presentation_ml else "   Presentation: N/A")
            print(f"   Price: ${p.price_ars:,.2f} ARS")
            if p.original_price_ars:
                print(f"   Original: ${p.original_price_ars:,.2f} ARS ({p.discount_pct}% off)")
            if p.price_per_ml:
                print(f"   Price/ml: ${p.price_per_ml:,.2f} ARS")
            print(f"   URL: {p.url}")
            print()

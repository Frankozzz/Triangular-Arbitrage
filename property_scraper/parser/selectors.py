"""CSS selectors and XPath patterns for data extraction.

Multiple fallback selectors are defined for robustness against layout changes.
"""

from dataclasses import dataclass, field


@dataclass
class SelectorGroup:
    """Group of selectors with fallbacks for a single data point."""

    name: str
    css_selectors: list[str] = field(default_factory=list)
    xpath_selectors: list[str] = field(default_factory=list)
    json_paths: list[str] = field(default_factory=list)
    regex_patterns: list[str] = field(default_factory=list)


class Selectors:
    """Centralized selector definitions for portalinmobiliario.cl."""

    # Title
    TITLE = SelectorGroup(
        name="title",
        css_selectors=[
            "h1.ui-pdp-title",
            "h1[data-testid='title']",
            ".ui-vip-core-title h1",
            "h1.item-title",
            "h1",
        ],
    )

    # Price
    PRICE = SelectorGroup(
        name="price",
        css_selectors=[
            ".ui-pdp-price__second-line .andes-money-amount__fraction",
            "[data-testid='price'] .andes-money-amount",
            ".price-tag-fraction",
            ".ui-pdp-price .price",
            "[itemprop='price']",
        ],
        json_paths=[
            "$.price.amount",
            "$.item.price",
        ],
    )

    # Price currency
    PRICE_CURRENCY = SelectorGroup(
        name="price_currency",
        css_selectors=[
            ".ui-pdp-price__second-line .andes-money-amount__currency-symbol",
            ".price-tag-symbol",
        ],
        regex_patterns=[
            r"(UF|CLP|\$)",
        ],
    )

    # Gastos comunes (common expenses)
    GASTOS_COMUNES = SelectorGroup(
        name="gastos_comunes",
        css_selectors=[
            "[data-testid='maintenance-fee']",
            ".ui-pdp-expenses",
        ],
        regex_patterns=[
            r"[Gg]astos\s+[Cc]omunes[:\s]*\$?\s*([\d.,]+)",
            r"\$\s*([\d.,]+)\s*[Gg]astos",
        ],
    )

    # Location / Address
    ADDRESS = SelectorGroup(
        name="address",
        css_selectors=[
            "[data-testid='location']",
            ".ui-pdp-media__title",
            ".ui-vip-location .ui-pdp-media__title",
            "[itemprop='address']",
        ],
        json_paths=[
            "$.location.address_line",
        ],
    )

    # Comuna
    COMUNA = SelectorGroup(
        name="comuna",
        css_selectors=[
            ".ui-pdp-media__title",
            "[data-testid='location-comuna']",
        ],
        regex_patterns=[
            r"(?:en|,)\s+([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+)*)\s*,?\s*(?:Región|RM|Santiago)",
            r",\s*([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+)*)\s*$",
        ],
        json_paths=[
            "$.location.city.name",
            "$.location.neighborhood.name",
        ],
    )

    # Geolocation
    LATITUDE = SelectorGroup(
        name="latitude",
        css_selectors=[
            "[data-lat]",
        ],
        json_paths=[
            "$.location.latitude",
            "$.geolocation.latitude",
        ],
        regex_patterns=[
            r'"latitude"\s*:\s*(-?\d+\.?\d*)',
            r'data-lat="(-?\d+\.?\d*)"',
        ],
    )

    LONGITUDE = SelectorGroup(
        name="longitude",
        css_selectors=[
            "[data-lng]",
        ],
        json_paths=[
            "$.location.longitude",
            "$.geolocation.longitude",
        ],
        regex_patterns=[
            r'"longitude"\s*:\s*(-?\d+\.?\d*)',
            r'data-lng="(-?\d+\.?\d*)"',
        ],
    )

    # Bedrooms
    BEDROOMS = SelectorGroup(
        name="bedrooms",
        css_selectors=[
            "[data-testid='bedrooms'] .ui-pdp-highlighted-specs-res__icon-label",
            ".ui-pdp-highlighted-specs-res span",
            "[aria-label*='dormitorio']",
        ],
        regex_patterns=[
            r"(\d+)\s*(?:dormitorio|dorm|recámara|habitaci[óo]n)",
            r"(?:dormitorio|dorm)[:\s]*(\d+)",
        ],
        json_paths=[
            "$.attributes[?(@.id=='BEDROOMS')].value_name",
        ],
    )

    # Bathrooms
    BATHROOMS = SelectorGroup(
        name="bathrooms",
        css_selectors=[
            "[data-testid='bathrooms'] .ui-pdp-highlighted-specs-res__icon-label",
            "[aria-label*='baño']",
        ],
        regex_patterns=[
            r"(\d+)\s*(?:baño|bath)",
            r"(?:baño)[:\s]*(\d+)",
        ],
        json_paths=[
            "$.attributes[?(@.id=='FULL_BATHROOMS')].value_name",
        ],
    )

    # Usable area (m²)
    USABLE_AREA = SelectorGroup(
        name="usable_area",
        css_selectors=[
            "[data-testid='covered-area'] .ui-pdp-highlighted-specs-res__icon-label",
            "[aria-label*='m²']",
        ],
        regex_patterns=[
            r"(\d+(?:[.,]\d+)?)\s*m[²2]\s*(?:útil|construid|cubierto)",
            r"[Ss]uperficie\s*(?:útil|construida)[:\s]*(\d+(?:[.,]\d+)?)",
        ],
        json_paths=[
            "$.attributes[?(@.id=='COVERED_AREA')].value_name",
        ],
    )

    # Total area (m²)
    TOTAL_AREA = SelectorGroup(
        name="total_area",
        css_selectors=[
            "[data-testid='total-area']",
        ],
        regex_patterns=[
            r"(\d+(?:[.,]\d+)?)\s*m[²2]\s*(?:total|terreno)",
            r"[Ss]uperficie\s*(?:total|terreno)[:\s]*(\d+(?:[.,]\d+)?)",
        ],
        json_paths=[
            "$.attributes[?(@.id=='TOTAL_AREA')].value_name",
        ],
    )

    # Terrace area
    TERRACE_AREA = SelectorGroup(
        name="terrace_area",
        regex_patterns=[
            r"[Tt]erraza[:\s]*(\d+(?:[.,]\d+)?)\s*m[²2]",
        ],
    )

    # Floor
    FLOOR = SelectorGroup(
        name="floor",
        regex_patterns=[
            r"[Pp]iso[:\s]*(\d+)",
            r"(\d+)[°º]?\s*[Pp]iso",
        ],
        json_paths=[
            "$.attributes[?(@.id=='FLOOR')].value_name",
        ],
    )

    # Total floors in building
    TOTAL_FLOORS = SelectorGroup(
        name="total_floors",
        regex_patterns=[
            r"(\d+)\s*[Pp]isos?\s*(?:en el edificio|total)",
            r"[Ee]dificio\s*de\s*(\d+)\s*[Pp]isos",
        ],
    )

    # Year built
    YEAR_BUILT = SelectorGroup(
        name="year_built",
        regex_patterns=[
            r"[Aa]ño\s*(?:de\s*)?(?:construcci[oó]n|edificaci[oó]n)[:\s]*(\d{4})",
            r"[Cc]onstruido\s*(?:en\s*)?(\d{4})",
            r"(\d{4})\s*(?:año|construcción)",
        ],
        json_paths=[
            "$.attributes[?(@.id=='CONSTRUCTION_YEAR')].value_name",
        ],
    )

    # Parking
    PARKING = SelectorGroup(
        name="parking",
        regex_patterns=[
            r"(\d+)\s*[Ee]stacionamiento",
            r"[Ee]stacionamiento[:\s]*(\d+)",
        ],
        json_paths=[
            "$.attributes[?(@.id=='PARKING_LOTS')].value_name",
        ],
    )

    # Bodega (storage)
    BODEGA = SelectorGroup(
        name="bodega",
        regex_patterns=[
            r"[Bb]odega[:\s]*(Sí|Si|Yes|Incluida|\d+)",
            r"(\d+)\s*[Bb]odega",
        ],
    )

    # Orientation
    ORIENTATION = SelectorGroup(
        name="orientation",
        regex_patterns=[
            r"[Oo]rientaci[oó]n[:\s]*(Norte|Sur|Este|Oeste|Oriente|Poniente|N|S|E|O|NE|NO|SE|SO)",
        ],
        json_paths=[
            "$.attributes[?(@.id=='ORIENTATION')].value_name",
        ],
    )

    # Condition
    CONDITION = SelectorGroup(
        name="condition",
        regex_patterns=[
            r"[Ee]stado[:\s]*(Nuevo|Excelente|Bueno|Regular|A\s*remodelar|En\s*construcci[oó]n)",
        ],
        json_paths=[
            "$.attributes[?(@.id=='PROPERTY_CONDITION')].value_name",
        ],
    )

    # Description
    DESCRIPTION = SelectorGroup(
        name="description",
        css_selectors=[
            ".ui-pdp-description__content",
            "[data-testid='description']",
            ".item-description",
            "[itemprop='description']",
        ],
        json_paths=[
            "$.description",
            "$.plain_text",
        ],
    )

    # Broker / seller info
    BROKER_NAME = SelectorGroup(
        name="broker_name",
        css_selectors=[
            ".ui-pdp-seller__header__title",
            "[data-testid='seller-name']",
            ".seller-info__name",
        ],
        json_paths=[
            "$.seller.nickname",
        ],
    )

    BROKER_AGENCY = SelectorGroup(
        name="broker_agency",
        css_selectors=[
            ".ui-pdp-seller__header__info-container",
            "[data-testid='agency-name']",
        ],
    )

    # Photos
    PHOTO_URLS = SelectorGroup(
        name="photo_urls",
        css_selectors=[
            ".ui-pdp-gallery__figure img",
            "[data-testid='gallery'] img",
            ".gallery-content img",
        ],
        json_paths=[
            "$.pictures[*].url",
            "$.pictures[*].secure_url",
        ],
    )

    # Publication date
    PUBLICATION_DATE = SelectorGroup(
        name="publication_date",
        css_selectors=[
            "[data-testid='publication-date']",
        ],
        regex_patterns=[
            r"[Pp]ublicado\s*(?:el|hace)\s*(\d+)\s*(día|semana|mes|hora)",
            r"(\d{1,2})\s*(?:de\s*)?(\w+)\s*(?:de\s*)?(\d{4})",
        ],
        json_paths=[
            "$.date_created",
            "$.start_time",
        ],
    )

    # Amenities keywords to detect
    AMENITIES_KEYWORDS = {
        "elevator": ["ascensor", "elevador"],
        "pool": ["piscina", "alberca"],
        "gym": ["gimnasio", "gym"],
        "security": ["seguridad", "conserje", "portero", "guardia", "vigilancia"],
        "quincho": ["quincho", "parrilla", "bbq", "asador"],
        "sauna": ["sauna"],
        "playground": ["juegos infantiles", "área de juegos", "parque infantil"],
        "rooftop": ["rooftop", "terraza común", "azotea"],
        "laundry": ["lavandería", "sala de lavado"],
        "furnished": ["amoblado", "amueblado", "equipado"],
        "air_conditioning": ["aire acondicionado", "climatizado", "a/c"],
        "heating": ["calefacción", "calefaccionado"],
    }

    # Renovation/condition keywords
    RENOVATION_KEYWORDS = [
        "remodelar", "renovar", "actualizar", "mejorar", "pintar",
        "potencial", "oportunidad", "proyecto", "inversión",
        "original", "antiguo", "clásico", "retro",
        "a reparar", "para arreglar", "requiere",
    ]

"""Currency conversion utilities for UF/CLP."""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

import httpx

from property_scraper.utils.logging import get_logger

logger = get_logger(__name__)


class UFConverter:
    """Converts between UF (Unidad de Fomento) and CLP (Chilean Pesos).

    UF is an inflation-indexed unit of account used in Chile, particularly
    in real estate transactions.
    """

    # Fallback UF value (updated periodically)
    DEFAULT_UF_VALUE_CLP = Decimal("37800")

    # Cache for UF values by date
    _cache: dict[date, Decimal] = {}

    def __init__(self, default_uf_clp: Optional[Decimal] = None):
        """Initialize converter with optional default UF value.

        Args:
            default_uf_clp: Default UF value in CLP if API unavailable
        """
        self.default_uf_clp = default_uf_clp or self.DEFAULT_UF_VALUE_CLP
        self._current_uf: Optional[Decimal] = None

    async def get_uf_value(self, target_date: Optional[date] = None) -> Decimal:
        """Get UF value for a specific date.

        Args:
            target_date: Date for UF value (default: today)

        Returns:
            UF value in CLP
        """
        target_date = target_date or date.today()

        # Check cache
        if target_date in self._cache:
            return self._cache[target_date]

        # Try to fetch from API
        try:
            uf_value = await self._fetch_uf_value(target_date)
            self._cache[target_date] = uf_value
            return uf_value
        except Exception as e:
            logger.warning(f"Failed to fetch UF value for {target_date}: {e}")
            return self.default_uf_clp

    async def _fetch_uf_value(self, target_date: date) -> Decimal:
        """Fetch UF value from mindicador.cl API.

        Args:
            target_date: Date for UF value

        Returns:
            UF value in CLP
        """
        # mindicador.cl is a free Chilean economic indicators API
        url = f"https://mindicador.cl/api/uf/{target_date.strftime('%d-%m-%Y')}"

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            data = response.json()

            if data.get("serie") and len(data["serie"]) > 0:
                value = data["serie"][0]["valor"]
                return Decimal(str(value))

        raise ValueError(f"No UF data available for {target_date}")

    def uf_to_clp(self, uf_amount: Decimal, uf_value_clp: Optional[Decimal] = None) -> int:
        """Convert UF to CLP.

        Args:
            uf_amount: Amount in UF
            uf_value_clp: UF value to use (default: default_uf_clp)

        Returns:
            Amount in CLP (rounded to integer)
        """
        uf_value = uf_value_clp or self.default_uf_clp
        return int(uf_amount * uf_value)

    def clp_to_uf(self, clp_amount: int, uf_value_clp: Optional[Decimal] = None) -> Decimal:
        """Convert CLP to UF.

        Args:
            clp_amount: Amount in CLP
            uf_value_clp: UF value to use (default: default_uf_clp)

        Returns:
            Amount in UF (rounded to 2 decimal places)
        """
        uf_value = uf_value_clp or self.default_uf_clp
        return round(Decimal(clp_amount) / uf_value, 2)

    @staticmethod
    def parse_price_string(price_str: str) -> tuple[Optional[Decimal], str]:
        """Parse a price string and detect currency.

        Args:
            price_str: Price string like "2.500 UF" or "$150.000.000"

        Returns:
            Tuple of (amount, currency) where currency is "UF" or "CLP"
        """
        if not price_str:
            return None, "UF"

        price_str = price_str.strip().upper()

        # Check for UF
        if "UF" in price_str:
            # Remove non-numeric except decimal separator
            amount_str = price_str.replace("UF", "").strip()
            amount_str = amount_str.replace(".", "").replace(",", ".")
            try:
                return Decimal(amount_str), "UF"
            except Exception:
                return None, "UF"

        # Check for CLP (with $ or just numbers)
        if "$" in price_str or price_str.replace(".", "").replace(",", "").isdigit():
            amount_str = price_str.replace("$", "").strip()
            # Chilean format uses . as thousand separator
            amount_str = amount_str.replace(".", "").replace(",", "")
            try:
                return Decimal(amount_str), "CLP"
            except Exception:
                return None, "CLP"

        return None, "UF"

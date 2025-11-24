"""
Router market – endpointy z danymi rynkowymi (np. z Binance).

Na ten moment zwraca prostą wiadomość,
ale struktura jest przygotowana pod rozbudowę:
- serwis `MarketService`,
- model Pydantic dla odpowiedzi.
"""

import logging
from typing import Any, Dict

from fastapi import APIRouter
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(tags=["market"])


# === Modele danych ===========================================================

class MarketOverviewResponse(BaseModel):
    """
    Prosta odpowiedź z podstawowymi informacjami o rynku.
    """
    message: str = Field(..., description="Opis stanu endpointu lub rynku.")
    extra: Dict[str, Any] = Field(
        default_factory=dict,
        description="Pole na dodatkowe dane (np. ticker, wolumen, itp.).",
    )


# === Serwis rynku ============================================================

class MarketService:
    """
    Warstwa serwisowa dla danych rynkowych.

    Docelowo może:
    - łączyć się z Binance / inną giełdą,
    - zwracać notowania, orderbook, wolumen,
    - obsługiwać cache / limity rate-limit.
    """

    def get_market_overview(self) -> MarketOverviewResponse:
        """
        Zwraca podstawowy opis rynku (placeholder).
        W przyszłości możesz tu dorzucić faktyczne dane.
        """
        logger.info("Zwracam podstawowy opis rynku (placeholder).")
        return MarketOverviewResponse(
            message="Market route – endpoint w przygotowaniu.",
            extra={},
        )


market_service = MarketService()


# === Endpointy ===============================================================

@router.get(
    "/market",
    response_model=MarketOverviewResponse,
    summary="Podstawowe informacje o rynku (placeholder)",
)
def read_market() -> MarketOverviewResponse:
    """
    Prosty endpoint, który zwraca informacje o stanie modułu 'market'.

    Docelowo możesz go rozbudować o realne dane z giełdy (np. Binance).
    """
    return market_service.get_market_overview()

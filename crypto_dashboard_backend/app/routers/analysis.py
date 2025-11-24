"""
Router analysis – zwraca zintegrowane wyniki wszystkich analiz kryptowalut.

Odpowiada za:
- wczytanie JSON-ów z katalogu `app/results`,
- zmapowanie ich na wygodną strukturę dla frontendu,
- zwrócenie jednej odpowiedzi z:
  * timestampem wykonania,
  * wynikami poszczególnych analiz,
  * listą wybranych kryptowalut.
"""

import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, List

from fastapi import APIRouter
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(tags=["analysis"])


# === Modele danych ===========================================================

class AnalysisResponse(BaseModel):
    """
    Główna odpowiedź endpointu /analiza.
    """
    executed_at: str = Field(
        ...,
        description="Czas wygenerowania odpowiedzi (format: YYYY-MM-DD HH:MM:SS)",
    )
    results: Dict[str, Any] = Field(
        default_factory=dict,
        description="Mapa klucz -> wynik analizy (zawartość z plików JSON).",
    )
    selected_cryptos: List[Any] = Field(
        default_factory=list,
        description="Lista wybranych kryptowalut (np. do obserwacji).",
    )


# === Serwis analizy ==========================================================

class AnalysisService:
    """
    Warstwa serwisowa odpowiedzialna za zebranie wyników analiz
    z katalogu `results_dir` i zbudowanie obiektu `AnalysisResponse`.
    """

    def __init__(self, results_dir: str = "app/results") -> None:
        self.results_dir = results_dir

        # Mapowanie: nazwa pliku JSON -> klucz w polu 'results'
        self.files_map: Dict[str, str] = {
            "krypto.json": "krypto",
            "najwieksza_ilosc_transakcji_dla_krypto.json": "najwieksza_ilosc_transakcji_dla_krypto",
            "wolumen_obrotu.json": "wolumen_obrotu",
            "sentyment_rynkowy.json": "sentyment_rynkowy",
            "najwieksze_zmiany_24h.json": "najwieksze_zmiany_24h",
            "RSI_MACD_srednie_kroczace.json": "RSI_MACD_srednie_kroczace",
            "o_ktorej_krypto_jest_glosno.json": "o_ktorej_krypto_jest_glosno",
        }

    def _load_json_safe(self, path: str) -> Any:
        """
        Bezpieczne ładowanie JSON-a:
        - w razie sukcesu: zwraca zdeserializowane dane,
        - w razie błędu: zwraca string z opisem błędu (zostanie wstawiony do `results`).
        """
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning("Błąd przy wczytywaniu pliku %s: %s", path, e)
            return f"❌ Błąd: {e}"

    def _build_results_dict(self) -> Dict[str, Any]:
        """
        Wczytuje wszystkie pliki z `files_map` i buduje mapę:
        klucz (przyjazna nazwa) -> zawartość pliku (lub komunikat błędu).
        """
        results: Dict[str, Any] = {}
        for filename, key in self.files_map.items():
            path = os.path.join(self.results_dir, filename)
            results[key] = self._load_json_safe(path)
        return results

    def _load_selected_cryptos(self) -> List[Any]:
        """
        Próbuje wczytać listę wybranych kryptowalut z pliku
        `selected_cryptos.json` w katalogu `results_dir`.
        """
        path = os.path.join(self.results_dir, "selected_cryptos.json")
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return data
            logger.warning(
                "Plik selected_cryptos.json nie zawiera listy. Typ: %s", type(data)
            )
            return []
        except FileNotFoundError:
            logger.info("Brak pliku selected_cryptos.json – zwracam pustą listę.")
            return []
        except Exception as e:
            logger.warning("Błąd przy wczytywaniu selected_cryptos.json: %s", e)
            return []

    def build_analysis_response(self) -> AnalysisResponse:
        """
        Główna metoda budująca `AnalysisResponse`.
        """
        executed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        results = self._build_results_dict()
        selected_cryptos = self._load_selected_cryptos()

        # Jeśli ładowanie selected_cryptos się nie udało, możemy dodać info w 'results'
        if not selected_cryptos:
            # opcjonalnie możesz dołożyć info diagnostyczne
            results.setdefault("cryptos_load", "Brak lub błąd pliku selected_cryptos.json")

        return AnalysisResponse(
            executed_at=executed_at,
            results=results,
            selected_cryptos=selected_cryptos,
        )


analysis_service = AnalysisService()


# === Endpointy ===============================================================

@router.get(
    "/analiza",
    response_model=AnalysisResponse,
    summary="Pobierz zintegrowane wyniki analizy kryptowalut",
)
def get_analysis() -> AnalysisResponse:
    """
    Zwraca połączone wyniki kilku analiz kryptowalut.

    Dane są wczytywane z plików JSON z katalogu `app/results`:
    - krypto.json
    - najwieksza_ilosc_transakcji_dla_krypto.json
    - wolumen_obrotu.json
    - sentyment_rynkowy.json
    - najwieksze_zmiany_24h.json
    - RSI_MACD_srednie_kroczace.json
    - o_ktorej_krypto_jest_glosno.json

    oraz (opcjonalnie) lista wybranych kryptowalut z:
    - selected_cryptos.json
    """
    return analysis_service.build_analysis_response()

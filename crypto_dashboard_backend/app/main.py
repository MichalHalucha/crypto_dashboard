"""
Główny moduł aplikacji FastAPI.

Tworzy instancję aplikacji, konfiguruje CORS, rejestruje routery
oraz uruchamia okresowe analizy danych kryptowalut w tle
z wykorzystaniem `UnifiedAnalysisRunner`.
"""

import logging
import threading
import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers.analysis import router as analysis_router
from app.unified_analysis_runner import UnifiedAnalysisRunner

# Prosta konfiguracja logowania dla całej aplikacji.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)


class AnalysisScheduler:
    """
    Odpowiada za:
    - jednorazowe uruchomienie analizy przy starcie,
    - cykliczne uruchamianie analizy w tle co X sekund.
    """

    def __init__(self, runner: UnifiedAnalysisRunner, interval_seconds: int = 18_000):
        self.runner = runner
        self.interval_seconds = interval_seconds
        self._thread: threading.Thread | None = None

    def _loop(self) -> None:
        while True:
            try:
                logger.info("Background analysis run started.")
                self.runner.run_all()
                logger.info("Background analysis run finished.")
            except Exception:
                logger.exception("Background analysis failed.")
            time.sleep(self.interval_seconds)

    def start_background(self) -> None:
        """Startuje daemon-thread z okresową analizą."""
        if self._thread and self._thread.is_alive():
            logger.debug("Background analysis thread already running.")
            return

        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info("Background analysis thread started (interval=%s s).",
                    self.interval_seconds)

    def run_initial(self) -> None:
        """Uruchamia analizę jednokrotnie (np. przy starcie aplikacji)."""
        try:
            logger.info("Initial analysis run started.")
            self.runner.run_all()
            logger.info("Initial analysis run finished.")
        except Exception:
            logger.exception("Initial analysis failed.")


# --- konfiguracja aplikacji FastAPI -----------------------------------------

runner = UnifiedAnalysisRunner()
scheduler = AnalysisScheduler(runner=runner)

app = FastAPI(
    title="Crypto Dashboard API",
    description="Backend API do analizy kryptowalut i udostępniania wyników frontendowi.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # w produkcji zawęź do hosta frontendu
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analysis_router)


@app.on_event("startup")
def startup_event() -> None:
    """
    Hook startowy FastAPI:
    - uruchamia analizę jednokrotnie,
    - odpala cykliczny scheduler w tle.
    """
    scheduler.run_initial()
    scheduler.start_background()

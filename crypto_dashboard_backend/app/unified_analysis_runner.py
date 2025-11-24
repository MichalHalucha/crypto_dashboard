"""
Moduł `unified_analysis_runner`

Orkiestruje wszystkie analizy kryptowalut:
- odpala skrypty z `app/services/`,
- czeka aż wygenerują JSON-y w `app/results/`,
- sprawdza świeżość po polu `generated_at`,
- scala wszystko do `all_results.json`,
- buduje widok frontendowy `frontend_view.json`
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Tuple

logger = logging.getLogger(__name__)


# === Konfiguracja jako obiekt ================================================

@dataclass
class AnalysisConfig:
    """Parametry sterujące całym procesem analizy."""

    script_dir: str = "app/services"
    results_dir: str = "app/results"

    required_script: str = "najwieksze_zmiany_24h.py"
    output_file: str = "all_results.json"

    build_view_script: str = "build_frontend_view.py"
    frontend_view_file: str = "frontend_view.json"

    remaining_scripts: List[str] = field(default_factory=lambda: [
        "krypto.py",
        "najwieksza_ilosc_transakcji_dla_krypto.py",
        "o_ktorej_krypto_jest_glosno.py",
        "RSI_MACD_srednie_kroczace.py",
        "sentyment_rynkowy.py",
        "wolumen_obrotu.py",
    ])

    freshness_timeout_seconds: int = 180
    freshness_tolerance_seconds: int = 5
    merge_min_delay_seconds: int = 0

    @property
    def required_file(self) -> str:
        """Plik JSON wymagany po uruchomieniu `required_script`."""
        base = os.path.splitext(self.required_script)[0]
        return f"{base}.json"

    @property
    def output_path(self) -> str:
        return os.path.join(self.results_dir, self.output_file)

    @property
    def frontend_view_path(self) -> str:
        return os.path.join(self.results_dir, self.frontend_view_file)


# === Główna klasa runnera ====================================================

class UnifiedAnalysisRunner:
    """
    Klasa odpowiedzialna za uruchamianie wszystkich analiz
    i budowanie zbiorczego widoku danych.
    """

    def __init__(self, config: AnalysisConfig | None = None) -> None:
        self.config = config or AnalysisConfig()

    # --- Utils ---------------------------------------------------------------

    @staticmethod
    def _read_json(path: str):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    @staticmethod
    def _parse_generated_at(dt_str: str) -> datetime:
        s = dt_str.strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        return datetime.fromisoformat(s)

    def _expected_json_files(self) -> List[str]:
        files: List[str] = [self.config.required_file]
        for script in self.config.remaining_scripts:
            base = os.path.splitext(script)[0]
            files.append(f"{base}.json")

        seen = set()
        ordered: List[str] = []
        for f in files:
            if f not in seen:
                seen.add(f)
                ordered.append(f)
        return ordered

    def _run_script(self, script_name: str) -> bool:
        script_path = os.path.join(self.config.script_dir, script_name)
        logger.info("Running script: %s", script_name)
        try:
            subprocess.run(["python3", script_path], check=True)
            logger.info("Script %s completed successfully.", script_name)
            return True
        except subprocess.CalledProcessError as e:
            logger.error("Błąd podczas uruchamiania %s: %s", script_name, e)
            return False

    def _wait_for_file(self, file_path: str, timeout: int = 30) -> bool:
        logger.info("Czekam na plik: %s", file_path)
        start = time.time()
        while not os.path.exists(file_path):
            time.sleep(1)
            if time.time() - start > timeout:
                logger.error(
                    "Timeout: nie znaleziono pliku %s po %s s.",
                    file_path,
                    timeout,
                )
                return False
        logger.info("Plik znaleziony: %s", file_path)
        return True

    # --- JEDNA generyczna funkcja sprawdzająca świeżość ----------------------

    def _check_freshness_by_generated_at(
        self,
        path: str,
        run_start_epoch: float,
        label: str,
    ) -> Tuple[bool, str, datetime | None]:
        """
        Generyczna funkcja sprawdzająca, czy plik JSON jest „świeży”
        względem bieżącego uruchomienia.

        Używana zarówno dla pojedynczych plików (np. all_results.json),
        jak i w pętli dla wielu plików.
        """
        if not os.path.exists(path):
            return False, f"{label}: plik nie istnieje", None

        try:
            data = self._read_json(path)
        except Exception as e:
            return False, f"{label}: nie można odczytać JSON ({e})", None

        ga = data.get("generated_at")
        if not isinstance(ga, str):
            return False, f"{label}: brak pola generated_at (string)", None

        try:
            dt = self._parse_generated_at(ga)
        except Exception as e:
            return False, f"{label}: niepoprawny generated_at ({e})", None

        fresh = dt.timestamp() >= run_start_epoch - self.config.freshness_tolerance_seconds
        if not fresh:
            return False, f"{label}: generated_at < start bieżącego runa", dt

        return True, "", dt

    def _wait_until_all_fresh(
        self,
        json_files: Iterable[str],
        run_start_epoch: float,
        timeout_seconds: int,
    ) -> Tuple[bool, Dict[str, datetime] | Dict[str, str]]:
        start = time.time()
        while True:
            all_ok = True
            per_file_dt: Dict[str, datetime] = {}
            diag: Dict[str, str] = {}

            for fname in json_files:
                fpath = os.path.join(self.config.results_dir, fname)
                ok, reason, dt = self._check_freshness_by_generated_at(
                    fpath, run_start_epoch, fname
                )
                if not ok:
                    all_ok = False
                    diag[fname] = reason
                else:
                    per_file_dt[fname] = dt  # type: ignore[assignment]

            if all_ok:
                return True, per_file_dt
            if time.time() - start > timeout_seconds:
                return False, diag

            time.sleep(1)

    @staticmethod
    def _hour_floor_utc(dt: datetime) -> datetime:
        dt_utc = dt.astimezone(timezone.utc)
        return dt_utc.replace(minute=0, second=0, microsecond=0)

    def _combine_json_files(
        self,
        json_files: Iterable[str],
        per_file_dt: Dict[str, datetime],
    ) -> None:
        hours = sorted(
            {self._hour_floor_utc(dt).isoformat() for dt in per_file_dt.values()}
        )

        combined = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source_hours_utc": hours,
            "files": {},
        }

        for fname in json_files:
            fpath = os.path.join(self.config.results_dir, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                combined["files"][fname] = data
            except json.JSONDecodeError as e:
                logger.warning("Pomijam %s: niepoprawny JSON (%s).", fname, e)
            except Exception as e:
                logger.warning("Pomijam %s: błąd odczytu (%s).", fname, e)

        with open(self.config.output_path, "w", encoding="utf-8") as out:
            json.dump(combined, out, ensure_ascii=False, indent=2)

        logger.info("Zapisano sklejony plik: %s", self.config.output_path)
        logger.info("Godziny źródłowe (UTC): %s", ", ".join(hours))

    # --- all_results + widok frontendowy -------------------------------------

    def _all_results_is_fresh(self, run_start_epoch: float) -> Tuple[bool, str]:
        ok, reason, _ = self._check_freshness_by_generated_at(
            self.config.output_path, run_start_epoch, "all_results.json"
        )
        return ok, reason

    def _run_build_frontend_view(self) -> None:
        script_path = os.path.join(self.config.script_dir, self.config.build_view_script)
        logger.info("[BUILD VIEW] Start — %s", script_path)
        subprocess.run(
            [
                "python3",
                script_path,
                "--in",
                self.config.output_path,
                "--out",
                self.config.frontend_view_path,
                "--tsx-root",
                ".",
            ],
            check=True,
        )
        logger.info("Wygenerowano: %s", self.config.frontend_view_path)

    # --- główna metoda -------------------------------------------------------

    def run_all(self) -> None:
        run_started_epoch = time.time()
        run_started_iso = datetime.fromtimestamp(
            run_started_epoch, tz=timezone.utc
        ).isoformat()
        logger.info("[RUN ALL SCRIPTS] Start @ %s", run_started_iso)

        # 1) najważniejszy skrypt
        if not self._run_script(self.config.required_script):
            logger.error("Przerywam — błąd przy %s", self.config.required_script)
            return

        # 2) czekaj na wymagany plik
        required_path = os.path.join(self.config.results_dir, self.config.required_file)
        if not self._wait_for_file(required_path, timeout=30):
            logger.error(
                "Przerywam — nie znaleziono pliku %s", self.config.required_file
            )
            return

        # 3) pozostałe skrypty
        for script in self.config.remaining_scripts:
            self._run_script(script)

        # 4) opcjonalny bufor
        elapsed = time.time() - run_started_epoch
        if (
            self.config.merge_min_delay_seconds > 0
            and elapsed < self.config.merge_min_delay_seconds
        ):
            delay = self.config.merge_min_delay_seconds - elapsed
            logger.info(
                "Czekam %s s przed scaleniem (bufor I/O).",
                int(delay),
            )
            time.sleep(delay)

        # 5) świeżość plików
        json_files = self._expected_json_files()
        logger.info(
            "[JSON MERGE] Sprawdzam świeżość (po generated_at) wszystkich plików JSON…"
        )
        all_fresh, payload = self._wait_until_all_fresh(
            json_files,
            run_start_epoch=run_started_epoch,
            timeout_seconds=self.config.freshness_timeout_seconds,
        )

        if not all_fresh:
            logger.error("Pomijam sklejanie — nie wszystkie pliki są świeże:")
            for fname, reason in payload.items():  # type: ignore[union-attr]
                logger.error("  • %s: %s", fname, reason)
            logger.info("[RUN ALL SCRIPTS] Done")
            return

        # 6) scal pliki
        self._combine_json_files(json_files, per_file_dt=payload)  # type: ignore[arg-type]

        # 7) sprawdź świeżość all_results.json
        ok, reason = self._all_results_is_fresh(run_started_epoch)
        if not ok:
            logger.error("Pomijam build widoku — %s", reason)
            logger.info("[RUN ALL SCRIPTS] Done")
            return

        # 8) zbuduj widok frontendowy
        try:
            self._run_build_frontend_view()
        except subprocess.CalledProcessError:
            logger.exception("[BUILD VIEW] Błąd")
            logger.info("[RUN ALL SCRIPTS] Done")
            return

        logger.info("[RUN ALL SCRIPTS] Done")


# --- prosty wrapper dla kompatybilności --------------------------------------

_default_runner = UnifiedAnalysisRunner()


def run_all() -> None:
    """
    Wrapper dla zachowania starego API:
    z innych modułów możesz dalej wywoływać `run_all()`,
    a pod spodem działa obiekt `UnifiedAnalysisRunner`.
    """
    _default_runner.run_all()


if __name__ == "__main__":
    # Możliwość ręcznego odpalenia z terminala:
    #   python -m app.unified_analysis_runner
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    run_all()

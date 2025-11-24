"""
Analiza „o której krypto jest głośno” na podstawie:

- Google Trends (ostatnie 24h),
- Google News (liczba newsów RSS),
- Twitter (symulacja liczby wzmianek).

Źródło tickerów:
- WYŁĄCZNIE app/results/najwieksze_zmiany_24h.json
  (BASE z symboli BASE/QUOTE, status == "ok").

Jeśli plik nie istnieje lub nie zawiera poprawnych danych:
- zapisujemy pusty wynik (bez fallbacku na sztywne tickery).

Wynik:
- app/results/o_ktorej_krypto_jest_glosno.json

Możliwe uruchomienie:
- jako skrypt (python app/services/o_ktorej_krypto_jest_glosno.py),
- z kodu Pythona przez klasę HypeAnalysisService.
"""

import json
import logging
import os
import random
import time
import warnings
from dataclasses import dataclass
from datetime import datetime
from typing import List, Dict, Tuple, Optional, Any

import feedparser  # type: ignore
from pytrends.request import TrendReq  # type: ignore
from pytz import timezone  # type: ignore

logger = logging.getLogger(__name__)

warnings.filterwarnings("ignore", category=FutureWarning)

# ─────────────────── Konfiguracja ───────────────────
TOP24H_JSON_PATH = "app/results/najwieksze_zmiany_24h.json"
TOP_N: Optional[int] = 20  # None = bierz wszystkie z pliku

NEWS_WEIGHT = 5
TWITTER_WEIGHT = 3
SLEEP_BETWEEN_CALLS = 0.5


# ─────────────────── Wejście ───────────────────

def load_top_bases_from_json(path: str, top_n: Optional[int] = TOP_N) -> Tuple[List[str], List[str]]:
    """
    Czyta najwieksze_zmiany_24h.json i zwraca:
      - bases: lista 'BASE' (np. ["JUV","BIO",...]),
      - raw_symbols: lista 'BASE/QUOTE' po filtrze status=='ok'.

    Jeśli plik jest niedostępny / pusty / ma zły format:
      - zwraca ([], []) i loguje ostrzeżenie.
    """
    if not os.path.exists(path):
        logger.warning("Plik %s nie istnieje – brak danych do analizy hype.", path)
        return [], []

    try:
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
    except Exception as e:
        logger.exception("Błąd czytania %s: %s", path, e)
        return [], []

    rows = payload.get("data", [])
    if not isinstance(rows, list) or not rows:
        logger.warning(
            "Plik %s nie zawiera sekcji 'data' lub lista jest pusta – brak danych do analizy hype.",
            path,
        )
        return [], []

    # filtr: status == ok + symbol jako string
    filtered = [
        r
        for r in rows
        if isinstance(r, dict)
        and r.get("status") == "ok"
        and isinstance(r.get("symbol"), str)
    ]

    # sort malejąco po change_24h_pct (None na koniec)
    filtered.sort(
        key=lambda r: (r.get("change_24h_pct") is not None, r.get("change_24h_pct")),
        reverse=True,
    )

    if top_n is not None:
        filtered = filtered[:top_n]

    bases: List[str] = []
    raw_symbols: List[str] = []
    seen = set()

    for r in filtered:
        sym = (r.get("symbol") or "").strip().upper()  # np. "JUV/USDT"
        if "/" in sym:
            base = sym.split("/", 1)[0]
        else:
            # gdyby kiedyś przyszło "BTCUSDT" itd.
            base = (
                sym.replace("USDT", "")
                .replace("BUSD", "")
                .replace("USDC", "")
                .replace("FDUSD", "")
            )
        if base and base not in seen:
            bases.append(base)
            raw_symbols.append(sym)
            seen.add(base)

    if not bases:
        logger.warning(
            "W pliku %s nie udało się wydobyć żadnych tickerów BASE (status=='ok').",
            path,
        )
        return [], []

    return bases, raw_symbols


# ─────────────────── Normalizacja zapytań ───────────────────

def normalize_search_terms(ticker: str) -> List[str]:
    """
    Buduje listę fraz do Google Trends / News dla danego tickera.

    Świadomie prosta wersja:
    - tylko "<TICKER> crypto",
    - bez żadnych zahardkodowanych wyjątków / fan tokenów,
      żeby 100% tickerów pochodziło z najwieksze_zmiany_24h.json.
    """
    t = ticker.upper().strip()
    return [f"{t} crypto"]


# ─────────────────── Źródła danych ───────────────────

def get_google_trends_data(
    cryptos: List[str],
) -> Tuple[Dict[str, int], Dict[str, List[Dict[str, int]]]]:
    """
    Dla każdego tickera buduje termin(y) wyszukiwania i sumuje serię 'interest_over_time'.
    Zwraca:
      - trends_scores[ticker] = suma punktów (ostatnie 24h),
      - trends_series_raw[ticker] = lista {timestamp, value}.
    """
    pytrends = TrendReq(hl="en-US", tz=360)
    trends_scores: Dict[str, int] = {}
    trends_series_raw: Dict[str, List[Dict[str, int]]] = {}

    for ticker in cryptos:
        terms = normalize_search_terms(ticker)
        total_score = 0
        bucket: Dict[int, int] = {}

        for term in terms:
            try:
                pytrends.build_payload([term], timeframe="now 1-d")
                data = pytrends.interest_over_time()
                if not data.empty:
                    series = data[[term]].copy()
                    for ts, row in series.iterrows():
                        ts_epoch = int(ts.to_pydatetime().timestamp())
                        val = int(row[term])
                        total_score += val
                        bucket[ts_epoch] = bucket.get(ts_epoch, 0) + val
                time.sleep(SLEEP_BETWEEN_CALLS)
            except Exception as e:
                logger.warning(
                    "Błąd (Google Trends) dla '%s' / '%s': %s", ticker, term, e
                )

        merged_series = [
            {"timestamp": ts, "value": bucket[ts]} for ts in sorted(bucket.keys())
        ]
        trends_scores[ticker] = int(total_score)
        trends_series_raw[ticker] = merged_series

    return trends_scores, trends_series_raw


def get_news_mentions(cryptos: List[str]) -> Dict[str, int]:
    """
    Dla każdego tickera:
      - buduje zapytania do Google News RSS,
      - liczy liczbę wpisów (entries),
      - bierze maksimum z wariantów fraz.
    """
    news_counts: Dict[str, int] = {}
    for ticker in cryptos:
        variants = normalize_search_terms(ticker)
        best = 0
        for term in variants:
            query = term.replace(" ", "+")
            url = f"https://news.google.com/rss/search?q={query}"
            try:
                feed = feedparser.parse(url)
                best = max(best, len(feed.entries))
            except Exception as e:
                logger.warning(
                    "Błąd (Google News) dla '%s' / '%s': %s", ticker, term, e
                )
            time.sleep(SLEEP_BETWEEN_CALLS)
        news_counts[ticker] = best
    return news_counts


def get_twitter_mentions(cryptos: List[str]) -> Dict[str, int]:
    """
    Placeholder/symulacja liczby wzmianek na Twitterze (X).
    W przyszłości możesz to podmienić na prawdziwe API.
    """
    return {crypto: random.randint(0, 100) for crypto in cryptos}


# ─────────────────── Scoring ───────────────────

def score_cryptos(
    trend_scores: Dict[str, int],
    news_counts: Dict[str, int],
    twitter_counts: Dict[str, int],
    trends_series_raw: Dict[str, List[Dict[str, int]]],
) -> List[Dict]:
    """
    Łączy dane z Google Trends, Google News i Twittera w jeden score.
    """
    result = []
    for crypto in trend_scores:
        trend = int(trend_scores.get(crypto, 0))
        news = int(news_counts.get(crypto, 0))
        tweets = int(twitter_counts.get(crypto, 0))
        score = trend + news * NEWS_WEIGHT + tweets * TWITTER_WEIGHT
        result.append(
            {
                "name": crypto,
                "trend": trend,
                "news": news,
                "tweets": tweets,
                "score": int(score),
                "trend_series": trends_series_raw.get(crypto, []),
            }
        )
    return sorted(result, key=lambda x: x["score"], reverse=True)


# ─────────────────── Serwis OOP + main ───────────────────

@dataclass
class HypeAnalysisService:
    """
    Serwis odpowiedzialny za analizę „o której krypto jest głośno”.
    Dane wejściowe pochodzą WYŁĄCZNIE z najwieksze_zmiany_24h.json.
    """

    input_path: str = TOP24H_JSON_PATH
    output_dir: str = "app/results"
    output_filename: str = "o_ktorej_krypto_jest_glosno.json"

    @property
    def output_path(self) -> str:
        return os.path.join(self.output_dir, self.output_filename)

    def run(self) -> Dict[str, Any]:
        """
        Główny przebieg:
        1. wczytaj tickery BASE z najwieksze_zmiany_24h.json,
        2. jeśli brak tickerów → zapisz pusty wynik i zakończ,
        3. pobierz dane z Google Trends,
        4. pobierz dane z Google News,
        5. zasymuluj Twitter,
        6. policz score i zapisz wynik do JSON.
        """
        bases, raw_symbols = load_top_bases_from_json(self.input_path, TOP_N)

        if not bases:
            logger.warning(
                "Brak tickerów do analizy hype (najwieksze_zmiany_24h.json puste/niepoprawne). "
                "Zapisuję pusty wynik."
            )
            warsaw_time = datetime.now(timezone("Europe/Warsaw"))
            empty_output: Dict[str, Any] = {
                "generated_at": warsaw_time.isoformat(),
                "generated_at_human": warsaw_time.strftime("%Y-%m-%d %H:%M:%S"),
                "source_file": self.input_path,
                "top_n": TOP_N,
                "input_symbols_raw": raw_symbols,
                "input_bases": [],
                "weights": {"news": NEWS_WEIGHT, "twitter": TWITTER_WEIGHT},
                "data": [],
            }
            os.makedirs(self.output_dir, exist_ok=True)
            with open(self.output_path, "w", encoding="utf-8") as f:
                json.dump(empty_output, f, indent=2, ensure_ascii=False)
            logger.info("Zapisano pusty wynik hype-analizy do: %s", self.output_path)
            return empty_output

        cryptos = bases  # dokładnie te BASE, które wyszły z najwieksze_zmiany_24h.json
        logger.info("Start analizy „o której krypto jest głośno” dla: %s", cryptos)

        logger.info("Google Trends…")
        trend_scores, trends_series_raw = get_google_trends_data(cryptos)
        time.sleep(SLEEP_BETWEEN_CALLS)

        logger.info("Google News…")
        news_counts = get_news_mentions(cryptos)
        time.sleep(SLEEP_BETWEEN_CALLS)

        logger.info("Twitter (symulacja)…")
        twitter_counts = get_twitter_mentions(cryptos)

        logger.info("Obliczanie score…")
        results = score_cryptos(
            trend_scores, news_counts, twitter_counts, trends_series_raw
        )

        warsaw_time = datetime.now(timezone("Europe/Warsaw"))
        output: Dict[str, Any] = {
            "generated_at": warsaw_time.isoformat(),
            "generated_at_human": warsaw_time.strftime("%Y-%m-%d %H:%M:%S"),
            "source_file": self.input_path,
            "top_n": TOP_N,
            "input_symbols_raw": raw_symbols,
            "input_bases": cryptos,
            "weights": {"news": NEWS_WEIGHT, "twitter": TWITTER_WEIGHT},
            "data": results,
        }

        os.makedirs(self.output_dir, exist_ok=True)
        with open(self.output_path, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)

        logger.info("Wynik hype-analizy zapisany do: %s", self.output_path)
        return output


def main() -> Dict[str, Any]:
    service = HypeAnalysisService()
    return service.run()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    main()

"""
Builder widoku frontendowego z agregatu `all_results.json`.

Moduł:
- czyta `all_results.json` (zbudowany przez unified_analysis_runner),
- wyciąga dane z poszczególnych analiz (krypto, wolumen, sentyment, hype, itp.),
- opcjonalnie parsuje TSX-y (sekcje frontu), żeby wyciągnąć tytuły/opisy,
- buduje uproszczony JSON `frontend_view.json`, który jest łatwy do wyrenderowania w React + TS.

Domyślne ścieżki:
- input: app/results/all_results.json
- output: app/results/frontend_view.json

Możliwe użycie:
- jako skrypt z CLI (z `--in`, `--out`, `--tsx-root`),
- jako biblioteka przez klasę FrontendViewBuilder.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

# --- Ścieżki domyślne zakotwiczone względem pliku ---
SCRIPT_DIR = Path(__file__).resolve().parent
RESULTS_DIR = SCRIPT_DIR / "app" / "results"  # Używane tylko jako fallback do CLI

DEFAULT_INPUT = str(RESULTS_DIR / "all_results.json")
DEFAULT_OUTPUT = str(RESULTS_DIR / "frontend_view.json")

# Pliki TSX – do odczytu tytułów/opisów; możesz nadpisać root przez --tsx-root
TSX_FILES = {
    "GlosnoscSection.tsx": "GlosnoscSection.tsx",
    "KryptoTrendSection.tsx": "KryptoTrendSection.tsx",
    "NajwiekszyWolumenSection.tsx": "NajwiekszyWolumenSection.tsx",
    "RSISection.tsx": "RSISection.tsx",
    "SentymentSection.tsx": "SentymentSection.tsx",
    "WolumenSection.tsx": "WolumenSection.tsx",
    "Zmiany24hSection.tsx": "Zmiany24hSection.tsx",
    "App.tsx": "App.tsx",
}


def to_warsaw_human(iso_dt: Optional[str]) -> Optional[str]:
    """
    Konwertuje ISO8601 na string w strefie Europe/Warsaw (YYYY-MM-DD HH:MM:SS).
    """
    if not iso_dt:
        return None
    try:
        dt = datetime.fromisoformat(iso_dt.replace("Z", "+00:00"))
        return dt.astimezone(ZoneInfo("Europe/Warsaw")).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return iso_dt


def last_valid(arr: Optional[List[Optional[float]]]) -> Optional[float]:
    """
    Zwraca ostatnią nie-None wartość z listy (lub None).
    """
    if not arr:
        return None
    for v in reversed(arr):
        if v is not None:
            return v
    return None


def clean_symbol_pair_like_front(symbol: str) -> str:
    """
    Usuwa sufiksy /USDT, /USDC, :USDT, :USDC jak na froncie (do display).
    """
    return re.sub(r"[/|:]USDT|[/|:]USDC", "", symbol or "", flags=re.IGNORECASE)


def replace_usdt(symbol: str) -> str:
    """
    Usuwa sufix '/USDT' (np. 'BTC/USDT' → 'BTC').
    """
    return (symbol or "").replace("/USDT", "")


def sentiment_emoji(value: Optional[float]) -> str:
    """
    Prosta mapka indeksu Fear & Greed na emoji.
    """
    if value is None:
        return "😐"
    if value <= 24:
        return "😱"
    if value <= 49:
        return "😟"
    if value <= 74:
        return "😈"
    return "🤑"


def load_tsx(path: str) -> str:
    """
    Wczytuje treść pliku TSX (jeśli istnieje); w razie braku zwraca pusty string.
    """
    p = Path(path)
    if not p.exists():
        return ""
    return p.read_text(encoding="utf-8", errors="ignore")


def extract_title_and_description_from_tsx(tsx_text: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Próbujemy wyciągnąć:
    - <h2>...</h2> jako tytuł,
    - <p>...</p> w sekcji 'Opis:' jako opis, ewentualnie pierwszy <p>.
    """
    title_match = re.search(r"<h2[^>]*>(.*?)</h2>", tsx_text, flags=re.DOTALL)
    title = title_match.group(1).strip() if title_match else None

    opis_match = re.search(r"Opis[^<]*<p[^>]*>(.*?)</p>", tsx_text, flags=re.DOTALL)
    if opis_match:
        desc_html = opis_match.group(1)
    else:
        p_match = re.search(r"<p[^>]*>(.*?)</p>", tsx_text, flags=re.DOTALL)
        desc_html = p_match.group(1) if p_match else None

    desc = None
    if desc_html:
        desc = desc_html
        desc = desc.replace("<br />", "\n").replace("<br/>", "\n").replace("<br>", "\n")
        desc = re.sub(r"\{.*?\}", "", desc)
        desc = re.sub(r"<.*?>", "", desc)
        desc = re.sub(r"\xa0", " ", desc)
        desc = re.sub(r"[ \t]+", " ", desc)
        desc = re.sub(r" ?\n ?", "\n", desc).strip()
    return title, desc


DEFAULT_DESCRIPTIONS = {
    "GlosnoscSection.tsx": "Analiza popularności kryptowalut w Google Trends, Google News oraz na Twitterze (liczba wzmianek).",
    "KryptoTrendSection.tsx": "Trendy i decyzje na podstawie średnich kroczących SMA-5 i SMA-20 (ostatnie wartości i sugerowana decyzja).",
    "NajwiekszyWolumenSection.tsx": "24-godzinny wolumen transakcyjny (quoteVolume) dla par do USDT/USDC.",
    "RSISection.tsx": "RSI, MACD, SMA oraz ADX. Scoring (0–4) = liczba spełnionych sygnałów.",
    "SentymentSection.tsx": "Fear & Greed Index (0–100): 0–24=Extreme Fear, 25–49=Fear, 50–74=Greed, 75–100=Extreme Greed.",
    "WolumenSection.tsx": "Porównanie wolumenu z ostatniej godziny ze średnią z 48h; wyłapywanie anomalii aktywności.",
    "Zmiany24hSection.tsx": "Największe stabilne wzrosty w ciągu 24h na rynku spot (filtrowane pod ‘pompki’).",
}


def build_view(all_results: Dict[str, Any], tsx_root: Path) -> Dict[str, Any]:
    """
    Buduje strukturę `frontend_view.json` na podstawie:
    - all_results.json (zawiera 'files': {...}),
    - opcjonalnych TSX (tytuły/opisy sekcji).

    Zwraca słownik gotowy do zapisania do pliku JSON.
    """
    files = all_results.get("files", {})

    # --- Meta z TSX ---
    tsx_meta: Dict[str, Dict[str, Optional[str]]] = {}
    for name, rel_path in TSX_FILES.items():
        text = load_tsx(str(tsx_root / rel_path))
        title, desc = extract_title_and_description_from_tsx(text)
        if not desc:
            desc = DEFAULT_DESCRIPTIONS.get(name)
        tsx_meta[name] = {"title": title, "description": desc}

    # 🔊 Głośność (hype)
    glos = files.get("o_ktorej_krypto_jest_glosno.json") or {}
    glos_items = glos.get("data") or []
    glos_sorted = sorted(
        [
            {
                "name": x.get("name"),
                "score": x.get("score"),
                "tweets": x.get("tweets"),
            }
            for x in glos_items
            if x
        ],
        key=lambda x: (x.get("tweets") or 0),
        reverse=True,
    )
    glos_title = tsx_meta["GlosnoscSection.tsx"]["title"] or "🔊 Popularność w social media"
    glos_desc = tsx_meta["GlosnoscSection.tsx"]["description"]
    glos_section = {
        "title": glos_title,
        "description": glos_desc,
        "generated_at_human": glos.get("generated_at_human"),
        "data": glos_sorted,
        "items_rendered": [
            {
                "label": f"{it['name']}",
                "score": it["score"],
                "tweets_label": f"Tweetów: {it['tweets']}",
            }
            for it in glos_sorted
        ],
    }

    # 🧠 Trendy (SMA)
    krypto = files.get("krypto.json") or {}
    krypto_items = krypto.get("data") or []
    krypto_transformed = []
    for e in krypto_items:
        sma5_last = last_valid(e.get("sma_5"))
        sma20_last = last_valid(e.get("sma_20"))
        krypto_transformed.append(
            {
                "symbol": e.get("symbol"),
                "trend": e.get("trend"),
                "decision": e.get("decision"),
                "sma_5": e.get("sma_5"),
                "sma_20": e.get("sma_20"),
                "sma_5_last_2dp": None
                if sma5_last is None
                else round(float(sma5_last), 2),
                "sma_20_last_2dp": None
                if sma20_last is None
                else round(float(sma20_last), 2),
            }
        )
    kryp_title = tsx_meta["KryptoTrendSection.tsx"]["title"] or "🧠 Trendy i decyzje"
    kryp_desc = tsx_meta["KryptoTrendSection.tsx"]["description"]
    krypto_section = {
        "title": kryp_title,
        "description": kryp_desc,
        "generated_at_human": krypto.get("generated_at_human"),
        "data": krypto_transformed,
    }

    # 💰 Największa ilość transakcji (24h)
    najw = files.get("najwieksza_ilosc_transakcji_dla_krypto.json") or {}
    najw_items = najw.get("data") or []
    najw_transformed = [
        {
            "symbol": e.get("symbol"),
            "symbol_display": clean_symbol_pair_like_front(e.get("symbol", "")),
            "volume_24h": e.get("volume_24h"),
        }
        for e in najw_items
    ]
    najw_title = (
        tsx_meta["NajwiekszyWolumenSection.tsx"]["title"]
        or "💰 Największa ilość transakcji w ciągu 24h"
    )
    najw_desc = tsx_meta["NajwiekszyWolumenSection.tsx"]["description"]
    najwiekszy_wolumen_section = {
        "title": najw_title,
        "description": najw_desc,
        "generated_at_human": najw.get("generated_at_human"),
        "data": najw_transformed,
    }

    # 🚀 Zmiany 24h
    zm24 = files.get("najwieksze_zmiany_24h.json") or {}
    zm24_items = zm24.get("data") or []
    zm24_transformed = [
        {
            "symbol": e.get("symbol"),
            "symbol_display": replace_usdt(e.get("symbol", "")),
            "change_24h_pct": e.get("change_24h_pct"),
            "change_24h_pct_2dp": None
            if e.get("change_24h_pct") is None
            else round(float(e["change_24h_pct"]), 2),
        }
        for e in zm24_items
    ]
    zm24_title = tsx_meta["Zmiany24hSection.tsx"]["title"] or "🚀 Największe zmiany cen 24h"
    zm24_desc = tsx_meta["Zmiany24hSection.tsx"]["description"]
    zmiany24_section = {
        "title": zm24_title,
        "description": zm24_desc,
        "generated_at_human": zm24.get("generated_at_human"),
        "data": zm24_transformed,
    }

    # 📊 RSI / MACD / SMA / ADX
    rsi = files.get("RSI_MACD_srednie_kroczace.json") or {}
    rsi_data = (rsi.get("data") or {}).get("complete") or []
    rsi_sorted = sorted(rsi_data, key=lambda x: (x.get("symbol") or ""))

    def stars(score: Optional[float]) -> Optional[str]:
        if score is None:
            return None
        s = int(score)
        s = 0 if s < 0 else 4 if s > 4 else s
        return "★" * s + "☆" * (4 - s)

    for e in rsi_sorted:
        if "score" in e and isinstance(e["score"], (int, float)):
            e["score_stars"] = stars(e["score"])
            e["score_max"] = 4

    rsi_title = tsx_meta["RSISection.tsx"]["title"] or "📊 RSI, MACD i średnie kroczące"
    rsi_desc = tsx_meta["RSISection.tsx"]["description"]
    rsi_section = {
        "title": rsi_title,
        "description": rsi_desc,
        "generated_at_human": rsi.get("generated_at_human"),
        "data": {
            "complete": rsi_sorted,
            "failed_analysis": (rsi.get("data") or {}).get("failed_analysis") or [],
        },
    }

    # 😐 Sentyment
    sent = files.get("sentyment_rynkowy.json") or {}
    sent_data = sent.get("data") or {}
    fg = sent_data.get("fear_greed_index") or {}
    emoji = sentiment_emoji(fg.get("value"))
    sent_title_base = (
        tsx_meta["SentymentSection.tsx"]["title"] or "😐 Sentyment Rynkowy"
    )
    # Podmiana ewentualnego {sentimentEmoji} w tytule
    sent_title = re.sub(r"\{.*?sentimentEmoji.*?\}", emoji, sent_title_base)
    sent_desc = tsx_meta["SentymentSection.tsx"]["description"]
    sent_section = {
        "title": sent_title,
        "description": sent_desc,
        "generated_at_human": sent.get("generated_at_human")
        or to_warsaw_human(sent.get("generated_at")),
        "data": sent_data,
        "emoji": emoji,
    }

    # 📉 Wolumen (anomalia)
    wol = files.get("wolumen_obrotu.json") or {}
    wol_items = wol.get("data") or []
    wol_sorted = sorted(
        wol_items, key=lambda x: (x.get("volume_change_pct") or 0), reverse=True
    )

    def pct_text(v: Optional[float]) -> Optional[str]:
        if v is None:
            return None
        sign = "+" if v > 0 else ""
        return f"{sign}{v:.2f}%"

    wol_title = tsx_meta["WolumenSection.tsx"]["title"] or "📉 Wolumen obrotu"
    wol_desc = tsx_meta["WolumenSection.tsx"]["description"]
    wol_transformed = []
    for e in wol_sorted:
        wol_transformed.append(
            {
                "symbol": e.get("symbol"),
                "avg_volume": e.get("avg_volume"),
                "last_volume": e.get("last_volume"),
                "volume_change_pct": e.get("volume_change_pct"),
                "description": e.get("description"),
                "volume_change_pct_text": pct_text(e.get("volume_change_pct")),
            }
        )
    wolumen_section = {
        "title": wol_title,
        "description": wol_desc,
        "generated_at_human": wol.get("generated_at_human"),
        "data": wol_transformed,
    }

    executed_at = to_warsaw_human(all_results.get("generated_at")) or datetime.now(
        ZoneInfo("Europe/Warsaw")
    ).strftime("%Y-%m-%d %H:%M:%S")

    view = {
        "executed_at": executed_at,
        "results": {
            "krypto": krypto_section,
            "najwieksza_ilosc_transakcji_dla_krypto": najwiekszy_wolumen_section,
            "najwieksze_zmiany_24h": zmiany24_section,
            "o_ktorej_krypto_jest_glosno": glos_section,
            "RSI_MACD_srednie_kroczace": rsi_section,
            "sentyment_rynkowy": sent_section,
            "wolumen_obrotu": wolumen_section,
        },
        "source_hours_utc": all_results.get("source_hours_utc"),
    }
    return view


@dataclass
class FrontendViewBuilder:
    """
    Wygodny wrapper/serwis do budowy `frontend_view.json`.
    """

    input_path: str
    output_path: str
    tsx_root: str

    def run(self) -> str:
        """
        Czyta `all_results.json`, buduje widok i zapisuje do `output_path`.
        Zwraca ścieżkę do pliku wynikowego.
        """
        in_path = Path(self.input_path)
        out_path = Path(self.output_path)
        tsx_root_path = Path(self.tsx_root)

        logger.info(
            "Buduję frontend_view: input=%s, output=%s, tsx_root=%s",
            in_path,
            out_path,
            tsx_root_path,
        )

        out_path.parent.mkdir(parents=True, exist_ok=True)
        with in_path.open("r", encoding="utf-8") as f:
            all_results = json.load(f)

        view = build_view(all_results, tsx_root_path)

        with out_path.open("w", encoding="utf-8") as f:
            json.dump(view, f, ensure_ascii=False, indent=2)

        logger.info("frontend_view zapisany do: %s", out_path)
        return str(out_path)


def main(input_path: str, output_path: str, tsx_root: str) -> str:
    """
    Stary punkt wejścia (funkcja) – dla kompatybilności.
    """
    builder = FrontendViewBuilder(
        input_path=input_path,
        output_path=output_path,
        tsx_root=tsx_root,
    )
    return builder.run()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(
        description=(
            "Build frontend-like view JSON from all_results.json "
            "(reads/writes app/results)"
        )
    )
    parser.add_argument(
        "--in",
        dest="input_path",
        default=DEFAULT_INPUT,
        help="Path to all_results.json (default: app/results/all_results.json)",
    )
    parser.add_argument(
        "--out",
        dest="output_path",
        default=DEFAULT_OUTPUT,
        help="Output JSON path (default: app/results/frontend_view.json)",
    )
    parser.add_argument(
        "--tsx-root",
        dest="tsx_root",
        default=str(SCRIPT_DIR),
        help="Folder with TSX files (default: script folder)",
    )
    args = parser.parse_args()
    outp = main(args.input_path, args.output_path, args.tsx_root)
    print(outp)

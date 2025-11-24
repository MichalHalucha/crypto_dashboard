# Crypto Analysis Dashboard

Aplikacja do analizy rynku kryptowalut:

- **Backend**: Python + FastAPI  
- **Analizy**: Binance (ccxt), wskaźniki techniczne (RSI, MACD, SMA, ADX), wolumen, sentyment, Google Trends / News  
- **Frontend**: React + TypeScript (`react_ts_dashboard/`)

---

## 1. Wymagania wstępne

### Backend (Python)

- Python **3.11+** (u Ciebie w projekcie jest 3.13 – OK)
- `pip` (menedżer pakietów Pythona)

### Frontend (React)

- Node.js (zalecane LTS, np. 20.x)
- `npm` (instaluje się razem z Node.js)

---

## 2. Uruchamianie projektu

```bash
git clone <URL_Twojego_repo>
cd PyCharmMiscProject

python3 -m venv .venv
source .venv/bin/activate

Instalacja zależności
pip install -r requirements.txt

Uruchomienie backendu
Z aktywnym venv, w katalogu głównym projektu:
uvicorn app.main:app --reload
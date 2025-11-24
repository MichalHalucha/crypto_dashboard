# Crypto Dashboard – Frontend (React + TypeScript + Vite)

To jest część frontendowa aplikacji **Crypto Analysis Dashboard**.  
Wyświetla wyniki analiz z backendu (FastAPI) w formie czytelnego dashboardu.

---

## 1. Wymagania wstępne

- **Node.js**: zalecana wersja LTS (np. 20.x)
- **npm**: instaluje się razem z Node.js
- Działający backend:
  - domyślnie aplikacja oczekuje backendu pod adresem  
    `http://127.0.0.1:8000/analiza`  
    (tak jest wpisane w `src/App.tsx`).

---

## 2. Instalacja i uruchamianie

Zakładam, że jesteś w katalogu frontendu (tam gdzie `package.json`).

```bash
# 1. Instalacja zależności
npm install

# 2. Uruchomienie frontendu (dev server Vite)
npm run dev

# 3. Zbudowanie wersji produkcyjnej (do wrzucenia na serwer)
npm run build

# 4. Lokalne podglądanie buildu (serwowane statycznie)
npm run preview

/**
 * Główny komponent dashboardu:
 *
 * - pobiera dane z backendu (`GET /analiza`),
 * - trzyma je w stanie komponentu (`data`, `error`),
 * - przekazuje odpowiednie fragmenty do sekcji:
 *   - Sentyment rynkowy,
 *   - Trendy i decyzje (SMA),
 *   - Największy wolumen transakcji 24h,
 *   - Największe zmiany cen 24h,
 *   - RSI / MACD / średnie kroczące,
 *   - Wolumen obrotu,
 *   - Głośność w social media.
 *
 * Źródłem danych jest sklejony JSON generowany po stronie backendu
 * (routa `/analiza` korzysta z plików w `app/results/`).
 */

import React, { useEffect, useState } from 'react';
import axios from 'axios';
import { KryptoTrendSection } from './components/sections/KryptoTrendSection';
import { NajwiekszyWolumenSection } from './components/sections/NajwiekszyWolumenSection';
import { Zmiany24hSection } from './components/sections/Zmiany24hSection';
import { RSISection } from './components/sections/RSISection';
import { GlosnoscSection } from './components/sections/GlosnoscSection';
import { SentymentSection } from './components/sections/SentymentSection';
import { WolumenSection } from './components/sections/WolumenSection';

//
// Typy danych dopasowane do struktury odpowiedzi z backendu (/analiza)
// (na później spokojnie przeniesiemy to do osobnego pliku `types.ts`).
//

interface KryptoEntry {
  symbol: string;
  trend: string;
  decision: string;
  sma_5?: number[];
  sma_20?: number[];
}

interface NajwiekszyWolumen {
  symbol: string;
  volume_24h: number;
}

interface ZmianaCen {
  symbol: string;
  change_24h_pct: number;
}

interface RSIEntry {
  symbol: string;
  rsi: number;
  rsi_signal: string;
  macd: number;
  macd_signal: number;
  macd_decision: string;
  sma_5: number;
  sma_20: number;
  sma_decision: string;
  adx: number;
  adx_strength: string;
}

interface GlosnoscEntry {
  name: string;
  score: number;
  tweets: number;
}

interface SentymentData {
  generated_at?: string;
  generated_at_human?: string;
  data?: {
    fear_greed_index?: {
      value: number;
      classification: string;
    };
    altcoin_season_index?: {
      value?: number;
      classification?: string;
      error?: string;
    };
  };
}

interface WolumenEntry {
  symbol: string;
  last_volume: number;
  avg_volume: number;
  volume_change_pct: number;
  description: string;
}

interface AnalizaResponse {
  executed_at: string;
  results: {
    krypto?: { data: KryptoEntry[] };
    najwieksza_ilosc_transakcji_dla_krypto?: { data: NajwiekszyWolumen[] };
    najwieksze_zmiany_24h?: { data: ZmianaCen[] };
    o_ktorej_krypto_jest_glosno?: { data: GlosnoscEntry[] };
    RSI_MACD_srednie_kroczace?: {
      data: {
        complete: RSIEntry[];
        failed_analysis: any[]; // TODO: ostypować, gdy będziesz używać tej części na froncie
      };
    };
    sentyment_rynkowy?: SentymentData;
    wolumen_obrotu?: { data: WolumenEntry[] };
  };
  selected_cryptos?: string[];
}

/**
 * Hook: pobiera dane z backendu i trzyma w stanie.
 * Oddzielam to w funkcję, żeby było jasne co robi.
 */
const useAnalizaData = () => {
  const [data, setData] = useState<AnalizaResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchData = async () => {
    try {
      const res = await axios.get<AnalizaResponse>('http://127.0.0.1:8000/analiza');
      setData(res.data);
      setError(null);
    } catch (err) {
      console.error('❌ Błąd pobierania danych:', err);
      setError('Nie udało się pobrać danych z backendu.');
    }
  };

  useEffect(() => {
    // pierwszy strzał od razu po załadowaniu strony
    fetchData();

    // kolejne odświeżenie co 6,5 godziny (390 minut)
    const interval = setInterval(fetchData, 1000 * 60 * 390);
    return () => clearInterval(interval);
  }, []);

  return { data, error };
};

const App: React.FC = () => {
  const { data, error } = useAnalizaData();

  if (error) {
    return <div className="container error">❌ {error}</div>;
  }

  if (!data) {
    return <div className="container loading">⏳ Ładowanie danych...</div>;
  }

  return (
    <div className="container">
      <h1 className="dashboard-title">📊 Crypto Dashboard</h1>
      <p className="executed-at">
        <strong>Ostatnia analiza:</strong> {data.executed_at}
      </p>

      {/* Informacja tekstowa o kolejności pipeline'u – zgodna z backendem */}
      <p
        className="pipeline-note"
        style={{ marginTop: '0.25rem', marginBottom: '1rem', fontSize: '0.95rem', opacity: 0.85 }}
      >
        <strong>Kolejność wykonywania analiz dla TOP 20 kryptowalut, które osiągnęły największy skok w ciągu 24h:</strong>{' '}
        Największe zmiany cen 24h → Trendy i decyzje → Największa liczba transakcji 24h → Głośność (social) → RSI/MACD/Średnie
        kroczące → Sentyment rynkowy → Wolumen obrotu.
      </p>

      <div className="dashboard-grid">
        {/* Sentyment Rynkowy + Trendy i decyzje */}
        <div className="double-column-group">
          <SentymentSection data={data.results.sentyment_rynkowy ?? null} />
          <KryptoTrendSection data={data.results.krypto ?? null} />
        </div>

        {/* Największa liczba transakcji 24h + Największe zmiany cen 24h */}
        <div className="double-column-group">
          <NajwiekszyWolumenSection data={data.results.najwieksza_ilosc_transakcji_dla_krypto ?? null} />
          <Zmiany24hSection data={data.results.najwieksze_zmiany_24h ?? null} />
        </div>

        {/* RSI, MACD i średnie kroczące + Wolumen obrotu */}
        <div className="double-column-group">
          <RSISection data={data.results.RSI_MACD_srednie_kroczace ?? null} />
          <WolumenSection data={data.results.wolumen_obrotu ?? null} />
        </div>

        {/* Głośność (social) */}
        <GlosnoscSection data={data.results.o_ktorej_krypto_jest_glosno ?? null} />
      </div>
    </div>
  );
};

export default App;

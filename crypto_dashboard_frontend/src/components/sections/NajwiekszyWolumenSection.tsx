/**
 * Sekcja „Największa ilość transakcji w ciągu 24h”.
 *
 * Źródło danych:
 * - `najwieksza_ilosc_transakcji_dla_krypto.json`
 *   (wolumen 24h na podstawie `quoteVolume` z Binance).
 *
 * Wyświetla:
 * - pary z największym wolumenem,
 * - wartość wolumenu 24h.
 */

import React from "react";

interface NajwiekszyWolumen {
  symbol: string;
  volume_24h: number;
}

/**
 * Dane wejściowe przekazywane z App.tsx.
 */
interface Props {
  data: {
    generated_at_human?: string;
    data: NajwiekszyWolumen[];
  } | null;
}

/**
 * Komponent prezentujący pary o najwyższym wolumenie transakcyjnym.
 */
export const NajwiekszyWolumenSection: React.FC<Props> = ({ data }) => {
  if (!data || !Array.isArray(data.data) || data.data.length === 0) {
    return (
      <section>
        <h2>💰 Największa ilość transakcji w ciągu 24h</h2>
        <p>Brak danych do wyświetlenia.</p>
      </section>
    );
  }

  // Usuwa "/USDC", "/USDT", ":USDC", ":USDT" itp.
  const cleanSymbol = (symbol: string) =>
    symbol.replace(/[/|:]USDT|[/|:]USDC/gi, "");

  return (
    <section
      style={{
        backgroundColor: "#fff",
        padding: "1rem",
        borderRadius: "1rem",
        boxShadow: "0 2px 6px rgba(0,0,0,0.1)",
      }}
    >
      <h2 style={{ fontSize: "1.2rem", marginBottom: "0.25rem" }}>
        💰 Największa ilość transakcji w ciągu 24h
      </h2>

      <p style={{ fontSize: "0.9rem", color: "#777", marginBottom: "1rem" }}>
        Skrypt analizuje 24-godzinny wolumen transakcyjny dla top kryptowalut z najwyższą kapitalizacją
        (proxy: <code>quoteVolume</code>).
      </p>

      <ul>
        {data.data.map((item, i) => (
          <li key={i}>
            {cleanSymbol(item.symbol)}: {item.volume_24h.toLocaleString()}
          </li>
        ))}
      </ul>

      {data.generated_at_human && (
        <p style={{ fontSize: "0.8rem", color: "#666", marginTop: "1rem" }}>
          Dane z: {data.generated_at_human}
        </p>
      )}
    </section>
  );
};

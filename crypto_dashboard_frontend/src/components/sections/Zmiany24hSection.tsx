/**
 * Sekcja „Największe zmiany cen 24h”.
 *
 * Źródło danych:
 * - `najwieksze_zmiany_24h.json` – analiza stabilnych wzrostów cen w ciągu 24h.
 *
 * Wyświetla:
 * - pary krypto z największym wzrostem,
 * - procentową zmianę ceny.
 */

import React from "react";

interface ZmianaCen {
  symbol: string;
  change_24h_pct: number;
}

/**
 * Dane wejściowe – sekcja zakłada, że dostaje listę zmian cen z backendu.
 */
interface Props {
  data: {
    generated_at_human?: string;
    data: ZmianaCen[];
  } | null;
}

/**
 * Komponent prezentujący największe (filtrowane) wzrosty cen w 24h.
 */
export const Zmiany24hSection: React.FC<Props> = ({ data }) => {
  if (!data || !Array.isArray(data.data) || data.data.length === 0) {
    return (
      <section>
        <h2>🚀 Największe zmiany cen 24h</h2>
        <p>Brak danych do wyświetlenia.</p>
      </section>
    );
  }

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
        🚀 Największe zmiany cen 24h
      </h2>

      <p style={{ fontSize: "0.9rem", color: "#777", marginBottom: "1rem" }}>
        Analiza największych stabilnych wzrostów w ciągu ostatnich 24 godzin na rynku spot Binance.
        <br />
        <strong>Zastosowanie:</strong> wykrywanie kryptowalut ze zdrowym i stabilnym trendem wzrostowym (bez „pomp”).
      </p>

      <ul>
        {data.data.map((item, i) => (
          <li key={i}>
            {item.symbol.replace("/USDT", "")}: {item.change_24h_pct.toFixed(2)}%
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

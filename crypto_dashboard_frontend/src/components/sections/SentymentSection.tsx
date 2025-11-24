/**
 * Sekcja „Sentyment rynkowy”.
 *
 * Źródło danych:
 * - `sentyment_rynkowy.json`
 *   (Fear & Greed Index z API Alternative.me + placeholder Altcoin Season Index).
 *
 * Wyświetla:
 * - wartość Fear & Greed Index + klasyfikację,
 * - emoji odzwierciedlające poziom sentymentu,
 * - legendę progów 0–100,
 * - datę wygenerowania danych.
 */

import React from "react";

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

/**
 * `data` może być `null`, jeśli backend nie zwróci tej części wyniku.
 */
interface Props {
  data: SentymentData | null;
}

// Funkcja do wyboru odpowiedniej ikonki nastroju
const getSentimentEmoji = (value: number | undefined): string => {
  if (value === undefined) return "😐";
  if (value <= 24) return "😱";
  if (value <= 49) return "😟";
  if (value <= 74) return "😈";
  return "🤑";
};

/**
 * Komponent pokazujący globalny sentyment rynku krypto.
 */
export const SentymentSection: React.FC<Props> = ({ data }) => {
  const fearGreed = data?.data?.fear_greed_index;
  const altcoinSeason = data?.data?.altcoin_season_index;
  const timestamp = data?.generated_at_human;

  const hasData = fearGreed || altcoinSeason;
  const sentimentEmoji = getSentimentEmoji(fearGreed?.value);

  if (!hasData) {
    return (
      <section>
        <h2>😐 Sentyment Rynkowy</h2>
        <p>Brak danych o sentymencie rynku.</p>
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
      <h2 style={{ fontSize: "1.2rem", marginBottom: "0.5rem" }}>
        {sentimentEmoji} Sentyment Rynkowy
      </h2>

      {fearGreed && (
        <p>
          <strong>Fear &amp; Greed Index:</strong> {fearGreed.value} (
          <em>{fearGreed.classification}</em>)
        </p>
      )}

      {/* Legenda klasyfikacji */}
      <div style={{ fontSize: "0.8rem", color: "#777", marginTop: "1rem" }}>
        <p style={{ marginTop: "0.5rem" }}>
          <strong>Classification:</strong>
        </p>
        <ul style={{ margin: 0, paddingLeft: "1.2rem" }}>
          <li>0–24 → Extreme Fear → Ekstremalny strach</li>
          <li>25–49 → Fear → Strach</li>
          <li>50–74 → Greed → Chciwość</li>
          <li>75–100 → Extreme Greed → Ekstremalna chciwość</li>
        </ul>
      </div>

      {timestamp && (
        <p style={{ fontSize: "0.8rem", color: "#666", marginTop: "1rem" }}>
          Dane z: {timestamp}
        </p>
      )}
    </section>
  );
};

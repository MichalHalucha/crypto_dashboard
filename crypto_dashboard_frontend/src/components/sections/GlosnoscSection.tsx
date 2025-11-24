/**
 * Sekcja „Głośność w social media”.
 *
 * Źródło danych:
 * - backendowa analiza hype'u: `o_ktorej_krypto_jest_glosno.json`
 *   (Google Trends + Google News + symulacja Twittera).
 *
 * Wyświetla:
 * - listę projektów ułożonych wg liczby tweetów (malejąco),
 * - łączny score (trend + news + tweety),
 * - datę wygenerowania danych.
 */

import React from "react";

interface GlosnoscEntry {
  name: string;
  score: number;
  tweets: number;
}

/**
 * Struktura danych przekazywana z rodzica (App.tsx).
 * `data` może być `null`, gdy backend nie zwróci tej części.
 */
interface Props {
  data: {
    generated_at_human?: string;
    data: GlosnoscEntry[];
  } | null;
}

/**
 * Komponent prezentujący ranking „głośności” kryptowalut w social media.
 */
export const GlosnoscSection: React.FC<Props> = ({ data }) => {
  if (!data || !Array.isArray(data.data) || data.data.length === 0) {
    return (
      <section>
        <h2>🔊 Popularność w social media</h2>
        <p>Brak danych.</p>
      </section>
    );
  }

  // Sortujemy wg liczby tweetów malejąco
  const sortedData = [...data.data].sort((a, b) => b.tweets - a.tweets);

  return (
    <section
      style={{
        backgroundColor: "#fff",
        padding: "1rem",
        borderRadius: "1rem",
        boxShadow: "0 2px 6px rgba(0,0,0,0.1)",
      }}
    >
      <h2 style={{ fontSize: "1.2rem", marginBottom: "0.25rem" }}>🔊 Popularność w social media</h2>

      {/* Opis sekcji */}
      <p style={{ fontSize: "0.9rem", color: "#777", marginBottom: "1rem", lineHeight: "1.5" }}>
        Analiza trendów popularności kryptowalut w Internecie na podstawie:
        <br />
        - <strong>Google Trends</strong> (zainteresowanie w ostatnich 24h),<br />
        - <strong>Google News</strong> (liczba newsów w kanałach RSS),<br />
        - <strong>Twittera</strong> (liczba wzmianek — symulacja).
        <br />
        <strong>Zastosowanie:</strong> Wykrywanie projektów, które aktualnie przyciągają uwagę społeczności online.
      </p>

      <ul style={{ fontSize: "0.95rem", paddingLeft: "1rem" }}>
        {sortedData.map((item, i) => (
          <li key={i} style={{ marginBottom: "0.4rem" }}>
            <strong>{item.name}</strong>: {item.score} (Tweetów: {item.tweets})
          </li>
        ))}
      </ul>

      {/* Data generowania */}
      {data.generated_at_human && (
        <p style={{ fontSize: "0.8rem", color: "#666", marginTop: "1rem" }}>
          Dane z: {data.generated_at_human}
        </p>
      )}
    </section>
  );
};

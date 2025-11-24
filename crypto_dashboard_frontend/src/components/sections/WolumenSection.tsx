/**
 * Sekcja „Wolumen obrotu”.
 *
 * Źródło danych:
 * - `wolumen_obrotu.json` – analiza wolumenu (ostatnia godzina vs średnia z 48h).
 *
 * Wyświetla:
 * - ostatni wolumen,
 * - średni wolumen,
 * - procentową zmianę,
 * - opis słowny (kategoria zmiany).
 */

import React from "react";

interface WolumenEntry {
  symbol: string;
  last_volume: number;
  avg_volume: number;
  volume_change_pct: number;
  description: string;
}

/**
 * Struktura danych przekazywana do komponentu.
 */
interface Props {
  data: {
    generated_at_human?: string;
    data: WolumenEntry[];
  } | null;
}

/**
 * Komponent prezentujący niestandardowe zmiany aktywności wolumenowej.
 */
export const WolumenSection: React.FC<Props> = ({ data }) => {
  if (!data || !Array.isArray(data.data) || data.data.length === 0) {
    return (
      <section>
        <h2>📉 Wolumen obrotu</h2>
        <p>Brak danych.</p>
      </section>
    );
  }

  const sortedData = [...data.data].sort(
    (a, b) => b.volume_change_pct - a.volume_change_pct
  );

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
        📉 Wolumen obrotu
      </h2>

      {/* Opis sekcji */}
      <p style={{ fontSize: "0.9rem", color: "#777", marginBottom: "1rem", lineHeight: "1.5" }}>
        <strong>Wolumen obrotu</strong> (ang. <em>trading volume</em>) to liczba jednostek aktywa (np. kryptowaluty),
        które zostały kupione i sprzedane w danym okresie — np. w ciągu 1 godziny lub 1 dnia.
        <br />
        Jest to miara łącznej aktywności handlowej — <strong>nie wskazuje kierunku</strong> (kupno/sprzedaż), a jedynie skalę zainteresowania.
        <br />
        W tej analizie porównywany jest <strong>wolumen z ostatniej godziny</strong> z <strong>48-godzinną średnią</strong>, co pozwala wykrywać
        niestandardowe zmiany aktywności na rynku — np. gwałtowny wzrost lub spadek zainteresowania daną kryptowalutą.
      </p>

      {/* Dane */}
      {sortedData.map((entry, i) => (
        <div
          key={i}
          style={{
            marginBottom: "1rem",
            borderBottom: "1px solid #eee",
            paddingBottom: "0.5rem",
            fontSize: "0.95rem",
          }}
        >
          <strong>{entry.symbol}</strong>
          <br />
          Ostatni wolumen:{" "}
          <strong>{entry.last_volume.toLocaleString()}</strong>
          <br />
          Średni wolumen (48h): {entry.avg_volume.toLocaleString()}
          <br />
          Zmiana: {entry.volume_change_pct > 0 ? "+" : ""}
          {entry.volume_change_pct.toFixed(2)}%
          <br />
          {entry.description}
        </div>
      ))}

      {/* Źródło danych */}
      {data.generated_at_human && (
        <p style={{ fontSize: "0.8rem", color: "#666", marginTop: "1rem" }}>
          Dane z: {data.generated_at_human}
        </p>
      )}
    </section>
  );
};

/**
 * Sekcja „Trendy i decyzje”.
 *
 * Źródło danych:
 * - `krypto.json` – analiza SMA(5) i SMA(20) dla kilku największych kryptowalut.
 *
 * Wyświetla:
 * - symbol,
 * - trend (uptrend/downtrend),
 * - decyzję (invest/hold),
 * - ostatnie wartości SMA-5 i SMA-20.
 */

import React from "react";

interface KryptoEntry {
  symbol: string;
  trend: string;
  decision: string;
  sma_5?: number[];
  sma_20?: number[];
}

/**
 * Dane wejściowe przekazywane z poziomu App.tsx.
 */
interface Props {
  data: {
    generated_at_human?: string;
    data: KryptoEntry[];
  } | null;
}

/**
 * Komponent prezentujący podstawowe sygnały trendu na podstawie SMA.
 */
export const KryptoTrendSection: React.FC<Props> = ({ data }) => {
  if (!data || !Array.isArray(data.data) || data.data.length === 0) {
    return (
      <section>
        <h2>🧠 Trendy i decyzje</h2>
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
      <h2 style={{ fontSize: "1.2rem", marginBottom: "0.25rem" }}>🧠 Trendy i decyzje</h2>

      <p style={{ fontSize: "0.9rem", color: "#777", marginBottom: "1rem", lineHeight: "1.5" }}>
        Sekcja pokazuje aktualne <strong>trendy</strong> i sugerowane <strong>decyzje inwestycyjne</strong> dla wybranych kryptowalut.
        <br />
        <strong>SMA-5</strong> i <strong>SMA-20</strong> to średnie kroczące z odpowiednio 5 i 20 ostatnich dni — często wykorzystywane do
        wychwytywania sygnałów zmiany kierunku.
        <br />
        Gdy <strong>SMA-5 &gt; SMA-20</strong>, może to sugerować rozpoczęcie trendu wzrostowego. W odwrotnej sytuacji — spadkowego.
      </p>

      {data.data.map((entry, i) => (
        <div
          key={i}
          style={{
            paddingBottom: "0.5rem",
            borderBottom: "1px solid #eee",
            marginBottom: "0.5rem",
          }}
        >
          <strong style={{ fontSize: "1rem" }}>{entry.symbol}</strong>
          <br />
          📊 Trend: <strong>{entry.trend}</strong>, ✅ Decyzja: <strong>{entry.decision}</strong>
          <br />
          SMA-5: {entry.sma_5?.at(-1)?.toFixed(2) ?? "brak"} | SMA-20:{" "}
          {entry.sma_20?.at(-1)?.toFixed(2) ?? "brak"}
        </div>
      ))}

      {data.generated_at_human && (
        <p style={{ fontSize: "0.8rem", color: "#666", marginTop: "1rem" }}>
          Dane z: {data.generated_at_human}
        </p>
      )}
    </section>
  );
};

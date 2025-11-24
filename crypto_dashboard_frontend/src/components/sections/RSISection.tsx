/**
 * Sekcja „RSI, MACD i średnie kroczące”.
 *
 * Źródło danych:
 * - `RSI_MACD_srednie_kroczace.json` – analiza techniczna wybranych kryptowalut.
 *
 * Wyświetla:
 * - RSI, MACD, SMA-5, SMA-20, ADX,
 * - interpretacje (buy/sell/neutral, strong/weak),
 * - scoring 0–4 w postaci gwiazdek.
 */

import React from "react";
import "./SectionStyles.css";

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
  score?: number; // scoring 0–4; opcjonalny
}

/**
 * `data.data.complete` – pełne analizy,
 * `data.data.failed_analysis` – przypadki, gdzie nie udało się policzyć wskaźników.
 */
interface Props {
  data: {
    generated_at_human?: string;
    data: {
      complete: RSIEntry[];
      failed_analysis: any[];
    };
  } | null;
}

/**
 * Komponent prezentujący wskaźniki techniczne dla wielu kryptowalut.
 */
export const RSISection: React.FC<Props> = ({ data }) => {
  if (!data || !data.data || !Array.isArray(data.data.complete) || data.data.complete.length === 0) {
    return (
      <section>
        <h2>📊 RSI, MACD i średnie kroczące</h2>
        <p>Brak danych.</p>
      </section>
    );
  }

  const sortedData = [...data.data.complete].sort((a, b) =>
    a.symbol.localeCompare(b.symbol)
  );

  const getLabelClass = (value: string) => {
    switch (value.toLowerCase()) {
      case "buy":
        return "label label-buy";
      case "sell":
        return "label label-sell";
      case "strong":
        return "label label-strong";
      case "weak":
        return "label label-weak";
      case "neutral":
        return "label label-neutral";
      default:
        return "label";
    }
  };

  const renderScore = (score?: number) => {
    if (score === undefined || score < 0 || score > 4) return null;
    const stars = Array.from({ length: 4 }, (_, i) => (
      <span
        key={i}
        className={`star ${i < score ? "filled" : "empty"}`}
        title={`Scoring: ${score}/4`}
      >
        ★
      </span>
    ));
    return <div className="score">{stars}</div>;
  };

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
        📊 RSI, MACD i średnie kroczące
      </h2>

      {/* Opis sekcji */}
      <p style={{ fontSize: "0.9rem", color: "#777", marginBottom: "1rem", lineHeight: "1.5" }}>
        Analiza techniczna wybranych kryptowalut oparta na wskaźnikach:{" "}
        <strong>RSI</strong>, <strong>MACD</strong>, <strong>SMA</strong> oraz{" "}
        <strong>ADX</strong>.
        <br />
        Wskaźniki są interpretowane następująco:
        <br />
        <strong>RSI:</strong> <em>buy</em> (&lt;30), <em>sell</em> (&gt;70),{" "}
        <em>neutral</em> (30–70).
        <br />
        <strong>MACD:</strong> decyzja oparta na przecięciu MACD z sygnałem.
        <br />
        <strong>SMA:</strong> trend wzrostowy, gdy SMA-5 &gt; SMA-20.
        <br />
        <strong>ADX:</strong> <em>weak</em> (&lt;20), <em>neutral</em> (20–40),{" "}
        <em>strong</em> (&gt;40).
        <br />
        <strong>Scoring:</strong> liczba spełnionych sygnałów (0–4), prezentowana
        w postaci gwiazdek.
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
          {renderScore(entry.score)}
          <br />
          RSI: {entry.rsi}{" "}
          <span className={getLabelClass(entry.rsi_signal)}>
            {entry.rsi_signal}
          </span>
          <br />
          MACD: {entry.macd} / {entry.macd_signal}{" "}
          <span className={getLabelClass(entry.macd_decision)}>
            {entry.macd_decision}
          </span>
          <br />
          SMA: {entry.sma_5} / {entry.sma_20}{" "}
          <span className={getLabelClass(entry.sma_decision)}>
            {entry.sma_decision}
          </span>
          <br />
          ADX: {entry.adx}{" "}
          <span className={getLabelClass(entry.adx_strength)}>
            {entry.adx_strength}
          </span>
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

/**
 * Punkt wejścia aplikacji frontendowej.
 *
 * - importuje globalne style (`index.css`),
 * - montuje komponent główny `<App />` do elementu o id="root" w `index.html`,
 * - owija całość w `React.StrictMode` (dodatkowe ostrzeżenia w dev).
 */

import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';

ReactDOM.createRoot(document.getElementById('root') as HTMLElement).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);

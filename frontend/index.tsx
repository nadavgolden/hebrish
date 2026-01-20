
import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';

const rootElement = document.getElementById('root');
if (!rootElement) {
  throw new Error("Could not find root element to mount to");
}

const stored = localStorage.getItem('hebrish-dark-mode');
const isDark = stored !== null ? stored === 'true' : true;
if (isDark) {
  document.documentElement.classList.add('dark');
}

const root = ReactDOM.createRoot(rootElement);
root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);

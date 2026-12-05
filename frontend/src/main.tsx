import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './app/App';
import './app/styles.css';
import './design/tokens.css';
import './design/typography.css';
import './components/components.css';

const root = document.getElementById('root');
if (!root) throw new Error('CHIETA Data Lab requires an application root.');

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

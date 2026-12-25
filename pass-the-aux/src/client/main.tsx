import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import './styles.css';

// An invite link is a plain web address, so texts can show a preview of it. From here on the app uses its own.
const invite = /^\/r\/([A-Za-z]{4})\/?$/.exec(location.pathname);
if (invite) history.replaceState(null, '', `/#/room/${invite[1].toUpperCase()}`);

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

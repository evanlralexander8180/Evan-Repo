import { useCallback, useEffect, useState } from 'react';
import type { User } from '../shared/types';
import { Battle } from './Battle';
import { Lobby, Ranks } from './Lobby';
import { api, refreshSocket, socket } from './net';
import { SoloPage } from './Solo';

type Route = { name: 'lobby' } | { name: 'ranks' } | { name: 'solo' } | { name: 'room'; code: string };

function readRoute(): Route {
  const m = /^#\/room\/([A-Za-z]{4})$/.exec(location.hash);
  if (m) return { name: 'room', code: m[1].toUpperCase() };
  if (location.hash === '#/solo') return { name: 'solo' };
  return location.hash === '#/ranks' ? { name: 'ranks' } : { name: 'lobby' };
}

export function App() {
  const [route, setRoute] = useState<Route>(readRoute);
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const loadMe = useCallback(async () => {
    const me = await api<{ user: User | null }>('/api/me').catch(() => ({ user: null }));
    setUser(me.user);
    setReady(true);
  }, []);

  useEffect(() => {
    loadMe();
    const onHash = () => setRoute(readRoute());
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, [loadMe]);

  useEffect(() => {
    const oops = (msg: string) => setToast(msg);
    socket.on('oops', oops);
    return () => void socket.off('oops', oops);
  }, []);

  useEffect(() => {
    if (!toast) return;
    const id = setTimeout(() => setToast(null), 3500);
    return () => clearTimeout(id);
  }, [toast]);

  async function logout() {
    await api('/api/logout', {});
    setUser(null);
    refreshSocket();
  }

  return (
    <div className="app">
      <header className="top">
        <a className="logo" href="#/" aria-label="Pass the Aux home">
          <svg viewBox="0 0 44 24" aria-hidden="true">
            <path d="M2 12h9" /><rect x="11" y="7" width="9" height="10" rx="2" /><path d="M20 12h5M25 9v6M28 9v6M31 12c6 0 4-9 11-9" />
          </svg>
          <span>Pass the Aux</span>
        </a>
        <nav>
          <a href="#/" className={route.name === 'lobby' ? 'on' : ''}>Battles</a>
          <a href="#/solo" className={route.name === 'solo' ? 'on' : ''}>Solo</a>
          <a href="#/ranks" className={route.name === 'ranks' ? 'on' : ''}>Ranks</a>
        </nav>
        <div className="who">
          {user ? (
            <>
              <span className="me" data-testid="me">
                <b>{user.username}</b> <i>{user.rating}</i>
              </span>
              <button className="ghost" onClick={logout}>Log out</button>
            </>
          ) : (
            ready && <button className="primary small" onClick={() => setAuthOpen(true)}>Log in</button>
          )}
        </div>
      </header>

      <main>
        {route.name === 'lobby' && <Lobby user={user} needLogin={() => setAuthOpen(true)} />}
        {route.name === 'solo' && ready && (
          <SoloPage key={user?.id ?? 0} user={user} needLogin={() => setAuthOpen(true)} />
        )}
        {route.name === 'ranks' && <Ranks me={user} />}
        {route.name === 'room' && ready && (
          <Battle key={route.code} code={route.code} user={user} needLogin={() => setAuthOpen(true)} onResult={loadMe} />
        )}
      </main>

      {authOpen && (
        <Auth
          close={() => setAuthOpen(false)}
          done={(u) => {
            setUser(u);
            setAuthOpen(false);
            refreshSocket();
          }}
        />
      )}
      {toast && <div className="toast" role="alert">{toast}</div>}
    </div>
  );
}

function Auth({ close, done }: { close: () => void; done: (u: User) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const { user } = await api<{ user: User }>(`/api/${mode}`, { username, password });
      done(user);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="scrim" onClick={close}>
      <form className="modal" onSubmit={submit} onClick={(e) => e.stopPropagation()}>
        <h2>{mode === 'login' ? 'Welcome back' : 'Grab your name'}</h2>
        <label>
          Username
          <input autoFocus value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" maxLength={16} />
        </label>
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
          />
        </label>
        {error && <p className="error">{error}</p>}
        <button className="primary" disabled={busy}>{mode === 'login' ? 'Log in' : 'Create account'}</button>
        <button type="button" className="link" onClick={() => setMode(mode === 'login' ? 'register' : 'login')}>
          {mode === 'login' ? 'New here? Create an account' : 'Have an account? Log in'}
        </button>
      </form>
    </div>
  );
}

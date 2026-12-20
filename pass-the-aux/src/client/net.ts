import { io } from 'socket.io-client';

export const socket = io({ transports: ['websocket', 'polling'] });

/** Reconnect so the server re-reads the session cookie after login or logout. */
export function refreshSocket(): void {
  socket.disconnect().connect();
}

export async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error ?? 'Something went wrong. Try again.');
  return data as T;
}

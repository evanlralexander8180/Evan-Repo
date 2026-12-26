import { RULES } from '../shared/rules';
import type { LobbyRoom } from '../shared/types';

const escape = (s: string): string =>
  s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!);

/** What a link to the game says in a text message or a group chat. */
export function preview(room?: LobbyRoom): { title: string; about: string } {
  const plain = { title: 'Play Cousins', about: 'One song leads to the next. Connect yours to the last one played.' };
  if (!room) return plain;
  const names = room.sides.flatMap((s) => s.players.map((p) => p.name));
  if (room.status === 'playing') {
    return { title: `${room.sides[0].name} vs ${room.sides[1].name}, live now`, about: room.teams && names.length < RULES.teamMax * 2 ? 'Come jump on a team on Play Cousins.' : 'Come watch the battle on Play Cousins.' };
  }
  if (!names.length || room.status === 'finished') return plain;
  return {
    title: room.teams ? `${names[0]} wants you on a team` : `${names[0]} wants a battle`,
    about: `Room ${room.code} on Play Cousins. Connect your song to the last one. ${RULES.turnSeconds} seconds a turn.`,
  };
}

/** The app's one page, with link preview tags for the room it points to. */
export function page(html: string, origin: string, room?: LobbyRoom): string {
  const { title, about } = preview(room);
  const tags = [
    `<meta name="description" content="${escape(about)}" />`,
    '<meta property="og:type" content="website" />',
    '<meta property="og:site_name" content="Play Cousins" />',
    `<meta property="og:title" content="${escape(title)}" />`,
    `<meta property="og:description" content="${escape(about)}" />`,
    `<meta property="og:image" content="${escape(origin)}/og.png" />`,
    '<meta property="og:image:width" content="1200" />',
    '<meta property="og:image:height" content="630" />',
    '<meta name="twitter:card" content="summary_large_image" />',
  ].join('\n    ');
  return html.replace('<!-- link preview -->', () => tags);
}

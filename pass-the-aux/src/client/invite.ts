/** Send a link to a room. Uses the phone's share sheet, or copies the link where there isn't one. Returns what to tell the player. */
export async function invite(code: string, teams: boolean): Promise<string> {
  const url = `${location.origin}/r/${code}`;
  const text = teams ? 'Get on my team. One song leads to the next.' : 'Battle me. One song leads to the next.';
  if (navigator.share && matchMedia('(pointer: coarse)').matches) {
    try {
      await navigator.share({ text, url });
      return '';
    } catch (err) {
      if ((err as Error).name === 'AbortError') return ''; // they closed the sheet
    }
  }
  try {
    await navigator.clipboard.writeText(url);
    return 'Link copied. Paste it to your friend.';
  } catch {
    return `Send them this: ${url}`;
  }
}

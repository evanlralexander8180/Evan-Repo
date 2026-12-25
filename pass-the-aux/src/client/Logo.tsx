import { MARK, WORD, WORD_BOX } from './mark';

export function Logo() {
  return (
    <span className="brand">
      <svg className="mark" viewBox="18 26 170 148" aria-hidden="true" dangerouslySetInnerHTML={{ __html: MARK }} />
      <svg className="word" viewBox={WORD_BOX} role="img" aria-label="Play Cousins"><path d={WORD} /></svg>
    </span>
  );
}

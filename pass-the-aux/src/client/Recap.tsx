import { useEffect, useRef, useState } from 'react';
import { canFilm, film } from './film';
import { drawRecap, toBlob, type Recap } from './share';

/** Preview of the recap, with the phone's share sheet where there is one. */
export function RecapButton({ recap }: { recap: Recap }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button className="ghost" data-testid="recap" onClick={() => setOpen(true)}>Share recap</button>
      {open && <RecapSheet recap={recap} close={() => setOpen(false)} />}
    </>
  );
}

interface Made { url: string; file: File }

function RecapSheet({ recap, close }: { recap: Recap; close: () => void }) {
  const [image, setImage] = useState<Made | null>(null);
  const [video, setVideo] = useState<Made | null>(null);
  const [filming, setFilming] = useState<number | null>(null);
  const [note, setNote] = useState('');
  const canvas = useRef<HTMLCanvasElement>(null);
  const stop = useRef(new AbortController());
  const urls = useRef<string[]>([]);
  const make = (file: File): Made => {
    const url = URL.createObjectURL(file);
    urls.current.push(url);
    return { url, file };
  };

  useEffect(() => {
    let stale = false;
    stop.current = new AbortController();
    toBlob(drawRecap(recap)).then(
      (blob) => !stale && setImage(make(new File([blob], 'play-cousins.png', { type: 'image/png' }))),
      () => setNote("Couldn't draw the picture on this browser."),
    );
    return () => {
      stale = true;
      stop.current.abort();
      urls.current.forEach((u) => URL.revokeObjectURL(u));
      urls.current = [];
    };
    // The match is over when this opens, so the recap can't change underneath it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function record() {
    const { signal } = stop.current;
    setNote('');
    setFilming(0);
    try {
      const file = await film(recap, canvas.current!, setFilming, signal);
      if (!signal.aborted) setVideo(make(file));
    } catch (err) {
      if (signal.aborted) return;
      setNote((err as Error).message === 'hidden' ? 'Keep this page open while the video records. Try again.' : "This browser couldn't make the video. The picture still works.");
    }
    setFilming(null);
  }

  const busy = filming !== null;
  const ready = video ?? image;
  const what = video ? 'video' : 'picture';
  const canShare = !!ready && !!navigator.canShare?.({ files: [ready.file] });
  const text = `${recap.caption}\n${location.origin}`;

  return (
    <div className="scrim" onClick={busy ? undefined : close}>
      <div className="modal recap" onClick={(e) => e.stopPropagation()}>
        <canvas ref={canvas} hidden={!busy} aria-label="The video, recording" />
        {!busy && video && <video src={video.url} autoPlay loop muted playsInline controls data-testid="video" />}
        {!busy && !video && image && <img src={image.url} alt={`Recap: ${recap.headline}`} />}
        {busy ? (
          <div className="filming">
            <progress value={filming} max={1} aria-label="Recording" />
            <p className="hint">Recording your chain. Keep this open.</p>
          </div>
        ) : (
          <div className="recap-actions">
            {canShare && (
              <button
                className="primary"
                onClick={() =>
                  navigator.share({ files: [ready.file], text }).catch((err: Error) => {
                    if (err.name !== 'AbortError') setNote(`Sharing failed. Save the ${what} instead.`);
                  })
                }
              >
                Share {what}
              </button>
            )}
            {!video && canFilm() && recap.feed.length > 1 && (
              <button className={canShare ? 'ghost' : 'primary'} onClick={record} data-testid="film">Make a video</button>
            )}
            {ready && <a className="ghost btnlink" href={ready.url} download={ready.file.name}>Save {what}</a>}
            <button
              className="ghost"
              onClick={() =>
                navigator.clipboard.writeText(text).then(
                  () => setNote('Caption copied.'),
                  () => setNote("Couldn't copy on this browser."),
                )
              }
            >
              Copy caption
            </button>
            <button className="link" onClick={close}>Close</button>
          </div>
        )}
        {note && <p className="hint" role="status">{note}</p>}
      </div>
    </div>
  );
}

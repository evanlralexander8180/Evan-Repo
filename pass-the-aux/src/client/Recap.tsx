import { useEffect, useState } from 'react';
import { drawRecap, toBlob, type Recap } from './share';

/** Preview of the recap picture, with the phone's share sheet where there is one. */
export function RecapButton({ recap }: { recap: Recap }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button className="ghost" data-testid="recap" onClick={() => setOpen(true)}>Share recap</button>
      {open && <RecapSheet recap={recap} close={() => setOpen(false)} />}
    </>
  );
}

function RecapSheet({ recap, close }: { recap: Recap; close: () => void }) {
  const [image, setImage] = useState<{ url: string; file: File } | null>(null);
  const [note, setNote] = useState('');

  useEffect(() => {
    let url = '';
    let stale = false;
    toBlob(drawRecap(recap)).then(
      (blob) => {
        if (stale) return;
        url = URL.createObjectURL(blob);
        setImage({ url, file: new File([blob], 'pass-the-aux.png', { type: 'image/png' }) });
      },
      () => setNote("Couldn't draw the picture on this browser."),
    );
    return () => {
      stale = true;
      if (url) URL.revokeObjectURL(url);
    };
    // The match is over when this opens, so the recap can't change underneath it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const canShare = !!image && !!navigator.canShare?.({ files: [image.file] });
  const text = `${recap.caption}\n${location.origin}`;

  return (
    <div className="scrim" onClick={close}>
      <div className="modal recap" onClick={(e) => e.stopPropagation()}>
        {image && <img src={image.url} alt={`Recap: ${recap.headline}`} />}
        <div className="recap-actions">
          {canShare && (
            <button
              className="primary"
              onClick={() =>
                navigator.share({ files: [image.file], text }).catch((err: Error) => {
                  if (err.name !== 'AbortError') setNote('Sharing failed. Save the picture instead.');
                })
              }
            >
              Share
            </button>
          )}
          {image && (
            <a className={canShare ? 'ghost btnlink' : 'primary btn'} href={image.url} download="pass-the-aux.png">
              Save picture
            </a>
          )}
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
        {note && <p className="hint" role="status">{note}</p>}
      </div>
    </div>
  );
}

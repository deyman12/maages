import { useState } from "react";
import {
  FiChevronLeft, FiChevronRight, FiDownload, FiMonitor,
} from "react-icons/fi";
import type { Engine, ImageRef, Post } from "../../types/types";

interface ViewProps {
  post: Post;
  engine: Engine;
  onOpen: (index: number) => void;
}

const shortId = (id: string) => (id.length > 14 ? id.slice(0, 12) + "…" : id);
const dimsOf = (im: ImageRef) => (im.width && im.height ? `${im.width}×${im.height}` : null);

/* ---------- Carousel: one image at a time inside a framed viewport ---------- */
export function CarouselView({ post, engine, onOpen }: ViewProps) {
  const [i, setI] = useState(0);
  const n = post.images.length;
  const im = post.images[i];
  const shift = (d: number) => setI((v) => (v + d + n) % n);
  const href = engine.downloadHref(post, im);

  return (
    <div className="space-y-2">
      <div className="relative">
        <div className="neu-inset p-2.5 overflow-hidden">
          <img src={im.uri} alt={`image ${im.index}`} loading="lazy" referrerPolicy="no-referrer"
            onClick={() => onOpen(i)}
            className="mx-auto h-64 sm:h-80 w-auto max-w-full object-contain rounded-xl cursor-zoom-in" />
        </div>
        {n > 1 && (
          <>
            <button onClick={() => shift(-1)} aria-label="Previous image"
              className="neu-btn absolute left-1 top-1/2 mt-[-16px] w-8 h-8 grid place-items-center z-10">
              <FiChevronLeft className="w-4 h-4" />
            </button>
            <button onClick={() => shift(1)} aria-label="Next image"
              className="neu-btn absolute right-1 top-1/2 mt-[-16px] w-8 h-8 grid place-items-center z-10">
              <FiChevronRight className="w-4 h-4" />
            </button>
          </>
        )}
        <span className="absolute top-4 right-4 neu-inset-sm px-2 py-0.5 text-[10px] tabular-nums z-10">
          {i + 1} / {n}
        </span>
        {href && (
          <a href={href} download target="_blank" rel="noreferrer"
            aria-label={`Download image ${im.index}`}
            className="neu-btn absolute top-3 left-4 w-7 h-7 grid place-items-center text-accent z-10">
            <FiDownload className="w-3.5 h-3.5" />
          </a>
        )}
      </div>
      {n > 1 && (
        <div className="flex gap-1.5 justify-center flex-wrap" role="tablist" aria-label="Image selector">
          {post.images.map((img, j) => (
            <button key={img.index} onClick={() => setI(j)} aria-label={`Show image ${img.index}`}
              aria-selected={j === i}
              className={`w-1.5 h-1.5 rounded-full transition ${
                j === i ? "bg-[color:var(--accent)]" : "bg-[color:var(--muted)] opacity-40"}`} />
          ))}
        </div>
      )}
    </div>
  );
}

/* ---------- List: vertical playlist rows with metadata ---------- */
export function ListView({ post, engine, onOpen }: ViewProps) {
  return (
    <div className="grid gap-2 max-h-80 overflow-y-auto no-scrollbar pr-1">
      {post.images.map((im, j) => {
        const href = engine.downloadHref(post, im);
        const dims = dimsOf(im);
        return (
          <div key={im.index} onClick={() => onOpen(j)}
            className="neu-inset-sm flex items-center gap-3 p-2 cursor-zoom-in hover:outline hover:outline-1 hover:-outline-offset-1 hover:outline-[color:var(--accent)]">
            <img src={im.uri} alt="" loading="lazy" referrerPolicy="no-referrer"
              className="w-12 h-14 object-cover rounded-lg shrink-0" />
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold truncate">Image {im.index} · {shortId(im.id)}</p>
              {dims && (
                <p className="text-[10px] text-muted flex gap-3 mt-1">
                  <span className="flex items-center gap-1">
                    <FiMonitor className="w-3 h-3" /> {dims}
                  </span>
                </p>
              )}
            </div>
            <span className="text-[10px] text-muted tabular-nums shrink-0">
              {String(im.index).padStart(2, "0")}
            </span>
            {href && (
              <a href={href} download target="_blank" rel="noreferrer"
                onClick={(e) => e.stopPropagation()}
                aria-label={`Download image ${im.index}`}
                className="neu-btn w-7 h-7 grid place-items-center text-accent shrink-0">
                <FiDownload className="w-3.5 h-3.5" />
              </a>
            )}
          </div>
        );
      })}
    </div>
  );
}

/* ---------- Compact: one slim row per image ---------- */
export function CompactView({ post, engine, onOpen }: ViewProps) {
  return (
    <div className="grid gap-1.5 max-h-80 overflow-y-auto no-scrollbar pr-1">
      {post.images.map((im, j) => {
        const href = engine.downloadHref(post, im);
        const dims = dimsOf(im);
        return (
          <div key={im.index} onClick={() => onOpen(j)}
            className="neu-inset-sm grid grid-cols-[26px_22px_minmax(0,1fr)_auto] items-center gap-2.5 px-2 py-1 cursor-zoom-in hover:outline hover:outline-1 hover:-outline-offset-1 hover:outline-[color:var(--accent)]">
            <img src={im.uri} alt="" loading="lazy" referrerPolicy="no-referrer"
              className="w-[26px] h-[32px] object-cover rounded-md" />
            <span className="text-[10px] text-muted text-right tabular-nums">
              {String(im.index).padStart(2, "0")}
            </span>
            <span className="text-[11px] truncate tabular-nums">
              {shortId(im.id)}
              {dims && <span className="text-muted"> · {dims}</span>}
            </span>
            {href ? (
              <a href={href} download target="_blank" rel="noreferrer"
                onClick={(e) => e.stopPropagation()}
                aria-label={`Download image ${im.index}`}
                className="text-muted hover:text-accent p-1 shrink-0">
                <FiDownload className="w-3.5 h-3.5" />
              </a>
            ) : <span />}
          </div>
        );
      })}
    </div>
  );
}

import { useEffect, useState } from "react";
import { FiX, FiChevronLeft, FiChevronRight, FiDownload } from "react-icons/fi";
import type { Engine, Post } from "../../types/types";

interface Props {
  post: Post;
  engine: Engine;
  index: number;
  onClose: () => void;
}

export default function Lightbox({ post, engine, index, onClose }: Props) {
  const [i, setI] = useState(index);
  const n = post.images.length;
  const shift = (d: number) => setI((v) => (v + d + n) % n);

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowLeft") setI((v) => (v - 1 + n) % n);
      if (e.key === "ArrowRight") setI((v) => (v + 1) % n);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [n, onClose]);

  const im = post.images[i];
  const href = engine.downloadHref(post, im);
  const dims = im.width && im.height ? `${im.width}×${im.height}` : null;

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-4"
      onClick={onClose} role="dialog" aria-modal="true" aria-label={`Image ${im.index} of ${n}`}>
      <div className="neu w-full max-w-3xl p-4 space-y-3" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-3 text-xs min-w-0">
          <b className="truncate">@{post.author}</b>
          <span className="text-muted tabular-nums shrink-0">
            image {i + 1}/{n}{dims ? ` · ${dims}` : ""}
          </span>
          <button className="neu-btn w-8 h-8 grid place-items-center ml-auto shrink-0"
            onClick={onClose} aria-label="Close viewer">
            <FiX className="w-4 h-4" />
          </button>
        </div>
        <img src={im.uri} alt={`image ${im.index}`} referrerPolicy="no-referrer"
          className="w-full max-h-[65vh] object-contain rounded-xl bg-[color:var(--bg)] mx-auto" />
        <div className="flex items-center gap-2">
          <button className="neu-btn px-3 py-1.5 text-xs flex items-center gap-1"
            onClick={() => shift(-1)} aria-label="Previous image">
            <FiChevronLeft className="w-3.5 h-3.5" /> prev
          </button>
          <button className="neu-btn px-3 py-1.5 text-xs flex items-center gap-1"
            onClick={() => shift(1)} aria-label="Next image">
            next <FiChevronRight className="w-3.5 h-3.5" />
          </button>
          {href && (
            <a href={href} download target="_blank" rel="noreferrer"
              className="neu-btn ml-auto px-3 py-1.5 text-xs text-accent font-semibold flex items-center gap-1.5">
              <FiDownload className="w-3.5 h-3.5" /> download
            </a>
          )}
        </div>
      </div>
    </div>
  );
}

import { useState } from "react";
import {
  FiHeart, FiMessageCircle, FiShare2, FiDownload, FiPackage, FiAlertCircle,
} from "react-icons/fi";
import { SiFacebook, SiThreads, SiInstagram, SiPinterest } from "react-icons/si";
import type { IconType } from "react-icons";
import type { Engine, Post, ViewStyle } from "../../types/types";
import { CarouselView, ListView, CompactView } from "./ResultViews";
import Lightbox from "./Lightbox";

const PLATFORM_ICON: Record<string, IconType> = {
  facebook: SiFacebook, threads: SiThreads, instagram: SiInstagram,
  pinterest: SiPinterest,
};

function fmt(n: number | null | undefined): string | null {
  if (n == null) return null;
  if (n >= 1000000) return (n / 1000000).toFixed(1) + "M";
  if (n >= 1000) return (n / 1000).toFixed(1) + "k";
  return String(n);
}

interface Props {
  post: Post;
  engine: Engine;
  onZipOne: (urls: string[]) => void;
  busy: boolean;
  view: ViewStyle;
}

export default function PostCard({ post, engine, onZipOne, busy, view }: Props) {
  const [lb, setLb] = useState<number | null>(null);
  const Icon = PLATFORM_ICON[post.platform] || FiAlertCircle;

  if (post.error) {
    return (
      <div className="neu p-5 flex gap-3 items-start text-sm">
        <FiAlertCircle className="text-rose-400 w-5 h-5 shrink-0 mt-0.5" />
        <div className="min-w-0">
          <p className="font-semibold">Could not parse post</p>
          <p className="text-muted break-all">{post.sourceUrl}</p>
          <p className="text-rose-400 mt-1">{post.error}</p>
        </div>
      </div>
    );
  }

  const stats = [
    [FiHeart, fmt(post.likes), "likes"] as const,
    [FiMessageCircle, fmt(post.comments), "comments"] as const,
    [FiShare2, fmt(post.shares), "shares"] as const,
  ].filter(([, v]) => v !== null);

  return (
    <div className="neu p-4 sm:p-5 space-y-3.5">
      <div className="flex items-center gap-3">
        {post.avatarUrl
          ? <img src={post.avatarUrl} alt="" className="w-10 h-10 rounded-full object-cover shrink-0"
                 onError={(e) => { (e.target as HTMLImageElement).style.display = "none"; }} />
          : <div className="w-10 h-10 rounded-full neu-inset-sm grid place-items-center shrink-0"><Icon className="w-5 h-5 text-accent" /></div>}
        <div className="min-w-0 flex-1">
          <p className="font-bold text-sm truncate">@{post.author}</p>
          <p className="text-xs text-muted flex items-center gap-1.5">
            <Icon className="w-3 h-3" /> {post.platform} · {post.postId}
          </p>
        </div>
        <span className="neu-inset-sm px-2 py-1 text-[11px] text-muted shrink-0">
          {post.images.length} img
        </span>
        <button className="neu-btn w-9 h-9 grid place-items-center text-accent shrink-0"
          disabled={busy} onClick={() => onZipOne([post.sourceUrl])}
          title="Download this post as ZIP" aria-label="ZIP this post">
          <FiPackage className="w-4 h-4" />
        </button>
      </div>

      {stats.length > 0 && (
        <div className="flex gap-4 text-xs text-muted">
          {stats.map(([S, value, label], i) => (
            <span key={i} className="flex items-center gap-1.5">
              <S className="w-3.5 h-3.5" /> {value} <span className="opacity-70">{label}</span>
            </span>
          ))}
        </div>
      )}

      {post.caption && (
        <p className="neu-inset-sm text-xs p-3 whitespace-pre-wrap break-words">
          {post.caption}
        </p>
      )}

      {post.warning && (
        <p className="text-xs text-amber-500 flex gap-2 items-start">
          <FiAlertCircle className="shrink-0 mt-0.5" /> {post.warning}
        </p>
      )}

      {post.images.length > 0 && (
        view === "grid" ? (
          <div className="grid grid-cols-3 sm:grid-cols-4 gap-2">
            {post.images.map((img) => {
              const href = engine.downloadHref(post, img);
              return (
                <div key={img.index} className="relative group">
                  <img src={img.uri} alt={`image ${img.index}`} loading="lazy"
                    referrerPolicy="no-referrer"
                    className="thumb w-full aspect-[3/4] object-cover" />
                  <span className="absolute top-1 left-1 text-[10px] px-1.5 py-0.5 rounded-md bg-black/45 text-white pointer-events-none">
                    {img.index}
                  </span>
                  {href && (
                    <a href={href} download target="_blank" rel="noreferrer"
                      className="absolute bottom-1 right-1 w-7 h-7 rounded-lg neu-btn grid place-items-center opacity-0 group-hover:opacity-100 transition"
                      aria-label={`Download image ${img.index}`}>
                      <FiDownload className="w-3.5 h-3.5" />
                    </a>
                  )}
                </div>
              );
            })}
          </div>
        ) : view === "carousel" ? (
          <CarouselView post={post} engine={engine} onOpen={setLb} />
        ) : view === "list" ? (
          <ListView post={post} engine={engine} onOpen={setLb} />
        ) : (
          <CompactView post={post} engine={engine} onOpen={setLb} />
        )
      )}

      {lb !== null && (
        <Lightbox post={post} engine={engine} index={lb} onClose={() => setLb(null)} />
      )}
    </div>
  );
}

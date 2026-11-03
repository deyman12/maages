import React, { useState } from "react";

const PLATFORM_STYLE = {
  facebook: "text-blue-300 border-blue-500/40 bg-blue-500/10",
  threads: "text-slate-100 border-slate-400/40 bg-slate-400/10",
  instagram: "text-pink-300 border-pink-500/40 bg-pink-500/10",
};

function Pill({ icon, value }) {
  if (value == null) return null;
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-slate-700 bg-slate-800/70 px-2.5 py-0.5 text-xs text-slate-300">
      <span>{icon}</span>{value.toLocaleString?.() ?? value}
    </span>
  );
}

export default function PostCard({ result, busy, onImage, onZip }) {
  const [selected, setSelected] = useState(null); // Set of photo keys
  const [downloading, setDownloading] = useState({});
  const { status, post, error, url } = result;

  if (status === "loading") {
    return (
      <div className="animate-pulse rounded-2xl border border-slate-800 bg-slate-900/50 p-6">
        <div className="h-4 w-1/3 rounded bg-slate-800" />
        <div className="mt-3 h-3 w-2/3 rounded bg-slate-800/70" />
        <p className="mt-4 truncate text-xs text-slate-600">{url}</p>
      </div>
    );
  }
  if (status === "error") {
    return (
      <div className="rounded-2xl border border-red-900/60 bg-red-950/30 p-5">
        <p className="text-sm font-semibold text-red-300">Could not parse post</p>
        <p className="mt-1 text-xs text-red-200/70">{error}</p>
        <p className="mt-2 truncate text-xs text-slate-500">{url}</p>
      </div>
    );
  }

  const keys = post.images.map((img) => img.id + "_" + img.index);
  const sel = selected ?? new Set(keys);
  const toggle = (key) => {
    const next = new Set(sel);
    next.has(key) ? next.delete(key) : next.add(key);
    setSelected(next);
  };

  const download = async (img) => {
    setDownloading((d) => ({ ...d, [img.id]: true }));
    try { await onImage(img); } finally { setDownloading((d) => ({ ...d, [img.id]: false })); }
  };

  return (
    <article className="overflow-hidden rounded-2xl border border-slate-700/60 bg-slate-900/70 shadow-xl shadow-black/30 backdrop-blur">
      <header className="flex flex-wrap items-center gap-3 border-b border-slate-800 p-4">
        {post.avatarUrl
          ? <img src={post.avatarUrl} alt="" className="h-10 w-10 rounded-full border border-slate-700 object-cover" loading="lazy" />
          : <div className="flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-br from-violet-600 to-cyan-500 text-sm font-black uppercase text-white">
              {post.author?.[0] || "?"}
            </div>}
        <div className="min-w-0 flex-1">
          <p className="truncate font-bold text-slate-100">{post.author}</p>
          <p className="truncate text-xs text-slate-500">{url.split("?")[0]}</p>
        </div>
        <span className={`rounded-full border px-3 py-1 text-[11px] font-bold uppercase tracking-wider ${PLATFORM_STYLE[post.platform]}`}>
          {post.platform}
        </span>
        <div className="flex w-full gap-2 sm:w-auto">
          <Pill icon="♥" value={post.likes} />
          <Pill icon="💬" value={post.comments} />
          <Pill icon="↻" value={post.shares ?? post.quotes} />
          <Pill icon="🖼" value={`${post.images.length} img`} />
        </div>
      </header>

      {post.caption && (
        <p className="line-clamp-3 whitespace-pre-line border-b border-slate-800 px-4 py-3 text-sm text-slate-300"
          title="click to expand" onClick={(e) => e.target.classList.toggle("line-clamp-3")}>
          {post.caption}
        </p>
      )}
      {post.warning && (
        <p className="border-b border-amber-900/50 bg-amber-950/40 px-4 py-2.5 text-xs text-amber-200">
          ⚠ {post.warning}
        </p>
      )}

      <div className="grid grid-cols-2 gap-3 p-4 sm:grid-cols-3 md:grid-cols-4">
        {post.images.map((img, i) => (
          <figure key={img.id}
            className="group relative overflow-hidden rounded-xl border border-slate-800 bg-slate-950">
            <label className="absolute left-2 top-2 z-10 flex cursor-pointer items-center gap-1.5 rounded-md bg-black/60 px-1.5 py-1 text-[10px] text-slate-200 opacity-0 backdrop-blur transition group-hover:opacity-100">
              <input type="checkbox" checked={sel.has(keys[i])} onChange={() => toggle(keys[i])}
                className="accent-violet-500" />
            </label>
            <img src={img.uri} alt={`image ${img.index}`} loading="lazy"
              className="aspect-[4/5] w-full object-cover transition duration-300 group-hover:scale-[1.03]" />
            <figcaption className="absolute inset-x-0 bottom-0 flex items-center justify-between bg-gradient-to-t from-black/90 to-transparent px-2 pb-1.5 pt-6">
              <span className="font-mono text-[10px] text-slate-300">
                {img.width ? `${img.width}×${img.height}` : "max"}
              </span>
              <button onClick={() => download(img)} disabled={downloading[img.id]}
                className="rounded-lg bg-white/15 px-2 py-1 text-[11px] font-semibold text-white backdrop-blur transition hover:bg-violet-500 disabled:opacity-50">
                {downloading[img.id] ? "…" : "↓"}
              </button>
            </figcaption>
          </figure>
        ))}
      </div>

      <footer className="flex items-center justify-between border-t border-slate-800 px-4 py-3">
        <button onClick={() => setSelected(new Set(keys))}
          className="text-xs text-slate-500 hover:text-slate-300">
          {sel.size === keys.length ? "all selected" : `${sel.size}/${keys.length} selected`}
          {sel.size !== keys.length && " — click to select all"}
        </button>
        <button
          disabled={busy || sel.size === 0}
          onClick={() => onZip([{ ...post, images: post.images.filter((_, i) => sel.has(keys[i])) }])}
          className="rounded-xl border border-cyan-500/40 bg-cyan-500/10 px-4 py-2 text-sm font-bold text-cyan-300 transition hover:bg-cyan-500/20 disabled:opacity-40">
          Download {sel.size} as ZIP
        </button>
      </footer>
    </article>
  );
}

import {
  detectPlatform, facebookSetUrl, parseFacebookImages, parseFacebookMeta,
  parseInstagramPost, parseThreadsPost,
} from "./parse.js";

export { detectPlatform };

export async function grabPost(url, fetchThrough) {
  const platform = detectPlatform(url);
  if (!platform) {
    throw new Error("Unsupported URL — expected facebook.com, threads.com or instagram.com");
  }
  const html = await fetchThrough(url);

  if (platform === "facebook") {
    const meta = parseFacebookMeta(url, html);
    if (!meta.storyFbid) {
      throw new Error("Story id not found — post removed, private, or markup changed");
    }
    let images = [];
    try {
      images = parseFacebookImages(await fetchThrough(facebookSetUrl(meta.storyFbid)));
    } catch { /* fall back to the post page */ }
    if (!images.length) images = parseFacebookImages(html);
    if (!images.length) throw new Error("No images found in this post");
    return { ...meta, url, images };
  }
  if (platform === "threads") {
    const post = parseThreadsPost(html);
    if (!post.images.length) throw new Error("No images found in this thread");
    return { ...post, url };
  }
  return { ...parseInstagramPost(html), url };
}

export function extFromContentType(type) {
  if (!type) return "jpg";
  if (type.includes("png")) return "png";
  if (type.includes("webp")) return "webp";
  if (type.includes("gif")) return "gif";
  return "jpg";
}

export function imageFileName(image, ext) {
  return `${image.id}_${String(image.index).padStart(2, "0")}.${ext}`;
}

export function postFolder(post) {
  const id = post.storyFbid || post.url.match(/\/post\/([A-Za-z0-9]+)/)?.[1]
    || post.url.match(/\/p\/([A-Za-z0-9]+)/)?.[1] || "post";
  return `${post.platform}/${sanitize(post.author)}/${sanitize(id)}`;
}

function sanitize(name) {
  return String(name).replace(/[^A-Za-z0-9._-]+/g, "_").slice(0, 80) || "unknown";
}

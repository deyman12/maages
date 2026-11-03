import JSZip from "jszip";

// ZIP packaging for relay mode (server mode packages on the backend).
// Same folder layout as the CLI: <platform>/<author>/<post_id>/<file>.

const EXT_BY_TYPE = {
  "image/jpeg": "jpg", "image/jpg": "jpg", "image/png": "png",
  "image/webp": "webp", "image/gif": "gif",
};

export function extFromContentType(type) {
  return EXT_BY_TYPE[(type || "").split(";")[0].trim().toLowerCase()] || "jpg";
}

function safe(name) {
  return String(name || "unknown").replace(/[^\w.-]+/g, "_").slice(0, 80) || "unknown";
}

export function imageFileName(image, ext) {
  return `${safe(image.id)}_${String(image.index).padStart(2, "0")}.${ext}`;
}

export function postFolder(post) {
  return `${safe(post.platform)}/${safe(post.author)}/${safe(post.postId)}`;
}

export async function buildZip(posts, fetchBlob, onProgress) {
  const zip = new JSZip();
  const jobs = [];
  let total = 0, done = 0;
  for (const post of posts) {
    if (post.error || !post.images?.length) continue;
    const folder = zip.folder(postFolder(post));
    folder.file("_metadata.json", JSON.stringify({
      platform: post.platform, author: post.author, post: post.postId,
      sourceUrl: post.sourceUrl, caption: post.caption, likes: post.likes,
      comments: post.comments, shares: post.shares,
    }, null, 2));
    for (const image of post.images) {
      total += 1;
      jobs.push((async () => {
        const blob = await fetchBlob(image.uri);
        folder.file(imageFileName(image, extFromContentType(blob.type)), blob);
        done += 1;
        onProgress?.(done, total);
      })().catch(() => {}));
    }
  }
  await Promise.all(jobs);
  return zip.generateAsync({ type: "blob", compression: "STORE" });
}

export function saveBlob(blob, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}

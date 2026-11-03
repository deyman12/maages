import JSZip from "jszip";
import { extFromContentType, imageFileName, postFolder } from "./grab.js";

// Collects image blobs (via the proxy) and packs them into a ZIP with the
// same folder layout the CLI uses: <platform>/<author>/<post_id>/<file>.
export async function buildZip(posts, fetchThrough, onProgress) {
  const zip = new JSZip();
  let total = 0;
  let done = 0;
  const jobs = [];
  for (const post of posts) {
    const folder = zip.folder(postFolder(post));
    for (const image of post.images) {
      total += 1;
      jobs.push((async () => {
        const blob = await fetchThrough(image.uri, { as: "blob" });
        folder.file(imageFileName(image, extFromContentType(blob.type)), blob);
        done += 1;
        onProgress?.(done, total);
      })().catch(() => {}));
    }
  }
  await Promise.all(jobs);
  return zip.generate({ type: "blob", compression: "STORE" });
}

export function saveBlob(blob, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}

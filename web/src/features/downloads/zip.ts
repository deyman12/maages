import JSZip from "jszip";
import { errorMessage } from "../../lib/errors";
import type { ImageRef, Post } from "../../types/types";

// ZIP packaging for relay mode (server mode packages on the backend).
// Same folder + file naming as the CLI: <platform>/<author>/<post_id>/<id>_<index>.<ext>

const EXT_BY_TYPE: Record<string, string> = {
  "image/jpeg": "jpg", "image/jpg": "jpg", "image/png": "png",
  "image/webp": "webp", "image/gif": "gif",
};

export function extFromContentType(type: string): string {
  return EXT_BY_TYPE[(type || "").split(";")[0].trim().toLowerCase()] || "jpg";
}

export function safe(name: string | null | undefined): string {
  return String(name || "unknown").replace(/[^\w.-]+/g, "_").slice(0, 80) || "unknown";
}

export function imageFileName(image: ImageRef, ext: string): string {
  return `${safe(image.id)}_${String(image.index).padStart(2, "0")}.${ext}`;
}

export function postFolder(post: Post): string {
  return `${safe(post.platform)}/${safe(post.author)}/${safe(post.postId)}`;
}

// Mirrors api/app.py::zip_filename so both engines produce the same names.
export function zipName(posts: Post[]): string {
  if (posts.length === 1) {
    const p = posts[0];
    return `${safe(p.author)}_${safe(p.postId)}_${p.images.length}.zip`;
  }
  const images = posts.reduce((n, p) => n + p.images.length, 0);
  return `maages_batch_${posts.length}posts_${images}images.zip`;
}

export interface ZipFailure {
  post: string;
  imageId: string;
  index: number;
  reason: string;
}

export interface ZipBuildResult {
  blob: Blob;
  ok: number;
  failed: number;
  failures: ZipFailure[];
  cancelled: boolean;
}

export async function buildZip(
  posts: Post[],
  fetchBlob: (uri: string) => Promise<Blob>,
  onProgress?: (done: number, total: number) => void,
  shouldContinue?: () => boolean,
): Promise<ZipBuildResult> {
  const zip = new JSZip();
  const jobs: Promise<void>[] = [];
  const failures: ZipFailure[] = [];
  const usedNames = new Set<string>();
  let total = 0, done = 0;
  let cancelled = false;
  for (const post of posts) {
    if (post.error || !post.images.length) continue;
    const folderPath = postFolder(post);
    const folder = zip.folder(folderPath)!;
    folder.file("_metadata.json", JSON.stringify({
      platform: post.platform, author: post.author, post: post.postId,
      sourceUrl: post.sourceUrl, caption: post.caption, likes: post.likes,
      comments: post.comments, shares: post.shares,
    }, null, 2));
    for (const image of post.images) {
      total += 1;
      jobs.push((async () => {
        if (shouldContinue && !shouldContinue()) {
          cancelled = true;
          failures.push({ post: post.postId, imageId: image.id,
                          index: image.index, reason: "cancelled" });
        } else {
          try {
            const blob = await fetchBlob(image.uri);
            folder.file(uniqueName(usedNames, folderPath,
                                   imageFileName(image,
                                                 extFromContentType(blob.type))),
                        blob);
            done += 1;
          } catch (err: unknown) {
            failures.push({ post: post.postId, imageId: image.id,
                            index: image.index,
                            reason: errorMessage(err) });
          }
        }
        onProgress?.(done + failures.length, total);
      })());
    }
  }
  await Promise.all(jobs);
  const blob = await zip.generateAsync({ type: "blob", compression: "STORE" });
  return {
    blob, ok: done, failed: failures.length, failures, cancelled,
  };
}

// Never let two images silently overwrite each other inside the archive.
export function uniqueName(used: Set<string>, folderPath: string,
                           name: string): string {
  let candidate = name, dup = 1;
  while (used.has(folderPath + "/" + candidate)) {
    const dot = name.lastIndexOf(".");
    const base = dot > 0 ? name.slice(0, dot) : name;
    const ext = dot > 0 ? name.slice(dot + 1) : "dat";
    candidate = `${base}.dup${dup++}.${ext}`;
  }
  used.add(folderPath + "/" + candidate);
  return candidate;
}

export function saveBlob(blob: Blob, name: string): void {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}

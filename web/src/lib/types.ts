export interface ImageRef {
  id: string;
  index: number;
  width: number | null;
  height: number | null;
  uri: string;
}

export type Platform = "facebook" | "threads" | "instagram" | "pinterest";

export type ViewStyle = "carousel" | "compact" | "list" | "grid";

export const VIEW_ORDER: ViewStyle[] = ["carousel", "compact", "list", "grid"];

export function loadViewStyle(): ViewStyle {
  const v = localStorage.getItem("mi.viewStyle");
  return VIEW_ORDER.includes(v as ViewStyle) ? (v as ViewStyle) : "carousel";
}

export interface Post {
  platform: Platform | "unknown";
  author: string;
  postId: string;
  sourceUrl: string;
  canonicalUrl?: string;
  caption: string | null;
  avatarUrl: string | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  quotes?: number | null;
  warning: string | null;
  images: ImageRef[];
  error?: string;
}

export interface RejectedUrl {
  url: string;
  reason: string;
}

export interface ParseResult {
  posts: Post[];
  rejected: RejectedUrl[];
}

export interface ZipResult {
  blob: Blob;
  filename: string;
  failed: number;   // images omitted from the archive (partial success)
  cancelled: boolean;
}

export interface PlatProgress {
  total: number;
  ok: number;
  failed: number;
}

export interface ProgressState {
  phase: "running" | "done";
  total: number;
  done: number;
  failed: number;
  images: number;
  startedAt: number;
  finishedAt: number | null;
  current: { url: string; platform: Platform | null } | null;
  perPlat: Partial<Record<Platform, PlatProgress>>;
}

export interface Engine {
  mode: "server" | "relay" | "none";
  parse(urls: string[], source: Platform | null): Promise<ParseResult>;
  zip(urls: string[], source: Platform | null,
      onProgress?: (done: number, total: number) => void): Promise<ZipResult>;
  downloadHref(post: Post, image: ImageRef): string | null;
}

// ---------- raw server wire shapes (external input, not domain types) ----------
// Mirror of Python Post.to_dict()/ImageRef.to_dict() + the failure entry that
// services.parse_batch emits. The engine validates these before use, keeping
// server payloads distinct from the Post domain type above.

export interface ServerImageDto {
  id: string;
  index: number;
  width: number | null;
  height: number | null;
  uri: string;
}

export interface ServerPostDto {
  platform: string;
  sourceUrl: string;
  canonicalUrl: string;
  author: string;
  postId: string;
  caption: string | null;
  avatarUrl: string | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  warning: string | null;
  images: ServerImageDto[];
}

export interface ServerErrorDto {
  url: string;
  error: string;
}

export interface ServerParseDto {
  posts: Array<ServerPostDto | ServerErrorDto>;
  failures: number;
}

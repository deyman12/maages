// Post-URL shape validation — mirrors src/meta_images/core/validation.py.
// Rejects junk URLs client-side so no request is wasted.

import type { Platform } from "../types/types";

export const PATTERNS: Record<Platform, RegExp> = {
  threads: /^https?:\/\/(?:www\.|m\.)?threads\.com\/(?:share\/[A-Za-z0-9_-]+|@[A-Za-z0-9._]+\/post\/[A-Za-z0-9_-]+)\/?(?:[?#].*)?$/,
  instagram: /^https?:\/\/(?:www\.|m\.)?instagram\.com\/(?:p|reel|reels)\/[A-Za-z0-9_-]+\/?(?:\?.*)?$/,
  facebook: /^https?:\/\/(?:web\.|m\.|www\.)?facebook\.com\/(?:share\/(?:p|photo)\/[A-Za-z0-9_-]+\/?|photo\.php(?:\?.*)?|[A-Za-z0-9._%-]+\/(?:posts|photos)\/[^/?#].*|story\.php\?.*story_fbid=.*|media\/set\/\?.*set=pcb\..*)$|^https?:\/\/(?:www\.)?fb\.me\/[A-Za-z0-9._-]+\/?$/,
  pinterest: /^https?:\/\/(?:[a-z]{2,3}\.)?pinterest\.[a-z.]+\/pin\/(?:[^/?#]+\/)?\d+\/?(?:\?.*)?$|^https?:\/\/pin\.it\/[A-Za-z0-9_-]+\/?$/,
};

export const EXAMPLES: Record<Platform, string> = {
  threads: "threads.com/share/… or threads.com/@user/post/…",
  instagram: "instagram.com/p/…/",
  facebook: "facebook.com/share/p/…/ or facebook.com/user/posts/…",
  pinterest: "pinterest.com/pin/1234567890/ or pin.it/AbC12xy",
};

export function detectPlatform(url: string): Platform | null {
  if (/threads\.com/i.test(url)) return "threads";
  if (/instagram\.com/i.test(url)) return "instagram";
  if (/pinterest\.[a-z.]+|pin\.it/i.test(url)) return "pinterest";
  if (/facebook\.com|fb\.me/i.test(url)) return "facebook";
  return null;
}

export interface UrlClassification {
  url: string;
  valid: boolean;
  platform: Platform | null;
  reason: string | null;
}

export function classifyUrl(url: string, forced: Platform | null = null): UrlClassification {
  const platform = forced || detectPlatform(url);
  if (!platform) {
    return { url, valid: false, platform: null,
      reason: "Not a Facebook, Threads, Instagram or Pinterest link" };
  }
  if (!PATTERNS[platform].test(url)) {
    return { url, valid: false, platform,
      reason: `Invalid ${platform} post URL (expected ${EXAMPLES[platform]})` };
  }
  return { url, valid: true, platform, reason: null };
}

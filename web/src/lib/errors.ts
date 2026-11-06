// Uniform client-side error text: caught values are `unknown` everywhere;
// Error instances surface their message, anything else stringifies.

export function errorMessage(err: unknown): string {
  return err instanceof Error ? err.message : String(err);
}

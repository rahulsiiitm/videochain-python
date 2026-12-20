/** The dashboard is normally served by vidchain-serve (same origin, any port).
 *  Only the Next dev server on :3000 needs to talk to the API on :8000. */
export function api(path: string): string {
  const devServer = typeof window !== "undefined" && window.location.port === "3000";
  return `${devServer ? "http://localhost:8000" : ""}${path}`;
}

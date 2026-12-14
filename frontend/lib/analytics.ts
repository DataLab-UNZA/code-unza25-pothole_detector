// Matomo on datalab.unza.zm (site 2 = Road Condition Monitor; the offline copy is an alias of the same site).
// Cookieless, Do Not Track honoured, IP addresses masked on the server. See the About page.
export const MATOMO_URL = "https://datalab.unza.zm/analytics/";
export const MATOMO_SITE_ID = "2";

type Paq = unknown[][];
const paq = (): Paq | null => (typeof window === "undefined" ? null : ((window as unknown as { _paq?: Paq })._paq ??= []));

export function trackEvent(category: string, action: string, name?: string) {
  paq()?.push(name ? ["trackEvent", category, action, name] : ["trackEvent", category, action]);
}

export function trackPage(url: string, title: string) {
  const q = paq();
  if (!q) return;
  q.push(["setCustomUrl", url], ["setDocumentTitle", title], ["trackPageView"]);
}

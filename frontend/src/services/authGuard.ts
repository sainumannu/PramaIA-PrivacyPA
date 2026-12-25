/**
 * authGuard — legge il token JWT emesso da PramaIA Portal.
 *
 * Il Portal invia il token al primo redirect nel frammento (#token=<JWT>), che il browser non
 * manda al server, oppure come query param (?token=<JWT>) finché non ha letto dall'health che
 * l'app accetta il frammento ("token_in_fragment": true in GET /api/health). Vanno accettati
 * entrambi: specifica in PramaIA-Portal/TOKEN_NEL_FRAMMENTO.md. Altrimenti il token è già in
 * localStorage da una sessione precedente.
 */

import { setLanguageFromToken } from '../i18n/i18n';
import { getPortalUrl } from './runtimeConfig';

const TOKEN_KEY = 'pramaia_token';
const USER_KEY = 'pramaia_user';

export interface PortalUser {
  sub: string;
  email: string;
  display_name: string;
  roles: string[];
  apps: string[];
  is_admin: boolean;
  tenant_id?: string;
  tenants?: string[];
  tenant_role?: string; // 'global_admin' | 'admin' | 'member'
  app_admin_for?: string[];
  preferred_language?: string; // Lingua preferita utente
}

function parseJwtPayload(token: string): PortalUser | null {
  try {
    const base64 = token.split('.')[1];
    const json = atob(base64.replace(/-/g, '+').replace(/_/g, '/'));
    const payload = JSON.parse(json);
    return {
      sub: payload.sub,
      email: payload.email,
      display_name: payload.display_name || payload.email,
      roles: payload.roles || [],
      apps: payload.apps || [],
      is_admin: (payload.roles || []).includes('admin'),
      tenant_id: payload.tenant_id,
      tenants: payload.tenants || [],
      tenant_role: payload.tenant_role,
      preferred_language: payload.preferred_language,
      app_admin_for: payload.app_admin_for || [],
    };
  } catch {
    return null;
  }
}

function isTokenExpired(token: string): boolean {
  try {
    const base64 = token.split('.')[1];
    const payload = JSON.parse(atob(base64.replace(/-/g, '+').replace(/_/g, '/')));
    return payload.exp * 1000 < Date.now();
  } catch {
    return true;
  }
}

/**
 * Token arrivato dal Portal nell'indirizzo, e l'indirizzo senza token. Il frammento ha la
 * precedenza; il resto del frammento si conserva (il Portal accoda token= a quello che c'è già).
 */
export function takeTokenFromUrl(search: string, hash: string): { token: string | null; url: string } {
  const params = new URLSearchParams(search);
  const fragment = hash.replace(/^#/, '').split('&').filter(Boolean);
  const fromFragment = fragment.find((p) => p.startsWith('token='))?.slice('token='.length);
  const token = (fromFragment && decodeURIComponent(fromFragment)) || params.get('token');
  params.delete('token');
  const query = params.toString();
  const rest = fragment.filter((p) => !p.startsWith('token=')).join('&');
  return { token, url: (query ? `?${query}` : '') + (rest ? `#${rest}` : '') };
}

export const authGuard = {
  /**
   * Chiama questo all'avvio dell'app per raccogliere il token
   * da #token= o ?token= (redirect dal Portal) o dal localStorage. Va chiamato prima che
   * parta il router.
   */
  init(): void {
    const { token: tokenFromUrl, url } = takeTokenFromUrl(window.location.search, window.location.hash);
    if (tokenFromUrl) {
      localStorage.setItem(TOKEN_KEY, tokenFromUrl);
      const user = parseJwtPayload(tokenFromUrl);
      if (user) {
        localStorage.setItem(USER_KEY, JSON.stringify(user));
        // Imposta lingua da preferenza Portal
        if (user.preferred_language) {
          setLanguageFromToken(user.preferred_language);
        }
      }
      // Rimuove subito il token dall'indirizzo (cronologia, Referer)
      window.history.replaceState({}, '', window.location.pathname + url);
    } else {
      // Token già in localStorage - verifica preferenza lingua
      const user = this.getCurrentUser();
      if (user?.preferred_language) {
        setLanguageFromToken(user.preferred_language);
      }
    }
  },

  getToken(): string | null {
    return localStorage.getItem(TOKEN_KEY);
  },

  getCurrentUser(): PortalUser | null {
    const raw = localStorage.getItem(USER_KEY);
    if (!raw) return null;
    try { return JSON.parse(raw); } catch { return null; }
  },

  isAuthenticated(): boolean {
    const token = this.getToken();
    return !!token && !isTokenExpired(token);
  },

  /** Sostituisce il token (cambio di tenant: il Portal ne emette uno nuovo). False se il token non è leggibile. */
  setToken(token: string): boolean {
    const user = parseJwtPayload(token);
    if (!user) return false;
    const previous = this.getCurrentUser();
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify({
      ...user,
      preferred_language: user.preferred_language || previous?.preferred_language,
    }));
    return true;
  },

  logout(): void {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    window.location.href = getPortalUrl();
  },

  /**
   * Rimuove la sessione locale senza reindirizzare (usato prima di
   * redirectToPortal, per non lasciare token scaduti/invalidi in localStorage).
   */
  clearSession(): void {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  },
};

// Inizializza subito all'import
authGuard.init();

/**
 * Mostra un messaggio a schermo per qualche secondo e poi reindirizza al Portal.
 * Da usare per fallimenti di autenticazione involontari (token assente/scaduto/invalido),
 * mai per il logout volontario dell'utente.
 */
export function redirectToPortal(reason: string, delayMs = 5000): void {
  if (typeof window === 'undefined') return;
  // URL del Portal scritto dall'installer nel .env, letto da /api/config (non quello fissato nella build)
  const portalUrl = getPortalUrl();
  if (document.getElementById('pramaia-auth-redirect-overlay')) return;
  try {
    const overlay = document.createElement('div');
    overlay.id = 'pramaia-auth-redirect-overlay';
    overlay.style.cssText = 'position:fixed;inset:0;z-index:999999;background:rgba(15,23,42,0.92);color:#fff;display:flex;align-items:center;justify-content:center;font-family:Roboto,Arial,sans-serif;text-align:center;padding:24px;';
    const seconds = Math.ceil(delayMs / 1000);
    overlay.innerHTML = `
      <div style="max-width:420px;">
        <div style="font-size:18px;font-weight:600;margin-bottom:12px;">Sessione non valida</div>
        <div style="font-size:14px;opacity:0.85;margin-bottom:16px;">${reason}</div>
        <div style="font-size:13px;opacity:0.7;">Verrai reindirizzato al Portal in <span id="pramaia-auth-redirect-countdown">${seconds}</span>s...</div>
      </div>`;
    document.body.appendChild(overlay);
    let remaining = seconds;
    const countdownEl = overlay.querySelector('#pramaia-auth-redirect-countdown');
    const interval = setInterval(() => {
      remaining -= 1;
      if (countdownEl) countdownEl.textContent = String(Math.max(remaining, 0));
    }, 1000);
    setTimeout(() => {
      clearInterval(interval);
      window.location.href = portalUrl;
    }, delayMs);
  } catch {
    window.location.href = portalUrl;
  }
}

/**
 * Verifica se l'utente corrente può accedere alle impostazioni dell'app.
 * Ritorna true se:
 * - È Global Admin (is_admin = true)
 * - È App Admin per questa app (app_admin_for contiene l'app_id)
 * - È Tenant Admin (tenant_role = 'admin')
 */
export function canAccessSettings(): boolean {
  const user = authGuard.getCurrentUser();
  if (!user) return false;
  
  // Global admin
  if (user.is_admin) return true;
  
  // Tenant admin
  if (user.tenant_role === 'admin' || user.tenant_role === 'global_admin') return true;
  
  // App admin per questa app
  const appId = process.env.REACT_APP_APP_ID || 'PramaIA-PrivacyManager';
  if (user.app_admin_for?.includes(appId)) return true;
  
  return false;
}

/**
 * Verifica se l'utente corrente è un Global Admin (Platform Admin).
 */
export function isGlobalAdmin(): boolean {
  const user = authGuard.getCurrentUser();
  if (!user) return false;
  return user.tenant_role === 'global_admin';
}

/**
 * Verifica se l'utente corrente è un Tenant Admin del proprio tenant.
 */
export function isTenantAdmin(): boolean {
  const user = authGuard.getCurrentUser();
  if (!user) return false;
  return user.tenant_role === 'admin' || user.tenant_role === 'global_admin';
}

/**
 * Verifica se l'utente corrente è un App Admin di questa app.
 */
export function isAppAdmin(): boolean {
  const user = authGuard.getCurrentUser();
  if (!user) return false;
  
  const appId = process.env.REACT_APP_APP_ID || 'PramaIA-PrivacyManager';
  return (
    user.tenant_role === 'global_admin' ||
    Boolean(user.app_admin_for && user.app_admin_for.includes(appId))
  );
}

/**
 * Ottiene i dati utente correnti (alias di authGuard.getCurrentUser()).
 */
export function getUserData(): PortalUser | null {
  return authGuard.getCurrentUser();
}

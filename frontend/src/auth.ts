import {
  InteractionRequiredAuthError,
  PublicClientApplication,
} from '@azure/msal-browser'
import type { AccountInfo } from '@azure/msal-browser'

export const entraMode = (import.meta.env.VITE_AUTH_MODE ?? 'local').toLowerCase() === 'entra'

const tenantId = import.meta.env.VITE_ENTRA_TENANT_ID as string | undefined
const clientId = import.meta.env.VITE_ENTRA_CLIENT_ID as string | undefined
const redirectUri =
  (import.meta.env.VITE_ENTRA_REDIRECT_URI as string | undefined) ??
  window.location.origin
const apiScope =
  (import.meta.env.VITE_ENTRA_API_SCOPE as string | undefined) ??
  (clientId ? `api://${clientId}/access_as_user` : undefined)

export const msalInstance = new PublicClientApplication({
      auth: {
        clientId: clientId ?? '00000000-0000-0000-0000-000000000000',
        authority: tenantId
          ? `https://login.microsoftonline.com/${tenantId}`
          : 'https://login.microsoftonline.com/common',
        redirectUri,
        postLogoutRedirectUri: redirectUri,
      },
      cache: {
        cacheLocation: 'sessionStorage',
      },
    })

export async function signIn(): Promise<AccountInfo | null> {
  if (!msalInstance) return null
  const result = await msalInstance.loginPopup({
    scopes: apiScope ? [apiScope] : ['openid', 'profile'],
  })
  msalInstance.setActiveAccount(result.account)
  return result.account
}

export async function signOut(): Promise<void> {
  if (!msalInstance) return
  const account = msalInstance.getActiveAccount() ?? undefined
  await msalInstance.logoutPopup({ account, postLogoutRedirectUri: redirectUri })
}

export async function apiFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  if (!entraMode || !msalInstance || !apiScope) {
    return fetch(input, init)
  }

  const account =
    msalInstance.getActiveAccount() ??
    msalInstance.getAllAccounts()[0] ??
    null
  if (!account) {
    return fetch(input, init)
  }

  try {
    const result = await msalInstance.acquireTokenSilent({
      account,
      scopes: [apiScope],
    })
    const headers = new Headers(init?.headers)
    headers.set('Authorization', `Bearer ${result.accessToken}`)
    return fetch(input, { ...init, headers })
  } catch (error) {
    if (error instanceof InteractionRequiredAuthError) {
      const result = await msalInstance.acquireTokenPopup({ scopes: [apiScope] })
      msalInstance.setActiveAccount(result.account)
      const headers = new Headers(init?.headers)
      headers.set('Authorization', `Bearer ${result.accessToken}`)
      return fetch(input, { ...init, headers })
    }
    throw error
  }
}

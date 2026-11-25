// Who is asking, as the desk reads it. The page never decides what anyone may do: the desk does, on every request.
//
//   demo    the "Signed in as" list sends a demo user (X-Demo-User). The desk honours it only with AGENT_IDENTITY=demo,
//           and refuses demo users in production.
//   bearer  your sign-in's access token goes as Authorization: Bearer, and the desk (AGENT_IDENTITY=oidc) checks it.
//           Return the token from accessToken() below with your OIDC client (MSAL, Auth0, Clerk, oidc-client-ts...).
export type Mode = "demo" | "bearer";

export const MODE: Mode = process.env.NEXT_PUBLIC_DESK_IDENTITY === "bearer" ? "bearer" : "demo";

// The desk's demo users (agent/policy.py DEMO_USERS). What each may do is the desk's rule, not this list's.
export const DEMO_USERS = [
  { id: "sam", label: "sam (support)" },
  { id: "ana", label: "ana (approver)" },
  { id: "vic", label: "vic (viewer)" },
] as const;

export async function accessToken(): Promise<string | null> {
  return null;      // bearer mode: return your sign-in's access token here (and cache it, as OIDC clients do)
}

export async function headersFor(demoUser: string): Promise<Record<string, string>> {
  if (MODE === "demo") return { "x-demo-user": demoUser };
  const token = await accessToken();
  return token ? { authorization: `Bearer ${token}` } : {};
}

/* Where the desk is, and who is asking. The app holds no key and calls no model: it calls the agent's HTTP interface,
   and the agent's own guards decide. In a debug build on a laptop, demo users (sam, ana, vic) stand in for people; a
   release build sends only the identity provider's token, and the desk refuses demo users in production. */
import { Platform } from "react-native";
import type { Identity } from "./desk";

export function deskUrl(): string {
  // EXPO_PUBLIC_DESK_URL is read when the app is built. The defaults reach a desk on the same computer: the Android
  // emulator sees that computer as 10.0.2.2, the iOS simulator as 127.0.0.1. Production is always https.
  return process.env.EXPO_PUBLIC_DESK_URL || (Platform.OS === "android" ? "http://10.0.2.2:8080" : "http://127.0.0.1:8080");
}

export const demoAllowed = (): boolean => __DEV__;

// Production: return the access token from the client's identity provider (expo-auth-session with PKCE, for example),
// kept by the operating system's secure storage, never in the app's code or its build settings.
export async function accessToken(): Promise<string | null> {
  return null;
}

export function identityFor(who: string): Identity {
  return demoAllowed() ? { demoUser: who, token: accessToken } : { token: accessToken };
}

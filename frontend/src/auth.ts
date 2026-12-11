import NextAuth from "next-auth";
import Credentials from "next-auth/providers/credentials";
import Google from "next-auth/providers/google";

type SitewatchTokenResponse = {
  access_token: string;
  expires_in: number;
  token_type: string;
};

export const { handlers, auth, signIn, signOut } = NextAuth({
  pages: { signIn: "/login" },
  providers: [
    Google,
    Credentials({
      credentials: {
        email: { label: "Email", type: "email" },
        password: { label: "Password", type: "password" },
        mode: { label: "Mode", type: "text" },
      },
      async authorize(credentials) {
        const email = credentials.email;
        const password = credentials.password;
        const mode = credentials.mode;
        if (typeof email !== "string" || typeof password !== "string" || mode !== "login") return null;
        const apiUrl = process.env.SITEWATCH_API_URL;
        if (!apiUrl) throw new Error("SITEWATCH_API_URL is not configured.");
        try {
          const response = await fetch(new URL("/auth/login", apiUrl), {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ email, password }),
            cache: "no-store",
          });
          if (!response.ok) return null;
          const token = (await response.json()) as SitewatchTokenResponse;
          return {
            id: email.toLowerCase(),
            email,
            sitewatchAccessToken: token.access_token,
            sitewatchAccessTokenExpiresAt: Date.now() + token.expires_in * 1000,
          };
        } catch {
          return null;
        }
      },
    }),
  ],
  session: { strategy: "jwt", maxAge: 10 * 60 },
  callbacks: {
    async jwt({ token, account, user }) {
      if (account?.provider === "google") {
        if (!account.id_token) throw new Error("Google did not return an identity token.");

        const apiUrl = process.env.SITEWATCH_API_URL;
        if (!apiUrl) throw new Error("SITEWATCH_API_URL is not configured.");

        const response = await fetch(new URL("/auth/google", apiUrl), {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ id_token: account.id_token }),
          cache: "no-store",
        });

        if (!response.ok) throw new Error("Sitewatch could not verify this Google account.");

        const credentials = (await response.json()) as SitewatchTokenResponse;
        token.sitewatchAccessToken = credentials.access_token;
        token.sitewatchAccessTokenExpiresAt = Date.now() + credentials.expires_in * 1000;
      }

      if (account?.provider === "credentials") {
        token.sitewatchAccessToken = user.sitewatchAccessToken;
        token.sitewatchAccessTokenExpiresAt = user.sitewatchAccessTokenExpiresAt;
      }

      return token;
    },
  },
});

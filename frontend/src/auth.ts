import NextAuth from "next-auth";
import Google from "next-auth/providers/google";

type SitewatchTokenResponse = {
  access_token: string;
  expires_in: number;
  token_type: string;
};

export const { handlers, auth, signIn, signOut } = NextAuth({
  pages: { signIn: "/login" },
  providers: [Google],
  session: { strategy: "jwt" },
  callbacks: {
    async jwt({ token, account }) {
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

      return token;
    },
  },
});

import "next-auth/jwt";

declare module "next-auth" {
  interface User {
    sitewatchAccessToken?: string;
    sitewatchAccessTokenExpiresAt?: number;
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    sitewatchAccessToken?: string;
    sitewatchAccessTokenExpiresAt?: number;
  }
}

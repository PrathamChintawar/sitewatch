import "next-auth/jwt";

declare module "next-auth/jwt" {
  interface JWT {
    sitewatchAccessToken?: string;
    sitewatchAccessTokenExpiresAt?: number;
  }
}

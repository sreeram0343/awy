import type { NextConfig } from "next";

if (process.env.VERCEL === "1") {
  const backend =
    process.env.NEXT_PUBLIC_API_URL?.trim() ||
    process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  const url = backend && URL.canParse(backend) ? new URL(backend) : null;
  if (
    !url || url.protocol !== "https:" || url.username || url.password ||
    url.search || url.hash || !/^\/(api\/v1\/?)?$/.test(url.pathname) ||
    ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname)
  ) {
    throw new Error(
      "Set NEXT_PUBLIC_API_URL to the public HTTPS origin of the AWY FastAPI server before deploying to Vercel."
    );
  }
}

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;

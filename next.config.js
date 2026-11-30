/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Settings is a modal owned by the root app shell, not a separate page.
  // Keep the configured OAuth callback destination valid without duplicating
  // the shell. Next.js preserves the query string across rewrites.
  async rewrites() {
    return [{ source: "/settings", destination: "/" }];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          {
            key: "Permissions-Policy",
            value: "local-network-access=(self)",
          },
        ],
      },
    ];
  },
};

module.exports = nextConfig;

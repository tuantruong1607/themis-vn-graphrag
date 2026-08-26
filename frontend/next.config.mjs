/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  async rewrites() {
    let internalApiUrl = process.env.INTERNAL_API_URL?.trim() || "http://127.0.0.1:8000";
    if (!internalApiUrl.startsWith("http://") && !internalApiUrl.startsWith("https://") && !internalApiUrl.startsWith("/")) {
      internalApiUrl = `https://${internalApiUrl}`;
    }
    internalApiUrl = internalApiUrl.replace(/\/+$/, "");
    return [
      {
        source: "/api/:path*",
        destination: `${internalApiUrl}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;

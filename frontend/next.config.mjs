/** @type {import('next').NextConfig} */
// Production: NEXT_PUBLIC_BASE_PATH=/apps/road-condition NEXT_PUBLIC_API_URL=/apps/road-condition npm run build
// produces a static site in out/ that Apache serves directly (no Node process on the server).
const basePath = process.env.NEXT_PUBLIC_BASE_PATH || "";
const nextConfig = {
  reactStrictMode: false,
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  basePath,
};
export default nextConfig;

import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Required for pg package to work in API routes
  serverExternalPackages: ["pg"],
};

export default nextConfig;

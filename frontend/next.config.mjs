const backend = process.env.BACKEND_URL || "http://127.0.0.1:8000";
const isStatic = process.env.NEXT_PUBLIC_STATIC_EXPORT === "1";

/** @type {import('next').NextConfig} */
const nextConfig = {
  ...(isStatic
    ? {
        output: "export",
        trailingSlash: true,
        images: { unoptimized: true },
      }
    : {
        async rewrites() {
          return [
            { source: "/api/:path*", destination: `${backend}/api/:path*` },
            { source: "/media/:path*", destination: `${backend}/media/:path*` },
          ];
        },
      }),
};

export default nextConfig;

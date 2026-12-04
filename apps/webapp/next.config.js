/** @type {import('next').NextConfig} */
const nextConfig = {
  outputFileTracingRoot: __dirname,
  reactStrictMode: false,
  compress: true,
  compiler: {
    // Remove console logs only in production
    removeConsole: process.env.NODE_ENV === 'production',
  },
};

module.exports = nextConfig;

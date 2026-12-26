/** @type {import('next').NextConfig} */
const proxy = process.env.API_PROXY_URL?.replace(/\/$/, '');
const config = {
  poweredByHeader: false,
  distDir: '.next-documind',
  ...(proxy ? {
    experimental: { cpus: 2, proxyTimeout: 300000, proxyClientMaxBodySize: 26 * 1024 * 1024 },
    async rewrites() { return [{ source: '/api/:path*', destination: `${proxy}/api/:path*` }]; }
  } : {})
};
export default config;

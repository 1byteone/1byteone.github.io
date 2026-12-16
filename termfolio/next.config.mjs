import { readFileSync } from 'node:fs'
import { join } from 'node:path'

let userConfig = undefined
try {
  userConfig = await import('./v0-user-next.config')
} catch (e) {
  // ignore error
}

/** @type {import('next').NextConfig} */
const isStaticExport = process.env.TERMFOLIO_STATIC_EXPORT === '1'
const basePath = process.env.TERMFOLIO_BASE_PATH || ''

// Only expose explicitly public profile fields. Standalone development can
// still use the Termfolio defaults without building Hugo first.
const catalog = process.env.TERMFOLIO_CATALOG
const profile = lang => JSON.parse(readFileSync(join(catalog, lang + '.json'), 'utf8')).profile
const zh = catalog && profile('zh')
const en = catalog && profile('en')

const nextConfig = {
  env: catalog ? {
    AUTHOR_EN: en.name,
    AUTHOR_ZH: zh.name,
    AUTHOR_EMAIL: zh.email,
    AUTHOR_GITHUB: zh.github,
    AUTHOR_LOCATION: zh.location,
    AUTHOR_BIO_EN: en.bio,
  } : {},
  output: isStaticExport ? 'export' : undefined,
  trailingSlash: isStaticExport,
  basePath,
  assetPrefix: basePath ? `${basePath}/` : undefined,
  images: {
    unoptimized: true,
    remotePatterns: [
      {
        protocol: 'https',
        hostname: 'hebbkx1anhila5yf.public.blob.vercel-storage.com',
      },
    ],
  },
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
          {
            key: 'Permissions-Policy',
            value: 'camera=(), microphone=(), geolocation=(), interest-cohort=()',
          },
          {
            key: 'Strict-Transport-Security',
            value: 'max-age=63072000; includeSubDomains; preload',
          },
          {
            key: 'Content-Security-Policy',
            value: "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval' https://giscus.app https://va.vercel-scripts.com; style-src 'self' 'unsafe-inline'; font-src 'self' https://fonts.gstatic.com; img-src 'self' data: https: blob:; connect-src 'self' https://*.vercel-insights.com https://*.vercel-analytics.com https://api.nasa.gov https://giscus.app; frame-src https://giscus.app https://*.cal.com https://cal.com; media-src 'self' https://cdn.pixabay.com",
          },
        ],
      },
    ]
  },
  async redirects() {
    return [
      {
        source: '/ar',
        destination: '/',
        permanent: false,
      },
      {
        source: '/ar/:path*',
        destination: '/',
        permanent: false,
      },
    ]
  },
}

mergeConfig(nextConfig, userConfig)

function mergeConfig(nextConfig, userConfig) {
  if (!userConfig) {
    return
  }

  for (const key in userConfig) {
    if (
      typeof nextConfig[key] === 'object' &&
      !Array.isArray(nextConfig[key])
    ) {
      nextConfig[key] = {
        ...nextConfig[key],
        ...userConfig[key],
      }
    } else {
      nextConfig[key] = userConfig[key]
    }
  }
}

export default nextConfig

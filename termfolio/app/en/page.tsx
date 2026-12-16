import Link from "next/link"
import CatalogHighlights from "@/components/catalog-highlights"
import LiveClock from "@/components/live-clock"
import HalftoneImage from "@/components/halftone-image"
import { siteConfig } from "@/content/site"

export const metadata = {
  title: `${siteConfig.name} | Engineering terminal`,
  description: "A portfolio of AI applications, retrieval systems and Java backend projects.",
}

const sections = [
  ["ls library/", "Content library", `${process.env.TERMFOLIO_BASE_PATH || ""}/en/library/`],
  ["ls projects/", "Project case studies", `${process.env.TERMFOLIO_BASE_PATH || ""}/en/library/#projects`],
  ["ls posts/", "Engineering notes", `${process.env.TERMFOLIO_BASE_PATH || ""}/en/blog/`],
  ["cd lab/", "AI experiments", "/en/ai-lab/"],
  ["cat skills.md", "Technical stack", "/en/tech-stack/"],
]

export default function EnglishHome() {
  return (
    <main lang="en" className="min-h-screen bg-term-black text-term-white font-mono px-4 py-12">
      <section className="cli-frame mx-auto max-w-5xl rounded-lg p-5 md:p-8">
        <header className="flex flex-wrap justify-between gap-4 border-b border-term-line pb-4">
          <span className="text-term-green">{siteConfig.handle} · <LiveClock /></span>
          <nav className="flex gap-4 text-term-cyan">
            <Link href="/" hrefLang="zh">中文</Link>
            <a href="/en/theme-center/">Themes</a>
          </nav>
        </header>
        <div className="grid gap-8 py-8 md:grid-cols-[1.4fr_1fr]">
          <div>
            <p className="cli-topline">~/portfolio $ whoami</p>
            <h1 className="my-4 text-3xl font-bold">{siteConfig.name}</h1>
            <p className="leading-7">{process.env.AUTHOR_BIO_EN || "I build AI applications and Java backend services in Nanchang, China. My work focuses on retrieval, agents and observable production systems."}</p>
            <ul className="my-6 divide-y divide-term-line">
              {sections.map(([command, label, url]) => (
                <li key={url}><a href={url} className="flex flex-wrap justify-between gap-2 py-4 hover:underline">
                  <span className="text-term-green">{command}</span><span className="text-term-cyan">{label} ↗</span>
                </a></li>
              ))}
            </ul>
            <a className="text-term-cyan underline" href={"mailto:" + siteConfig.email}>{siteConfig.email}</a>
          </div>
          <div className="relative aspect-[5/4] overflow-hidden rounded-lg border border-term-line">
            <HalftoneImage src={siteConfig.avatar} alt={siteConfig.name} />
          </div>
        </div>
        <CatalogHighlights lang="en" />
      </section>
    </main>
  )
}

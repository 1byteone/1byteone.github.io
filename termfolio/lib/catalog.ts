import { readFileSync } from "node:fs"
import { join } from "node:path"

type Entry = { id: string; path: string; title: string; date: string; featured?: boolean }
type Catalog = { articles: Entry[]; projects: Entry[] }

export function catalog(lang: "zh" | "en"): Catalog | undefined {
  const dir = process.env.TERMFOLIO_CATALOG
  if (dir) return JSON.parse(readFileSync(join(dir, lang + ".json"), "utf8"))
}

export function experiment(slug: string): string | undefined {
  const dir = process.env.TERMFOLIO_CATALOG
  if (dir && slug.startsWith("agent-")) {
    return JSON.parse(readFileSync(join(dir, "agent-lab.json"), "utf8"))[slug]
  }
}

export function translation(slug: string) {
  const original = catalog("zh")?.articles.find(post => post.path === `blog/${slug}/`)
  return original && catalog("en")?.articles.find(post => post.id === original.id)
}

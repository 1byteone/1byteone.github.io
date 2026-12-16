import { catalog } from "@/lib/catalog"

export default function CatalogHighlights({ lang }: { lang: "zh" | "en" }) {
  const data = catalog(lang)
  if (!data) return null
  const zh = lang === "zh"
  const home = (process.env.TERMFOLIO_BASE_PATH || "") + (zh ? "/" : "/en/")
  const featured = data.projects.filter(item => item.featured)
  const projects = (featured.length ? featured : data.projects).sort((a, b) => b.date.localeCompare(a.date))
  const title = featured.length ? (zh ? "精选项目" : "Featured projects") : (zh ? "近期项目" : "Recent projects")
  return (
    <section data-home-highlights={zh ? undefined : ""} className="grid gap-6 border-t border-term-line py-6 text-sm md:grid-cols-2">
      {!zh && <div className="grid content-start gap-3">
        <h2 className="text-term-green">Latest writing</h2>
        {data.articles.slice(0, 3).map(item => <a className="hover:underline" key={item.id} data-latest="" href={home + item.path}>{item.title}</a>)}
      </div>}
      <div className={zh ? "grid gap-3 md:col-span-2 md:grid-cols-2" : "grid content-start gap-3"}>
        <h2 className={zh ? "text-term-green md:col-span-2" : "text-term-green"}>{title}</h2>
        {projects.slice(0, 2).map(item => <a className="hover:underline" key={item.id} data-project-pick="" href={home + item.path}>{item.title} ↗</a>)}
      </div>
    </section>
  )
}

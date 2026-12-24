import type { Metadata } from "next"
import Link from "next/link"
import ReadingLink from "@/components/reading-link"
import { catalog, experiment, translation } from "@/lib/catalog"
import Image from "next/image"
import { notFound } from "next/navigation"
import MinimalNav from "@/components/minimal-nav"
import TerminalFooter from "@/components/terminal-footer"
import TableOfContents from "@/components/table-of-contents"
import MarkdownRender from "@/components/markdown-render"
import TerminalCommentSection from "@/components/terminal-comment-section"
import BlogPostCard from "@/components/blog-post-card"
import ReadingControls from "@/components/reading-controls"
import NewsletterSignup from "@/components/newsletter-signup"
import PostEngagement from "@/components/post-engagement"
import ArticleDigest from "@/components/article-digest"
import BitmapIllustrations from "@/components/bitmap-illustrations"
import { formatPostDate } from "@/lib/format-post-date"
import { getPostBySlug, getAllPosts } from "@/lib/posts"
import { getTagLabel, localeCopy } from "@/content/locale"
import { siteConfig } from "@/content/site"

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>
}): Promise<Metadata> {
  const { slug } = await params
  const post = await getPostBySlug(slug)
  if (!post) return { title: "文章不存在" }

  const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || siteConfig.siteUrl

  return {
    title: `${post.title} — ${siteConfig.name}`,
    description: post.excerpt || `阅读 ${siteConfig.name} 的技术文章：${post.title}。`,
    openGraph: {
      title: post.title,
      description: post.excerpt,
      type: "article",
      publishedTime: post.date,
      authors: [post.author],
      tags: post.tags,
      url: `${siteUrl}/blog/${post.slug}`,
      siteName: siteConfig.name,
      ...(post.coverImage ? { images: [{ url: post.coverImage }] } : {}),
    },
    twitter: {
      card: "summary_large_image",
      title: post.title,
      description: post.excerpt,
      creator: siteConfig.twitterHandle,
    },
  }
}

export async function generateStaticParams() {
  const posts = await getAllPosts()
  return posts.map((post) => ({ slug: post.slug }))
}

export default async function BlogPostPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>
  searchParams?: Promise<{ lang?: string }>
}) {
  const { slug } = await params
  const resolvedSearchParams = searchParams ? await searchParams : undefined
  const language = resolvedSearchParams?.lang === "en" ? "en" : "zh"
  const post = await getPostBySlug(slug, language)

  if (!post) {
    notFound()
  }

  const allPosts = await getAllPosts(language)
  const lab = experiment(post.slug)
  const project = post.agentProject && catalog("zh")?.projects.find(item => item.path === `projects/${post.agentProject}/`)
  const translated = process.env.TERMFOLIO_STATIC_EXPORT === "1"
    ? translation(slug) : null
  const relatedPosts = allPosts.filter((candidate) => candidate.id !== post.id && candidate.tags.some((tag: string) => post.tags.includes(tag))).slice(0, 2)
  const copy = localeCopy.en

  return (
    <div className="min-h-screen bg-[var(--term-black)] text-[var(--term-white)] font-mono flex flex-col">
      <MinimalNav />
      <div className="fixed inset-0 pointer-events-none opacity-[0.015] bg-[url('/noise.png')] animate-noise" />

      <main className="flex-grow pt-24 pb-12">
        <div className="container mx-auto px-3 sm:px-4 max-w-6xl">
          <Link href="/blog" className="mb-8 inline-flex items-center gap-2 text-[var(--term-gray)] transition-colors hover:text-[var(--term-cyan)]">
            ← {copy.post.back}
          </Link>
          {process.env.TERMFOLIO_STATIC_EXPORT === "1" ? (
            <>
              <ReadingLink path={`blog/${encodeURIComponent(post.slug)}/`} />
              {post.slug.startsWith("agent-") && (
                <a className="text-sm underline" href={`${process.env.TERMFOLIO_BASE_PATH || ""}/agent-roadmap/#${encodeURIComponent(post.slug)}`}>Agent 工程专题</a>
              )}
              {project && (
                <a className="ml-3 text-sm underline" href={`${process.env.TERMFOLIO_BASE_PATH || ""}/${project.path}`}>项目案例 · {project.title} →</a>
              )}
              {lab && (
                <a className="ml-3 text-sm underline" href={`${process.env.TERMFOLIO_BASE_PATH || ""}/agent-lab/#${lab}`}>动手复现本篇实验 →</a>
              )}
              {translated ? <a href={`${process.env.TERMFOLIO_BASE_PATH}/en/${translated.path}`} hrefLang="en" className="inline-flex items-center px-3 py-2 text-sm text-[var(--term-cyan)] hover:underline">English →</a> : <aside data-translation-note="" className="translation-note">本文暂无英文译文。<a href={`${process.env.TERMFOLIO_BASE_PATH}/en/library/#originals-title`}>浏览英文目录</a></aside>}
            </>
          ) : (
            <Link
              href={language === "zh" ? `/blog/${post.slug}?lang=en` : `/blog/${post.slug}`}
              className="mb-8 ml-4 inline-flex items-center gap-2 text-xs text-[var(--term-cyan)] transition-colors hover:text-[var(--term-white)]"
            >
              {language === "zh" ? "阅读 English 版本 →" : "← 阅读中文版本"}
            </Link>
          )}

          <article className="cli-frame overflow-hidden rounded-xl">
            <div className="flex items-center justify-between border-b border-[var(--term-line)] px-4 py-3 text-xs uppercase tracking-[0.16em] text-[var(--term-gray)]">
              <span>{post.slug}.md</span>
              <span>{copy.post.entryType}</span>
            </div>

            <div className="grid grid-cols-[minmax(0,1fr)] gap-8 px-3 py-5 sm:px-5 lg:grid-cols-[minmax(0,1fr)_240px] lg:p-6">
              <div className="space-y-8 min-w-0">
                <header className="space-y-5 border-b border-[var(--term-line)] pb-6">
                  {/* Cover Image - Full Width, Rounded */}
                  {post.coverImage && (
                    <div className="rounded-xl overflow-hidden border border-[var(--term-line)]">
                      <Image
                        src={post.coverImage || "/placeholder.svg"}
                        alt={post.coverAlt || post.title}
                        width={1200}
                        height={680}
                        className="h-auto max-h-[32rem] w-full object-contain bg-[var(--term-black)] p-6"
                      />
                    </div>
                  )}

                  {post.coverCredit && <small className="block text-[var(--term-gray)]">{post.coverCredit}</small>}

                  {/* Tags */}
                  <div className="flex flex-wrap gap-2">
                    {post.tags.map((tag: string, index: number) => (
                      <span key={`${tag}-${index}`} className="text-[10px] uppercase tracking-[0.12em] px-2.5 py-1 rounded-full bg-[var(--term-line)] text-[var(--term-cyan)]">
                        {getTagLabel(tag, "en")}
                      </span>
                    ))}
                  </div>

                  <h1
                    className={`text-3xl font-bold tracking-tight text-[var(--term-white)] md:text-4xl leading-tight${post.language === "ar" ? " font-arabic text-right" : ""}`}
                    dir={post.language === "ar" ? "rtl" : undefined}
                    lang={post.language === "ar" ? "ar" : undefined}
                  >
                    {post.title}
                  </h1>

                  {post.headings.length > 0 && (
                    <details className="lg:hidden border-y border-[var(--term-line)]">
                      <summary className="cursor-pointer py-3 text-sm text-[var(--term-cyan)]">~/ 文章目录 · {post.headings.length}</summary>
                      <nav aria-label="文章目录">
                        {post.headings.map(heading => (
                          <a key={heading.id} href={`#${heading.id}`} className="block py-3 text-sm break-words">
                            {heading.level > 2 ? "└ " : ""}{heading.text}
                          </a>
                        ))}
                      </nav>
                    </details>
                  )}

                  {/* Meta info */}
                  <div className="flex flex-wrap gap-4 text-xs text-[var(--term-gray)]">
                    <span>📅 {formatPostDate(post.date, "en")}</span>
                    <span>✍ {post.author}</span>
                    <span>⏱ 阅读约 {post.readingTime} 分钟</span>
                  </div>

                  {post.excerpt && <p className="text-sm leading-7 text-[var(--term-gray)] max-w-3xl">{post.excerpt}</p>}
                </header>

                <ArticleDigest post={post} locale="en" />

                <div className="border-y-[3px] border-double border-[var(--term-line)] py-1.5 my-8 text-center text-[10px] uppercase tracking-[0.3em] text-[var(--term-gray)]">
                  {copy.post.begin}
                </div>

                <div
                  className={`post-content max-w-[65ch] mx-auto text-base overflow-x-hidden${post.language === "ar" ? " font-arabic" : ""}`}
                  dir={post.language === "ar" ? "rtl" : undefined}
                  lang={post.language === "ar" ? "ar" : undefined}
                >
                  <MarkdownRender content={post.content} />
                </div>

                <div className="mt-16 flex flex-wrap items-center justify-center gap-2 border-t border-[var(--term-line)] pt-8 text-xs uppercase tracking-[0.14em] text-[var(--term-gray)] max-w-[65ch] mx-auto">
                  <span className="mr-2">{copy.post.tags}</span>
                  {post.tags.map((tag: string, index: number) => (
                    <span key={`${tag}-${index}`} className="border border-[var(--term-line)] px-2.5 py-1 rounded-full">
                      {getTagLabel(tag, "en")}
                    </span>
                  ))}
                </div>

                <div className="border-y-[3px] border-double border-[var(--term-line)] py-1.5 my-8 text-center text-[10px] uppercase tracking-[0.3em] text-[var(--term-gray)]">
                  {copy.post.eof}
                </div>

                {/* Engagement Bar */}
                <div className="max-w-[65ch] mx-auto">
                  <PostEngagement slug={post.slug} locale="en" />
                </div>
              </div>

              {/* Sidebar: reading controls on mobile appear first via order */}
              <aside className="order-first lg:order-none">
                <div className="lg:sticky lg:top-24 space-y-4 lg:max-h-[calc(100vh-8rem)] lg:overflow-y-auto">
                  <ReadingControls headings={post.headings} wordCount={post.content.split(/\s+/).filter(Boolean).length} locale="en" />
                  <div className="hidden lg:block">
                    <TableOfContents headings={post.headings} locale="en" />
                  </div>
                </div>
              </aside>
            </div>
          </article>

          <section className="mt-10 space-y-5">
            <div className="text-sm text-[var(--term-gray)]">
              <span className="text-[var(--term-green)]">$</span> <span className="text-[var(--term-cyan)]">node</span> comments.js
            </div>
            <TerminalCommentSection locale="en" />
          </section>

          {relatedPosts.length > 0 && (
            <section className="mt-10 space-y-5">
              <div className="text-sm text-[var(--term-gray)]">
                <span className="text-[var(--term-green)]">$</span> <span className="text-[var(--term-cyan)]">find</span> ./related-posts
              </div>
              <div className="grid gap-6 md:grid-cols-2">
                {relatedPosts.map((relatedPost) => (
                  <BlogPostCard key={relatedPost.id} post={relatedPost} locale="en" />
                ))}
              </div>
            </section>
          )}

          <section className="mt-10 border-t border-[var(--term-line)] pt-8">
            <BitmapIllustrations compact />
          </section>

          <section className="mt-10 max-w-2xl mx-auto">
            <div className="cli-frame rounded-xl overflow-hidden border border-[var(--term-line)]">
              <div className="flex items-center justify-between border-b border-[var(--term-line)] px-4 py-3 text-xs uppercase tracking-[0.14em] text-[var(--term-gray)]">
                <span><span className="text-[var(--term-green)]">$</span> subscribe --no-spam --pinky-promise</span>
                <span>{copy.post.newsletterMeta}</span>
              </div>
              <div className="p-5 space-y-4">
                <p className="text-sm text-[var(--term-white)] leading-relaxed">
                  {copy.post.newsletterLead}
                </p>
                <p className="text-xs text-[var(--term-gray)] leading-relaxed">
                  {copy.post.newsletterCopy}
                </p>
                <NewsletterSignup locale="en" />
                <p className="text-[10px] text-[var(--term-gray)] text-center tracking-wide">
                  {copy.post.newsletterFooter}
                </p>
              </div>
            </div>
          </section>
        </div>
      </main>

      <TerminalFooter />
    </div>
  )
}

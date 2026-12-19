"use client"

import Script from "next/script"
import { useEffect } from "react"
import { preinit } from "react-dom"

export default function ReadingLink({ path }: { path: string }) {
  const note = path.match(/^blog\/(agent-[^/]+)\/$/)?.[1]
  preinit("/css/reading-context.css", { as: "style" })
  useEffect(() => () => { document.dispatchEvent(new Event("reading:unmount")) }, [path])
  return (
    <>
      <a className="text-sm underline" data-reading-center={path} href={`/theme-center/?read=${path}`}>切换阅读主题</a>
      {(path === "blog/" || note) && (
        <a className="text-sm underline" href={`${process.env.TERMFOLIO_BASE_PATH}/agent-roadmap/${note ? "#" + note : ""}`}>Agent 工程专题</a>
      )}
      <Script key={path} src="/js/reading-context.js" onReady={() => { document.dispatchEvent(new Event("reading:mount")) }} />
    </>
  )
}

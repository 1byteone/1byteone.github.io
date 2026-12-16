"use client"

import Script from "next/script"
import { useEffect } from "react"
import { preinit } from "react-dom"

export default function ReadingLink({ path }: { path: string }) {
  preinit("/css/reading-context.css", { as: "style" })
  useEffect(() => () => { document.dispatchEvent(new Event("reading:unmount")) }, [path])
  return (
    <>
      <a className="text-sm underline" data-reading-center={path} href={`/theme-center/?read=${path}`}>切换阅读主题</a>
      <Script key={path} src="/js/reading-context.js" onReady={() => { document.dispatchEvent(new Event("reading:mount")) }} />
    </>
  )
}

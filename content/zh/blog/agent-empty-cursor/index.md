---
title: "天气工具藏在第二页，游标却是空字符串"
summary: "把 MCP 工具目录拆成两页，第一页只留一个空字符串。对照五种响应，检查客户端何时可以断言工具不存在。"
tags: ["Agent 工程笔记", "MCP", "工具发现", "Python"]
date: "2026-09-06"
authors: ["me"]
listing_image: "images/studio-7c0deb65b683d34f58c01cd8ce43a959.webp"
cover_alt: "稻作手册翻起一角，带一对空引号的红签后露出雨云和风向标"
agent_chapter: tools
agent_order: 20
agent_lab: mcp
agent_project: agricultural-qa-agent
---

我给农事助手准备了两个工具，查手册的叫 `read_manual`，查天气的叫 `check_weather`。跑完工具发现，实验结果里只有前一个名字，旁边还写着 `complete=True`。

换成一页返回两个工具，天气又回来了。这个对照帮我省掉了调提示词的工夫。

## 第二页的地址是什么

[CropWise 的路由测试](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/test_query_router.py#L27-L35)里有一道天气题。我借这道题搭了一个独立的 MCP 目录。第一页放手册，第二页才放天气。服务端用空字符串指向第二页。

```python
pages = {
    None: {"tools": [manual], "nextCursor": ""},
    "":   {"tools": [weather]},
}
```

这里的 `None` 是测试字典里给首次请求留的键。第一次发请求时我省略了游标字段，第二次要真的发出 `{"cursor": ""}`。两次如果都用 `if cursor` 来决定带不带参数，客户端很可能又回到第一页。

[MCP 2026-07-28 的分页规则](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/pagination)把这一点写得很细。游标由服务端解释，空字符串也有效。客户端不能靠页长猜还有没有下一页。

## 发出去和读回来，两个地方都得看

我用 Python SDK 的请求类型做序列化，再从序列化结果里取回游标去查字典。这样可以看到一个值到底有没有从请求里消失。响应同样走 SDK 的解析器。

```python
request = {"method": "tools/list"}
if cursor is not None:
    request["params"] = {"cursor": cursor}
sent = ListToolsRequest.model_validate(request).model_dump(
    by_alias=True, exclude_none=True)
key = sent.get("params", {}).get("cursor")
result = ListToolsResult.model_validate(pages[key])
names.extend(t.name for t in result.tools)
cursor = result.next_cursor
if cursor is None:
    return names, True
```

这段是循环内的关键几行。换回 `if not cursor` 做结束判断，第一轮就会把只含手册的列表当作完整目录返回。

第四组让第一页不返回工具，却给出游标 `z`。表中“完整”一栏记录客户端自己的判断。

| 样本 | 请求 | 工具 | 完整 |
|---|---:|---|---|
| 旧版空串 | 1 | 手册 | 是 |
| 新版空串 | 2 | 手册、天气 | 是 |
| 单页 | 1 | 手册、天气 | 是 |
| 空页有值 | 2 | 天气 | 是 |
| 重复空串 | 3 | 手册 | 否 |

最后一行是有意让服务端一直指向同一页。我把这组的请求预算设为三次。上限到了保留已发现的手册，同时返回未完成。三次只是为了让这个测试尽快结束，不能拿来规定所有服务最多翻三页。

## 我会把“没找到”拆成两种回答

目录确实翻完了，当前连接没有天气工具，可以请用户补充降雨情况。目录还没翻完，我只知道这次没查全。要是把后者也写进“没有天气工具”的缓存，服务恢复后，后面的查询还会继续绕路。

再看开头那条结果，真正起作用的证据是两次请求里游标字段的差别。平时我只想记页序号、是否携带游标、返回条数和结束原因。游标原文交给协议层原样传回，业务日志里不用抄一份。

*2026 年 12 月 19 日补记复测。mcp 与 mcp-types 2.3.0，验证请求和结果类型的往返。字典替代远端服务，省略传输、请求元数据及 JSON-RPC 信封，未做完整协议互通测试。*

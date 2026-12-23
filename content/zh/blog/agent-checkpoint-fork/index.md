---
title: "把水稻改成玉米后，引用怎么还指向稻作手册？"
summary: "在同一条 LangGraph 执行记录上分叉两次。两份新稿的作物都改对了，只有一份重新查了手册。"
tags: ["Agent 工程笔记", "LangGraph", "CropWise", "检查点"]
date: "2026-08-25"
authors: ["me"]
listing_image: "images/studio-0e732ba0e3edaeec4079ceb10e1ce0eb.webp"
cover_alt: "标着红旗的黄铜水闸把水渠分往左侧的稻田和右侧的玉米地"
agent_chapter: agents
agent_order: 50
agent_lab: flow
agent_project: agricultural-qa-agent
---

`P7/玉米/R1`。

前两个字段我都满意。七号地，玉米。最后两个字符让我又翻了一遍测试数据。R1 是我给水稻手册编的号，玉米那份叫 C1。

这份小结连模型都没经过，怎么会引用错？

## 从一张允许修改的表单说起

CropWise 的[作物诊断页](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/frontend/app/crop-diagnosis/page.tsx)会提醒填写者复核田间情况。我顺着这个入口想了个编辑场景。农户已经看到初稿，回头发现选错了作物。他改完下拉框，点“重新生成”，这次应该从哪里接着跑？

我写了一个只有三个节点的 LangGraph。`intake` 收下作物，地块固定为 P7。`lookup` 用字典查手册，`compose` 把三个字段拼起来。把检索和生成简化到这个程度，错一个引用就能直接追到是哪次赋值留下的。

```python
def lookup(s):
    return {"evidence": {"水稻": "R1", "玉米": "C1"}[s["crop"]]}

def compose(s):
    return {"note": "/".join([s["plot"], s["crop"], s["evidence"]])}
```

图用 `InMemorySaver` 保存中间状态。第一遍正常跑完，我把终点的完整配置单独留了一份，稍后用它读回原稿。只记线程号，等分支跑完再看最新状态，就分不清手里读的是哪一份。

## 我从离成稿最近的地方改起

第一次选中即将写稿的检查点。此时检索已结束，状态里有 `crop=水稻` 和 `evidence=R1`。只更新作物，指定这次更新按检索节点的输出处理，后续就轮到写稿了。

第二次从同一份原始历史里挑出即将检索的检查点。改的仍然只有作物，这次把更新视为录入节点的输出。

```python
history = list(app.get_state_history(cfg))

def branch(next_node, writer):
    point = next(h for h in history if h.next == (next_node,))
    new = app.update_state(point.config, {"crop": "玉米"},
                           as_node=writer)
    return app.invoke(None, new)["note"]

late = branch("compose", "lookup")
early = branch("lookup", "intake")
```

| 从哪儿读 | 小结 | 检索次数 |
|---|---|---:|
| 原稿终点 | P7/水稻/R1 | 1 次 |
| 检索后改 | P7/玉米/R1 | 0 次 |
| 检索前改 | P7/玉米/C1 | 1 次 |

计数器最后是录入 1 次、检索 2 次、写稿 3 次。用最早保存的配置再读一次，原稿仍然是水稻。让我意外的是，中间那行在程序看来完全合法。`as_node` 决定图接下来往哪走，它并没有替我执行一次那个节点。

## “重新生成”这个按钮还缺半句话

如果用户只把小结改成给家里人看的口吻，复用证据很合理。换了作物，我希望按钮旁边明确写“将重新查询手册”。程序也要能解释这次为什么多查了一遍。

我的做法是先把决定检索结果的条件列出来，至少有作物、地区、资料版本。改稿时对照上一次检索保存的条件。条件变了就从检索前改，旧证据留给旧稿。即使漏走了这一步，写稿前再对照一次证据所属作物，也能拦下那份看起来很顺眼的错稿。

[LangGraph 的回放说明](https://docs.langchain.com/oss/python/langgraph/use-time-travel)还有个容易忽略的细节，后续节点会重新执行。要是写稿后面紧跟着给农户发通知，我会先把预览和发送拆开。试第二种写法，不该让对方收到第二条消息。

*2026 年 12 月 19 日补记复测。LangGraph 1.1.6，单线流程、内存检查点，P7 和手册编号均为实验数据。没有改动 CropWise 的线上流程。*

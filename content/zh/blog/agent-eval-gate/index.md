---
title: "问水稻，答玉米，这次检索为什么也得了分？"
summary: "给 CropWise 的图谱评测换上四条固定返回值。宽松口径命中三条，按题核对只剩一条。我把这份反例接进了本地发布检查。"
tags: ["Agent 工程笔记", "CropWise", "检索评测", "CI/CD"]
date: "2026-09-18"
authors: ["me"]
listing_image: "images/studio-275e7549e2b8fde9726b28f950c0928b.webp"
cover_alt: "放大镜下是金色稻穗，旁边的玉米棒压着稻穗图样"
agent_chapter: rag
agent_order: 70
agent_lab: rag
agent_project: agricultural-qa-agent
---

这次读 CropWise 的评测代码，我给自己出了一道故意答错的题。

问“水稻抽穗期观察什么”，让检索器只交回四个字，“玉米叶片”。我甚至没让模型参与。这样要是还能得分，至少知道该先去翻哪段代码。

## 一个给整张图谱用的词表

CropWise 的[图谱评测入口](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/graph/eval_retrieval.py#L159-L168)先取出图谱里所有实体的名字，再把这份名单交给 [evaluate_channel](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/graph/eval_retrieval.py#L74-L113)。函数每题取前五条，把内容拼起来。名单中任意一个名字出现在文本里，就可以算命中。题目标注的作物名也可以单独让它命中。

我卡在“任意一个”上。玉米当然在农业图谱里。可现在问的是水稻。

为了只看计分，我从固定版本中取出原函数，给它一份四个作物名的名单，再接一个只会返回指定片段的检索器。每题最多返回一条。右边那列额外检查当前题指定的作物名。

| 题号 | 期望 | 返回 | 原判 | 逐题 |
|---|---|---|---|---|
| R1 | 水稻 | 玉米叶片 | 中 | 失 |
| M1 | 玉米 | 水稻叶片 | 中 | 失 |
| T1 | 番茄 | 番茄根系 | 中 | 中 |
| W1 | 小麦 | 空 | 失 | 失 |

第一次跑出 0.75，我又核对了一遍模拟对象的调用次数和取数上限。四次查询，四次都要求前五条。删掉“名单里随便一个都行”这个条件，逐题检查只剩 0.25。期间没有动过一条检索结果。

## 让流水线真的停一次

项目的[脚本末尾](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/graph/eval_retrieval.py#L200-L209)会调用 `main()`。本来拿它看报告挺方便。要是我把这条命令直接塞进发布流程，低分打印出来以后，下一步凭什么停下来？

我在自己的小脚本里把 R1 和 M1 选作必须通过的两题，保留另外两条观察样本。让父进程真的拉起两次 Python，读子进程退出码。这样连“函数返回了失败，命令行忘记传出去”也能一起测。

```bash
python checks.py --gate candidate
python checks.py --gate control
```

第一条按错配样本运行，退出码 1。第二条只把前两道换成对应作物的资料，退出码 0。小麦那题依然没命中，实验没有要求它过关。两次要分开跑，接上[按退出码判断状态的检查](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/set-exit-codes)时，第一条就该把这一关拦住。

## 还有一种错法

“这份玉米资料不适用于水稻。”这句也能过我新写的水稻检查。

所以这次我愿意给它的名字只是“作物串题检查”。真要评检索质量，得给每道题标出可接受的证据，尤其要把看起来相关、实际不能回答的段落也放进题库。[持续评测的建议](https://developers.openai.com/api/docs/guides/evaluation-best-practices/)里，我最想用在这里的是定期拿人工判断校准打分器。

下次再调召回参数，我想先把这两道错题放在手边。互换一对已知正确的答案，分数应该下降。分数落在零和一之间，这种检查可发现不了水稻和玉米对调。

*2026 年 12 月 19 日补记复测。原函数使用固定源码，检索结果为本地替身。四条样本只检验计分口径，未接生产图谱，也未修改项目的发布工作流。*

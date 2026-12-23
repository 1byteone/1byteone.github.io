---
title: "写作助手给了三个标题，我只有一个能选"
summary: "两条同名，一条空白，Spring AI 仍然能把 JSON 转成 Java 对象。试着一项项修，看看哪一层能拦住哪种问题。"
tags: ["Agent 工程笔记", "Spring AI", "Bean Validation", "灵犀写作"]
date: "2026-03-19"
authors: ["me"]
listing_image: "images/studio-bf0fbcc377d39ca4a720fad2ce807ec5.webp"
cover_alt: "三格黄铜模板下印了两张相同的山景，第三张空白被红笔圈出"
agent_chapter: basics
agent_order: 40
agent_lab: stream
agent_project: ai-passage-creator
---

假如选题是春耕，写作助手给出三张卡片。

| 主标题 | 副标题 |
|---|---|
| 等一场雨 | 播种 |
| 等一场雨 | 灌溉 |
| 仅三个空格 | 空 |

最后一行是我把空白标出来给自己看的。假如选择列表只展示主标题，编辑能看到两次“等一场雨”和一个空位。按列表长度验收的话，三条，刚好过关。

## 先决定编辑能看见什么

灵犀写作教学项目的 [ArticleState](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/model/dto/article/ArticleState.java#L85-L88) 里，一个备选方案有 `mainTitle` 和 `subTitle`。这两个字段给了我一个很具体的需求问题。副标题不同，算不算两种选择？

这次我按窄屏列表只显示主标题来设计。约定交付三条，主标题去掉首尾空白后不能重名，副标题可以不填。要是改成主副标题并排给编辑看，前两条也许就值得同时保留。这是我给实验选的规则。

```java
public record Option(@NotBlank String mainTitle, String subTitle) {}

public record Batch(
    @NotNull @Size(min=3, max=3)
    List<@NotNull @Valid Option> options
) {}
```

我在列表元素上加了 `@Valid`，让校验器继续走到每一条方案里。否则光数列表长度查不到第三个主标题。元素上的 `@NotNull` 则管另一件事，防止一整个选项就是空值。

## 转换器没有报错

把三张卡片写成 JSON，交给 `BeanOutputConverter<Batch>`。拿到的对象里确实有三项。这和 [Spring AI 1.1.0 的转换代码](https://github.com/spring-projects/spring-ai/blob/v1.1.0/spring-ai-model/src/main/java/org/springframework/ai/converter/BeanOutputConverter.java) 对得上。清理输入后，转换器调用 Jackson 读取目标类型。我的测试还得自己调用校验器。

```java
var converter = new BeanOutputConverter<>(Batch.class);
Batch batch = converter.convert(json);
var violations = validator.validate(batch);
```

第一次返回的路径是 `options[2].mainTitle`。下标从零开始，界面可以直接标到第三张卡。我把它补成“田里的水去哪了”，再算一遍。

| 输入 | 转换 | 违规数 | 去重后 |
|---|---|---:|---:|
| 原样 | 成功 | 1 | 跳过 |
| 补第三张 | 成功 | 0 | 2 |
| 改首张 | 成功 | 0 | 3 |

第三次我把第一张改成了“播种前看什么”。回头看第二行，只有业务规则能抓住重复。我在校验通过后执行下面这段，再把计数与期望值比较。

```java
long unique = batch.options().stream()
    .map(o -> o.mainTitle().strip())
    .distinct().count();
```

## 中途还有一次失败，怪我改样本太快

第一次补第三张时，我直接替换了整段 JSON 里连续的三个空格。下一次运行连对象都没得到，Jackson 报错在第二行开头。回头看样本才发现缩进里也有连续空格。把替换范围收紧到带引号的空白字符串，才回到上表第二行。

这件事也改变了我想给写作助手的重试提示。转换失败，先留住原始输入检查格式。能定位到第三张为空，就只补那一张。前两张重复时，保留编辑已经选中的那张，把现有主标题一起发给生成步骤，请它补一个不同角度。

这套检查还分不清“等一场雨”和“等一场雨！”。为了去重把所有标点都抹掉又可能误伤问句。真要继续做，我会先收集编辑主动换掉的标题对，看看他们眼里的重复究竟长什么样。

*2026 年 12 月 19 日补记复测。JDK 21、Spring AI 1.1.0、Hibernate Validator 8.0.3.Final。输入为手写 JSON，实验 DTO 和窄屏展示约定独立于原项目。*

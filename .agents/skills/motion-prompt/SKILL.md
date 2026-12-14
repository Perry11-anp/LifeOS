---
name: motion-prompt
description: Use when the user requests the Motion Prompt catalog, asks to browse its examples, provides a Motion Prompt ID or demo link, or wants to implement a selection or convert it to a prompt.
---

# Motion Prompt

用户当前的明确指令优先于本 Skill 的一般操作建议。保留安全、授权和许可证要求。

- 查询目录、获取示例或生成提示词时参考 [CLI](references/cli.md)。已有 ID、分享链接或选择结果时直接获取，保持顺序，替换前征得同意。
- 需要用户浏览和挑选时参考 [选择流程](references/selection.md)。
- 实现或移植时参考 [移植说明](references/porting.md)。资源不可用或调用失败时参考 [故障处理](references/troubleshooting.md)。

## Reproduce the selection

- Inspect the project's renderer, timing and style. Fetch selected elements via `get` and fetch the kits named in its `Needs kit` summary. Use the fetched code and specs as the source of truth. Keep each source attribution line and the applicable [MIT notice](LICENSE).
- For Canvas, Remotion, CSS, SVG, Lottie or After Effects, preserve motion phases, timing, easing and relative distances. Substitute the user's content and palette. For a swap, retain the scene's length and transitions and adjust the hold to fit.
- For `ui`, `lp` and `lp2`, connect the effect to real interactions such as scroll, hover or focus and respect `prefers-reduced-motion`. In LifeOS, locate the view and styles in [the project map](../../../AGENTS.md).
- For video models, turn the English name and spec into a prompt describing the action, timing, easing, resting position and framing. Start from `prompt` and add the subject, style, aspect ratio and clip length. State that the generated timing is approximate.
- For `photo` or `artstyle`, use the name and relevant spec as guidance for lighting, finish or style. For `diagram`, use the spec for the layout and emphasis with the user's data and labels. Port the sample animation when the user asks for an animated chart.
- Verify the rendered motion or preview where possible. Report each used ID and name, its location in the result, the adjustments, its demo link and any checks you could not run.

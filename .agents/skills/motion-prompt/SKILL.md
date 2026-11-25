---
name: motion-prompt
description: Use the Motion Prompt catalog when the user wants to browse or pick numbered examples of animation, camera moves, UI components, web effects, photo looks, art styles or diagrams, or provides Motion Prompt IDs, demo links or pasted picks. Open the gallery with the CLI for interactive selection, then reproduce the chosen examples or turn them into prompts.
---

# Motion Prompt

The catalog pairs IDs such as `#012` with specs, Canvas 2D samples and [live demos](https://showheyohtaki.github.io/motion-prompt/). The demo URL ends in `#ID`. Run the [CLI](scripts/motion-prompt.mjs) with Node.js 18 or newer. Use this command from the LifeOS root to see its options.

```powershell
node .agents/skills/motion-prompt/scripts/motion-prompt.mjs --help
```

| Command | Use |
| --- | --- |
| `pick` | Open the gallery and wait for the user's selection. |
| `list` | Inspect the available packs and categories, or list elements with `--pack <pack>`. |
| `search <words...>` | Find candidates by description. Narrow with `--pack <pack>` or adjust `--limit <count>`. |
| `get <id> [<id>...]` | Fetch specs and code. Accepts IDs such as `12`, `012`, quoted `"#012"` and demo URLs. |
| `kit <pack>` | Fetch shared constants and helpers once per pack used. |
| `prompt <id> [<id>...]` | Fetch ready-to-use prompt text. |
| `info` | Inspect the catalog version, data sources and cache. |

`get` and `prompt` accept up to eight distinct IDs per call. Both commands and `kit` support `--out <dir>`. The CLI defaults to English and supports `--lang ja`. Japanese search terms select Japanese automatically, and `pick` uses the gallery language when no language is specified.

## Let the user pick

1. Run `pick` for requests such as “show me the library” or 「どんな演出がある？」. For a specific field, pass `--pack` with `motion,motion2` for graphics, `camera,camera2` for camera work, `ui` for interface components, `lp,lp2` for web effects, `photo` for photography, `artstyle` for image styles or `diagram` for charts. Use `list` to check the current packs.
2. The CLI prints a URL and attempts to open it in the default browser. Tell the user to choose with **Pick** / 「選ぶ」, add an optional note, and press **Send to AI** / 「AIに渡す」. The default timeout is 900 seconds. Keep the process running or set `--timeout <seconds>`. With `--no-open`, open the printed URL in a browser on the same machine, since the CLI still waits on `127.0.0.1`. For `--local`, use the CLI shipped inside a full upstream Motion Prompt clone. The LifeOS skill uses the public gallery.
3. Use the returned IDs in order, together with the user's note. The CLI prints the note before the element details. If it exits with code 4, ask whether the user wants to choose again. If the browser cannot reach the callback, the user can paste the output of **Copy picks** / 「選んだ物をコピー」.
4. Pasted selections, share links such as `?pick=012,045`, standalone IDs and demo URLs go straight to `get`. Preserve the user's order and choices. Ask before substituting an element. Use `search` to choose only when asked or when gallery selection is unavailable and the user has provided no IDs.

## Reproduce the selection

- Inspect the project's renderer, timing and style. Fetch selected elements via `get` and fetch the kits named in its `Needs kit` summary. Use the fetched code and specs as the source of truth. Keep each source attribution line and the applicable [MIT notice](LICENSE).
- For Canvas, Remotion, CSS, SVG, Lottie or After Effects, follow [the porting reference](references/porting.md). Preserve motion phases, timing, easing and relative distances. Substitute the user's content and palette. For a swap, retain the scene's length and transitions and adjust the hold to fit.
- For `ui`, `lp` and `lp2`, connect the effect to real interactions such as scroll, hover or focus and respect `prefers-reduced-motion`. In LifeOS, locate the view and styles in [the project map](../../../AGENTS.md).
- For video models, turn the English name and spec into a prompt describing the action, timing, easing, resting position and framing. Start from `prompt` and add the subject, style, aspect ratio and clip length. State that the generated timing is approximate.
- For `photo` or `artstyle`, use the name and relevant spec as guidance for lighting, finish or style. For `diagram`, use the spec for the layout and emphasis with the user's data and labels. Port the sample animation when the user asks for an animated chart.
- Verify the rendered motion or preview where possible. Report each used ID and name, its location in the result, the adjustments, its demo link and any checks you could not run.

## Data sources and errors

- Use `info` to check the source. The CLI uses `MOTION_PROMPT_BASE` when set, otherwise an upstream `api/v1` folder when present. The default remote sources are the public site and the GitHub raw API. For offline use in PowerShell, point the CLI at a local copy containing `catalog.json`.

  ```powershell
  $env:MOTION_PROMPT_BASE = 'C:/path/to/motion-prompt/api/v1'
  ```

- `--refresh` tries the source before the disk cache. Cached files can still be used as a fallback. For exit code 3, check the source or use a local copy. Without usable data, report the failure.
- Exit code 1 means an ID, pack or file could not be found. Check the ID or use `search` for candidates. Exit code 2 means the command or arguments need correction.
- Without Node.js, browse the [static API](https://showheyohtaki.github.io/motion-prompt/api/v1/en/catalog.tsv) with an HTTP client. The English index is `en/catalog.tsv`, the Japanese index is `ja/catalog.tsv`, and examples are `en/e/012.txt` for the element, `en/p/012.txt` for the prompt and `kit/motion.js` for its kit.

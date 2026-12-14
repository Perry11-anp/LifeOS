# Motion Prompt CLI

The catalog pairs IDs such as `#012` with specs, Canvas 2D samples and [live demos](https://showheyohtaki.github.io/motion-prompt/). The demo URL ends in `#ID`. Run the [CLI](../scripts/motion-prompt.mjs) with Node.js 18 or newer. Use this command from the LifeOS root to see its options.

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

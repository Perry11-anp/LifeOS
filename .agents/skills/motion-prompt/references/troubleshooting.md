# Data sources and errors

- Use `info` to check the source. The CLI uses `MOTION_PROMPT_BASE` when set, otherwise an upstream `api/v1` folder when present. The default remote sources are the public site and the GitHub raw API. For offline use in PowerShell, point the CLI at a local copy containing `catalog.json`.

  ```powershell
  $env:MOTION_PROMPT_BASE = 'C:/path/to/motion-prompt/api/v1'
  ```

- `--refresh` tries the source before the disk cache. Cached files can still be used as a fallback. For exit code 3, check the source or use a local copy. Without usable data, report the failure.
- Exit code 1 means an ID, pack or file could not be found. Check the ID or use `search` for candidates. Exit code 2 means the command or arguments need correction.
- Without Node.js, browse the [static API](https://showheyohtaki.github.io/motion-prompt/api/v1/en/catalog.tsv) with an HTTP client. The English index is `en/catalog.tsv`, the Japanese index is `ja/catalog.tsv`, and examples are `en/e/012.txt` for the element, `en/p/012.txt` for the prompt and `kit/motion.js` for its kit.

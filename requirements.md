# Runtime dependency notes

[Original requirements.txt](requirements.txt) · [简体中文](requirements.zh-CN.md)

> This is a readable Markdown rendering of the notes in requirements.txt. The original TXT remains the dependency-file input for tooling.

## Runtime

- No required third-party runtime dependencies.

## Vista/WMC compatibility target

- Use Python 3.6.x, the last practical Python 3 line for Windows Vista-era systems.
- Keep `ffmpeg.exe` beside the proxy or set `ffmpeg_path` in `config.json`.

## Optional Windows Service support

Only if a compatible pywin32 wheel is available for the machine/newer Python:

- `pywin32`

## Current integrated RC2 setup

The legacy notes above describe the core proxy's Vista-era target. The current integrated launcher and EPG tools require Python 3.9 or newer. See [RC2 notes](docs/RC2.md) for the current setup and compatibility limitations.

# FishTTS - Fish Audio Text-to-Speech

Text-to-speech synthesis using the [Fish Audio](https://fish.audio) API via [fish-audio-sdk](https://pypi.org/project/fish-audio-sdk/).

## Description

The `FishTTS` module provides text-to-speech for osysHome. It converts text to MP3 with MD5-based caching to avoid redundant API calls.

## Main Features

- Text-to-Speech via Fish Audio API
- Model selection (`s3-pro-free`, `s3-pro`, …)
- Voice dropdown: your voices + public Voice Library
- Language for text normalization
- Speech speed control
- Audio caching (MD5 of model + voice + language + speed + text)

## Admin Panel

Configure:

- API Key
- Model
- Voice (loaded from API after the key is saved)
- Language
- Speed

## Configuration

| Parameter  | Description                         | Default       |
|------------|-------------------------------------|---------------|
| `api_key`  | Fish Audio API key                  | `""`          |
| `model`    | TTS model                           | `s3-pro-free` |
| `voice`    | Voice ID (`reference_id`)           | `""`          |
| `language` | BCP-47 for normalization            | `ru`          |
| `speed`    | Speech speed multiplier             | `1.0`         |
| `volume`   | Prosody volume (−20…20)             | `0.0`         |

## Usage

```python
callPluginFunction("FishTTS", "say", {
    "message": "Hello, this is a test",
    "level": 0
})
```

Or system `say("text")` when the plugin is enabled with action `say`.

## Requirements

```bash
pip install fish-audio-sdk
```

## Version

Current version: **0.2**

## Category

App

## Actions

- `say` — Synthesize and play speech

## Author

osysHome Team

## License

See the main osysHome project license

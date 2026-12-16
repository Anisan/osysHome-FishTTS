# FishTTS - Синтез речи Fish Audio

Синтез речи через API [Fish Audio](https://fish.audio) и SDK [fish-audio-sdk](https://pypi.org/project/fish-audio-sdk/).

## Описание

Модуль `FishTTS` озвучивает текст для osysHome. Результат сохраняется в MP3-кэш по MD5, чтобы не дергать API повторно.

## Основные возможности

- Синтез речи через Fish Audio API
- Выбор модели (`s3-pro-free`, `s3-pro`, …)
- Список голосов: свои + публичная Voice Library
- Язык для нормализации текста
- Скорость речи
- Кэширование аудио

## Панель администратора

Настройки:

- API Key
- Model
- Voice (подгружается после сохранения ключа)
- Language
- Speed

## Конфигурация

| Параметр   | Описание                         | По умолчанию  |
|------------|----------------------------------|---------------|
| `api_key`  | API-ключ Fish Audio              | `""`          |
| `model`    | Модель TTS                       | `s3-pro-free` |
| `voice`    | ID голоса (`reference_id`)       | `""`          |
| `language` | BCP-47 для нормализации          | `ru`          |
| `speed`    | Множитель скорости речи          | `1.0`         |
| `volume`   | Громкость prosody (−20…20)       | `0.0`         |

## Использование

```python
callPluginFunction("FishTTS", "say", {
    "message": "Привет, это тест",
    "level": 0
})
```

Или системный `say("текст")`, если плагин включён с action `say`.

## Установка

```bash
pip install fish-audio-sdk
```

## Версия

Текущая версия: **0.2**

## Категория

App

## Actions

- `say` — синтез и воспроизведение

## Автор

osysHome Team

## Лицензия

См. лицензию основного проекта osysHome

"""Загрузка списка голосов Fish Audio для админ-формы."""
from __future__ import annotations

import hashlib
import logging
from typing import Optional

from app.extensions import cache

logger = logging.getLogger(__name__)

# Свои: до 20 страниц × 50; публичные: до 10 × 50 (лимит paging API ~1000)
_OWN_MAX_PAGES = 20
_PUBLIC_MAX_PAGES = 10
_PAGE_SIZE = 50
_CACHE_TTL_SEC = 3600  # 1 час
_CACHE_PREFIX = "FishTTS:voices:"


def load_voice_choices(
    api_key: str,
    language: Optional[str] = None,
    current_voice: Optional[str] = None,
) -> list[tuple[str, str]]:
    """Собрать choices для SelectField: свои + публичные голоса.

    Список голосов кэшируется в памяти через Flask-Caching на 1 час
    (ключ: api_key + language).

    Returns:
        Список ``(id, label)``. При ошибке/без ключа — placeholder
        и при необходимости текущий сохранённый голос.
    """
    placeholder = [("", "— сохраните API Key и обновите —")]

    if not api_key:
        choices = list(placeholder)
        if current_voice:
            choices.append((current_voice, f"[Saved] {current_voice}"))
        return choices

    try:
        from fishaudio import FishAudio  # noqa: F401
    except ImportError:
        logger.warning("fish-audio-sdk не установлен")
        choices = [("", "— установите fish-audio-sdk —")]
        if current_voice:
            choices.append((current_voice, f"[Saved] {current_voice}"))
        return choices

    lang_filter = language if language and language not in ("", "auto") else None
    by_id = _load_voices_cached(api_key, lang_filter)

    if not by_id:
        choices = list(placeholder)
        if current_voice:
            choices.append((current_voice, f"[Saved] {current_voice}"))
        return choices

    # Сортировка: сначала My, потом Public, внутри по подписи
    items = sorted(
        by_id.items(),
        key=lambda x: (0 if x[1].startswith("[My]") else 1, x[1].lower()),
    )
    choices = list(items)

    if current_voice and current_voice not in by_id:
        choices.insert(0, (current_voice, f"[Saved] {current_voice}"))
    elif not current_voice:
        choices.insert(0, ("", "— выберите голос —"))

    return choices


def voice_cache_key(api_key: str, language: Optional[str] = None) -> str:
    """Ключ Flask-Caching для списка голосов."""
    lang = language if language and language not in ("", "auto") else ""
    digest = hashlib.md5(f"{api_key}|{lang}".encode("utf-8")).hexdigest()
    return f"{_CACHE_PREFIX}{digest}"


def invalidate_voice_cache(
    api_key: Optional[str] = None, language: Optional[str] = None
) -> None:
    """Сбросить кэш списка голосов (по ключу или все FishTTS:voices:*)."""
    if api_key:
        cache.delete(voice_cache_key(api_key, language))
        return
    # без api_key — удалить известные ключи нельзя у SimpleCache по маске;
    # clear() слишком широкий, поэтому вызывающий передаёт api_key
    logger.debug("invalidate_voice_cache без api_key — пропуск")


def _load_voices_cached(api_key: str, language: Optional[str]) -> dict[str, str]:
    """Прочитать список из Flask-Caching или запросить API и сохранить."""
    key = voice_cache_key(api_key, language)
    cached = cache.get(key)
    if isinstance(cached, dict) and cached:
        logger.debug("Голоса FishTTS из памяти (n=%d)", len(cached))
        return {str(k): str(v) for k, v in cached.items()}

    by_id = _fetch_voices_from_api(api_key, language)
    if by_id:
        try:
            cache.set(key, by_id, timeout=_CACHE_TTL_SEC)
            logger.debug("Список голосов FishTTS в память (%d, ttl=%ds)", len(by_id), _CACHE_TTL_SEC)
        except Exception as e:
            logger.warning("Не удалось сохранить кэш голосов: %s", e)
    return by_id


def _fetch_voices_from_api(api_key: str, language: Optional[str]) -> dict[str, str]:
    """Запрос своих + публичных голосов у Fish Audio."""
    from fishaudio import FishAudio

    by_id: dict[str, str] = {}
    try:
        client = FishAudio(api_key=api_key)

        for voice in _iter_voices(
            client,
            self_only=True,
            max_pages=_OWN_MAX_PAGES,
            language=language,
        ):
            vid = getattr(voice, "id", None)
            if not vid:
                continue
            title = getattr(voice, "title", None) or vid
            by_id[vid] = f"[My] {title} ({vid})"

        for voice in _iter_voices(
            client,
            self_only=False,
            max_pages=_PUBLIC_MAX_PAGES,
            language=language,
            sort_by="task_count",
        ):
            vid = getattr(voice, "id", None)
            if not vid or vid in by_id:
                continue
            title = getattr(voice, "title", None) or vid
            by_id[vid] = f"[Public] {title} ({vid})"

    except Exception as e:
        logger.warning("Не удалось загрузить голоса Fish Audio: %s", e)

    return by_id


def _iter_voices(client, *, self_only: bool, max_pages: int, language=None, sort_by=None):
    """Пагинация voices.list до max_pages или пока has_more."""
    kwargs: dict = {
        "self_only": self_only,
        "page_size": _PAGE_SIZE,
    }
    if language:
        kwargs["language"] = language
    if sort_by:
        kwargs["sort_by"] = sort_by

    for page_number in range(1, max_pages + 1):
        page = client.voices.list(page_number=page_number, **kwargs)
        items = getattr(page, "items", None) or []
        for voice in items:
            yield voice
        has_more = getattr(page, "has_more", None)
        if has_more is False:
            break
        if not items:
            break

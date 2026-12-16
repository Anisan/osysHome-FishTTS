"""Загрузка списка голосов Fish Audio для админ-формы."""
from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Свои: до 20 страниц × 50; публичные: до 10 × 50 (лимит paging API ~1000)
_OWN_MAX_PAGES = 20
_PUBLIC_MAX_PAGES = 10
_PAGE_SIZE = 50


def load_voice_choices(
    api_key: str,
    language: Optional[str] = None,
    current_voice: Optional[str] = None,
) -> list[tuple[str, str]]:
    """Собрать choices для SelectField: свои + публичные голоса.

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
        from fishaudio import FishAudio
    except ImportError:
        logger.warning("fish-audio-sdk не установлен")
        choices = [("", "— установите fish-audio-sdk —")]
        if current_voice:
            choices.append((current_voice, f"[Saved] {current_voice}"))
        return choices

    by_id: dict[str, str] = {}
    lang_filter = language if language and language not in ("", "auto") else None

    try:
        client = FishAudio(api_key=api_key)

        # Свои голоса — приоритет при дедупе
        for voice in _iter_voices(
            client,
            self_only=True,
            max_pages=_OWN_MAX_PAGES,
            language=lang_filter,
        ):
            vid = getattr(voice, "id", None)
            if not vid:
                continue
            title = getattr(voice, "title", None) or vid
            by_id[vid] = f"[My] {title} ({vid})"

        # Публичная библиотека (популярные первыми)
        for voice in _iter_voices(
            client,
            self_only=False,
            max_pages=_PUBLIC_MAX_PAGES,
            language=lang_filter,
            sort_by="task_count",
        ):
            vid = getattr(voice, "id", None)
            if not vid or vid in by_id:
                continue
            title = getattr(voice, "title", None) or vid
            by_id[vid] = f"[Public] {title} ({vid})"

    except Exception as e:
        logger.warning("Не удалось загрузить голоса Fish Audio: %s", e)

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

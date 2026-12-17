import os
import hashlib
import time
from flask import send_file, abort, jsonify, request
from flask_wtf.csrf import validate_csrf
from app.authentication.handlers import handle_admin_required
from app.core.main.BasePlugin import BasePlugin
from plugins.FishTTS.forms.SettingForms import SettingsForm
from plugins.FishTTS.services.voices import load_voice_choices, invalidate_voice_cache
from app.core.lib.common import playSound
from app.core.lib.cache import saveToCache, findInCache, clearCache

_PREVIEW_FILE = "admin_preview.mp3"
# SDK по умолчанию 240 с на каждый wait (между чанками); free-tier часто медленнее
_DEFAULT_TTS_TIMEOUT = 600.0


class FishTTS(BasePlugin):

    def __init__(self, app):
        super().__init__(app, __name__)
        self.title = "FishTTS"
        self.description = "Text-to-Speech synthesis using Fish Audio API"
        self.category = "App"
        self.version = "0.2"
        self.actions = ["say"]

    def initialization(self):
        pass

    def route_preview(self):
        """Отдача тестового MP3 только для админки (браузер)."""

        @self.blueprint.route("/FishTTS/preview.mp3", methods=["GET"])
        @handle_admin_required
        def fish_tts_preview():
            path = findInCache(_PREVIEW_FILE, self.name, False)
            if not path or not os.path.isfile(path) or os.path.getsize(path) == 0:
                abort(404)
            return send_file(path, mimetype="audio/mpeg")

    def route_test_voice(self):
        """AJAX-тест голоса по полям формы (без перезагрузки и без save)."""

        @self.blueprint.route("/FishTTS/test_voice", methods=["POST"])
        @handle_admin_required
        def fish_tts_test_voice():
            try:
                validate_csrf(
                    request.form.get("csrf_token")
                    or request.headers.get("X-CSRFToken")
                )
            except Exception:
                return jsonify(ok=False, error="CSRF error"), 400

            try:
                speed = float(request.form.get("speed") or 1.0)
            except (TypeError, ValueError):
                speed = 1.0
            try:
                vol_raw = request.form.get("volume")
                volume = float(vol_raw) if vol_raw not in (None, "") else 0.0
            except (TypeError, ValueError):
                volume = 0.0
            try:
                to_raw = request.form.get("timeout")
                timeout = (
                    float(to_raw)
                    if to_raw not in (None, "")
                    else self._tts_timeout()
                )
            except (TypeError, ValueError):
                timeout = self._tts_timeout()

            msg, status_type, url = self._test_voice_preview(
                api_key=request.form.get("api_key") or "",
                model=request.form.get("model") or "s3-pro-free",
                voice=request.form.get("voice") or "",
                language=request.form.get("language") or "",
                speed=speed,
                volume=volume,
                timeout=timeout,
            )
            if url:
                return jsonify(ok=True, message=msg, preview_url=url)
            code = 400 if status_type == "danger" else 500
            return jsonify(ok=False, error=msg), code

    def admin(self, request):
        settings = SettingsForm()
        api_key = self.config.get("api_key", "")
        current_voice = self.config.get("voice", "")
        language = self.config.get("language", "ru")

        status = None
        status_type = "info"

        if request.method == "POST":
            api_key_form = request.form.get("api_key") or api_key
            language_form = request.form.get("language", language)
            voice_form = request.form.get("voice") or current_voice
            settings.voice.choices = load_voice_choices(
                api_key_form,
                language=language_form,
                current_voice=voice_form,
            )
        else:
            settings.voice.choices = load_voice_choices(
                api_key,
                language=language,
                current_voice=current_voice,
            )

        if request.method == "GET":
            settings.api_key.data = api_key
            settings.model.data = self.config.get("model", "s3-pro-free")
            settings.voice.data = current_voice
            settings.language.data = language
            settings.speed.data = float(self.config.get("speed", 1.0))
            settings.volume.data = float(self.config.get("volume", 0.0))
            settings.timeout.data = float(
                self.config.get("timeout", _DEFAULT_TTS_TIMEOUT)
            )
        else:
            action = request.form.get("action", "save")
            if action == "clear_cache":
                # очистка кэша без сохранения настроек; CSRF через форму
                try:
                    validate_csrf(request.form.get("csrf_token"))
                    form_key = request.form.get("api_key", api_key)
                    form_lang = request.form.get("language", language)
                    status, status_type = self._clear_audio_cache(
                        api_key=form_key, language=form_lang
                    )
                except Exception as e:
                    self.logger.warning("Очистка кэша: %s", e)
                    status = f"Ошибка очистки кэша: {e}"
                    status_type = "danger"
                # оставить значения формы как в POST (без сохранения)
                settings.api_key.data = request.form.get("api_key", api_key)
                settings.model.data = request.form.get(
                    "model", self.config.get("model", "s3-pro-free")
                )
                settings.voice.data = request.form.get("voice", current_voice)
                settings.language.data = request.form.get("language", language)
                try:
                    settings.speed.data = float(
                        request.form.get("speed") or self.config.get("speed", 1.0)
                    )
                except (TypeError, ValueError):
                    settings.speed.data = 1.0
                try:
                    settings.volume.data = float(
                        request.form.get("volume")
                        if request.form.get("volume") not in (None, "")
                        else self.config.get("volume", 0.0)
                    )
                except (TypeError, ValueError):
                    settings.volume.data = 0.0
                try:
                    settings.timeout.data = float(
                        request.form.get("timeout")
                        if request.form.get("timeout") not in (None, "")
                        else self.config.get("timeout", _DEFAULT_TTS_TIMEOUT)
                    )
                except (TypeError, ValueError):
                    settings.timeout.data = _DEFAULT_TTS_TIMEOUT
                settings.voice.choices = load_voice_choices(
                    settings.api_key.data or api_key,
                    language=settings.language.data or language,
                    current_voice=settings.voice.data or current_voice,
                )
            elif settings.validate_on_submit():
                self.config["api_key"] = settings.api_key.data
                self.config["model"] = settings.model.data
                self.config["voice"] = settings.voice.data
                self.config["language"] = settings.language.data or ""
                self.config["speed"] = float(settings.speed.data or 1.0)
                self.config["volume"] = float(
                    settings.volume.data
                    if settings.volume.data is not None
                    else 0.0
                )
                self.config["timeout"] = float(
                    settings.timeout.data
                    if settings.timeout.data is not None
                    else _DEFAULT_TTS_TIMEOUT
                )
                self.saveConfig()
                settings.voice.choices = load_voice_choices(
                    self.config["api_key"],
                    language=self.config.get("language") or None,
                    current_voice=self.config.get("voice"),
                )
                settings.voice.data = self.config.get("voice", "")
                status = "Settings saved"
                status_type = "success"

        content = {
            "form": settings,
            "status": status,
            "status_type": status_type,
        }
        return self.render("main_ftts.html", content)

    def _clear_audio_cache(self, api_key: str = "", language: str = ""):
        """Удалить файловый кэш аудио и in-memory список голосов."""
        from app.core.lib.cache import getCacheDir

        if api_key:
            invalidate_voice_cache(api_key, language or None)
            # также сброс без фильтра языка
            if language:
                invalidate_voice_cache(api_key, None)

        cache_dir = os.path.join(getCacheDir(), self.name)
        had_files = os.path.isdir(cache_dir)
        if had_files:
            clearCache(self.name)
        return "Кэш FishTTS очищен", "success"

    def _test_voice_preview(
        self, *, api_key, model, voice, language, speed, volume, timeout=None
    ):
        """Синтез в кэш и URL для <audio> в админке (не через say/playSound)."""
        if not api_key:
            return "API Key не задан", "danger", None
        if not voice:
            return "Выберите голос", "danger", None

        lang = (language or "ru").lower()
        if lang.startswith("ru"):
            message = "Проверка голоса Fish Audio."
        else:
            message = "Fish Audio voice test."

        audio_data = self._synthesize(
            message,
            api_key=api_key,
            model=model,
            voice=voice,
            language=language or None,
            speed=speed,
            volume=volume,
            timeout=timeout,
        )
        if not audio_data:
            return "Ошибка синтеза — смотрите лог FishTTS", "danger", None

        saveToCache(_PREVIEW_FILE, audio_data, self.name, False)
        url = f"/FishTTS/preview.mp3?t={int(time.time())}"
        return f"Превью готово (voice={voice})", "success", url

    def _tts_timeout(self) -> float:
        """Таймаут HTTP/read для Fish Audio (сек.)."""
        try:
            return float(self.config.get("timeout", _DEFAULT_TTS_TIMEOUT))
        except (TypeError, ValueError):
            return _DEFAULT_TTS_TIMEOUT

    def _synthesize(
        self,
        message,
        *,
        api_key,
        model,
        voice,
        language,
        speed,
        volume,
        timeout=None,
    ):
        """Запрос к Fish Audio TTS. Возвращает bytes или None."""
        try:
            from fishaudio import FishAudio, TTSConfig
            from fishaudio.types import Prosody
        except ImportError:
            self.logger.error(
                "fish-audio-sdk не установлен. Выполните: pip install fish-audio-sdk"
            )
            return None

        if timeout is None:
            timeout = self._tts_timeout()
        else:
            try:
                timeout = float(timeout)
            except (TypeError, ValueError):
                timeout = self._tts_timeout()
        try:
            client = FishAudio(api_key=api_key, timeout=timeout)
            kwargs = {
                "text": message,
                "format": "mp3",
                "model": model,
                "reference_id": voice,
                "speed": speed,
                "latency": "balanced",
                "config": TTSConfig(prosody=Prosody(speed=speed, volume=volume)),
                "request_options": {"timeout": timeout},
            }
            if language:
                kwargs["language"] = language
            audio_data = client.tts.convert(**kwargs)
            if not audio_data:
                self.logger.error("FishTTS: пустой ответ TTS")
                return None
            return audio_data
        except Exception as e:
            self.logger.exception(f"{type(e).__name__}: {e}")
            return None

    def say(self, message, level=0, args=None):
        """Синтез и воспроизведение через playSound. Возвращает True при успехе."""
        from app.core.lib.common import destination_matches

        if not destination_matches(args, self.name, "house", "speakers", "home"):
            return False

        api_key = self.config.get("api_key", "")
        voice = self.config.get("voice", "")
        if not api_key:
            self.logger.error("FishTTS: не задан API Key")
            return False
        if not voice:
            self.logger.error("FishTTS: не выбран голос (voice)")
            return False

        model = self.config.get("model", "s3-pro-free")
        language = self.config.get("language", "ru") or None
        try:
            speed = float(self.config.get("speed", 1.0))
        except (TypeError, ValueError):
            speed = 1.0
        try:
            volume = float(self.config.get("volume", 0.0))
        except (TypeError, ValueError):
            volume = 0.0

        cache_key = f"{model}_{voice}_{language or 'auto'}_{speed}_{volume}_{message}"
        hash_name = hashlib.md5(cache_key.encode("utf-8")).hexdigest()
        file_name = hash_name + ".mp3"

        cached_file_name = findInCache(file_name, self.name, True)

        if not cached_file_name or os.path.getsize(cached_file_name) == 0:
            audio_data = self._synthesize(
                message,
                api_key=api_key,
                model=model,
                voice=voice,
                language=language,
                speed=speed,
                volume=volume,
            )
            if not audio_data:
                return False
            res = saveToCache(file_name, audio_data, self.name, True)
            self.logger.debug(f"Аудио сохранено в кэш: {res}")

        cached_file_name = findInCache(file_name, self.name, True)
        if cached_file_name and os.path.getsize(cached_file_name) > 0:
            playSound(cached_file_name, level, args)
            return True
        return False

from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, SelectField, FloatField
from wtforms.validators import DataRequired, Optional, NumberRange


MODEL_CHOICES = [
    ("s3-pro-free", "s3-pro-free — free tier"),
    ("s3-pro", "s3-pro"),
    ("s2.1-pro-free", "s2.1-pro-free — free tier"),
    ("s2.1-pro", "s2.1-pro"),
    ("s2-pro", "s2-pro"),
    ("s1", "s1"),
    ("drama-3", "drama-3"),
]

LANGUAGE_CHOICES = [
    ("ru", "Russian (ru)"),
    ("en", "English (en)"),
    ("de", "German (de)"),
    ("fr", "French (fr)"),
    ("es", "Spanish (es)"),
    ("it", "Italian (it)"),
    ("pt", "Portuguese (pt)"),
    ("zh-CN", "Chinese Simplified (zh-CN)"),
    ("ja", "Japanese (ja)"),
    ("uk", "Ukrainian (uk)"),
    ("pl", "Polish (pl)"),
    ("", "Auto-detect"),
]


class SettingsForm(FlaskForm):
    api_key = StringField("API Key", validators=[DataRequired()])
    model = SelectField(
        "Model",
        validators=[DataRequired()],
        choices=MODEL_CHOICES,
    )
    voice = SelectField(
        "Voice",
        validators=[Optional()],  # сначала сохраняют API Key, затем выбирают голос
        choices=[],  # заполняется в admin()
    )
    language = SelectField(
        "Language",
        validators=[Optional()],
        choices=LANGUAGE_CHOICES,
    )
    speed = FloatField(
        "Speed",
        validators=[Optional(), NumberRange(min=0.5, max=2.0)],
        default=1.0,
    )
    volume = FloatField(
        "Volume",
        validators=[Optional(), NumberRange(min=-20.0, max=20.0)],
        default=0.0,
    )
    timeout = FloatField(
        "Timeout (sec)",
        validators=[Optional(), NumberRange(min=30.0, max=1800.0)],
        default=600.0,
    )
    submit = SubmitField("Submit")

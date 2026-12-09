import base64
import binascii
import re

from django import forms
from django.utils import timezone

from .models import Meet, UserProfile
from .timetable import DAYS, class_catalogue, local_start, room_keys, scheduled_classes, timetable


class SlotForm(forms.Form):
    date = forms.DateField(input_formats=['%Y-%m-%d'])
    window = forms.ChoiceField(choices=Meet.Window.choices)

    def clean_date(self):
        date = self.cleaned_data['date']
        if date.weekday() >= len(DAYS):
            raise forms.ValidationError('Choose a day from Monday through Saturday.')
        return date


class CreateMeetForm(SlotForm):
    title = forms.CharField(max_length=100)
    topic = forms.ChoiceField(choices=Meet.Topic.choices)
    join_mode = forms.ChoiceField(choices=Meet.JoinMode.choices)
    room = forms.CharField(max_length=140)

    def clean_room(self):
        room = self.cleaned_data['room']
        data = timetable()
        if room not in data['academic'] and room not in data['casual']:
            raise forms.ValidationError('Select a room or casual spot from the list.')
        return room

    def clean(self):
        cleaned = super().clean()
        date, window, room = (cleaned.get(field) for field in ('date', 'window', 'room'))
        if date and window:
            if local_start(date, window) <= timezone.now():
                self.add_error('date', 'Choose a time slot that has yet to start.')
            elif room in timetable()['academic']:
                occupied = scheduled_classes(date, window)
                if any(key in occupied for key in room_keys(room)):
                    self.add_error('room', 'A class is scheduled in that room during this time.')
        return cleaned


BANNER_PRESETS = [
    ('preset:emerald', 'Emerald'),
    ('preset:midnight', 'Midnight'),
    ('preset:violet', 'Violet'),
    ('preset:sunset', 'Sunset'),
]
PRESET_VALUES = {value for value, _ in BANNER_PRESETS}
DEFAULT_BANNER = 'preset:emerald'

# Uploaded images are resized in the browser and stored as data URLs in the existing text columns.
DATA_IMAGE_RE = re.compile(r'^data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/]+={0,2})$')
MAX_AVATAR_CHARS = 400_000
MAX_BANNER_CHARS = 1_200_000


def is_valid_image_data_url(value, max_chars):
    """True only for a small, well-formed base64 JPEG/PNG/WebP data URL (magic bytes checked)."""
    if not value or len(value) > max_chars:
        return False
    match = DATA_IMAGE_RE.match(value)
    if not match:
        return False
    try:
        raw = base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError):
        return False
    kind = match.group(1)
    if kind == 'jpeg':
        return raw[:3] == b'\xff\xd8\xff'
    if kind == 'png':
        return raw[:8] == b'\x89PNG\r\n\x1a\n'
    return raw[:4] == b'RIFF' and raw[8:12] == b'WEBP'


def banner_parts(value):
    """Split a stored banner value into (preset_name, image_data_url) for templates; always safe to render."""
    value = value or DEFAULT_BANNER
    if value in PRESET_VALUES:
        return value[len('preset:'):], ''
    if is_valid_image_data_url(value, MAX_BANNER_CHARS):
        return '', value
    return DEFAULT_BANNER[len('preset:'):], ''


class ProfileForm(forms.ModelForm):
    """Edit form for the signed-in user's own profile page."""

    avatar_url = forms.CharField(required=False, widget=forms.HiddenInput)
    banner_url = forms.CharField(required=False, widget=forms.HiddenInput)
    interests = forms.CharField(
        required=False,
        max_length=300,
        help_text='Pisahkan dengan koma, mis. WebDev, AI, Musik',
    )
    enrolled_classes = forms.MultipleChoiceField(required=False)

    class Meta:
        model = UserProfile
        fields = [
            'display_name', 'avatar_url', 'banner_url', 'bio', 'custom_status', 'npm', 'major', 'semester', 'location',
            'github_handle', 'instagram_handle', 'steam_handle', 'whatsapp', 'line_id', 'website_url',
            'enrolled_classes', 'interests',
        ]
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['enrolled_classes'].choices = [(label, label) for label in class_catalogue()]
        if self.instance and self.instance.pk:
            self.initial['interests'] = ', '.join(self.instance.interests or [])
            preset, image = banner_parts(self.instance.banner_url)
            self.initial['banner_url'] = image or f'preset:{preset}'
        for name in ('display_name', 'major', 'semester', 'location', 'custom_status', 'npm',
                     'github_handle', 'instagram_handle', 'steam_handle', 'whatsapp', 'line_id', 'website_url'):
            self.fields[name].widget.attrs.setdefault('class', 'input-txt')
        self.fields['semester'].widget.attrs.update({'min': 1, 'max': 14, 'placeholder': 'Contoh: 3'})
        self.fields['bio'].widget.attrs.setdefault('class', 'profile-textarea')
        self.fields['interests'].widget.attrs.setdefault('class', 'input-txt')
        self.fields['avatar_url'].widget.attrs['id'] = 'avatarValue'
        self.fields['banner_url'].widget.attrs['id'] = 'bannerValue'

    def save(self, commit=True):
        obj = super().save(commit=False)
        if 'semester' in self.changed_data or (obj.semester and not obj.semester_updated_at):
            from django.utils import timezone
            obj.semester_updated_at = timezone.localdate()
        if commit:
            obj.save()
        return obj

    def clean_display_name(self):
        return self.cleaned_data['display_name'].strip()

    def clean_avatar_url(self):
        value = (self.cleaned_data.get('avatar_url') or '').strip()
        if not value:
            return ''
        if value.startswith('data:'):
            if not is_valid_image_data_url(value, MAX_AVATAR_CHARS):
                raise forms.ValidationError('Foto profil harus berupa gambar JPG, PNG, atau WebP yang valid.')
            return value
        if value.lower().startswith(('http://', 'https://')) and len(value) <= 500:
            return value
        raise forms.ValidationError('Unggah gambar, atau gunakan link yang diawali http:// atau https://')

    def clean_banner_url(self):
        value = (self.cleaned_data.get('banner_url') or '').strip()
        if not value:
            return DEFAULT_BANNER
        if value in PRESET_VALUES:
            return value
        if is_valid_image_data_url(value, MAX_BANNER_CHARS):
            return value
        raise forms.ValidationError('Banner harus berupa gambar JPG, PNG, atau WebP yang valid.')

    def clean_interests(self):
        seen, items = set(), []
        for raw in (self.cleaned_data.get('interests') or '').split(','):
            item = raw.strip()[:40]
            if item and item.casefold() not in seen:
                seen.add(item.casefold())
                items.append(item)
        return items[:12]

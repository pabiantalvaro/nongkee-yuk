from django import forms
from django.contrib import admin
from django.contrib.admin.widgets import FilteredSelectMultiple
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

from .models import BlogPost, ChatMessage, Friendship, Meet, Participation, RoomUse, UserProfile
from .timetable import class_catalogue


class UserProfileForm(forms.ModelForm):
    """Profil dengan pilihan kelas dari jadwal SLCM dan minat sebagai teks biasa."""

    enrolled_classes = forms.MultipleChoiceField(
        label='Kelas yang diambil',
        required=False,
        widget=FilteredSelectMultiple('kelas', is_stacked=False),
        help_text='Pilih dari jadwal kuliah semester ini (meets/data/timetable.json).',
    )
    interests = forms.CharField(
        label='Minat',
        required=False,
        help_text='Pisahkan dengan koma, misalnya: WebDev, AI / ML, Musik',
    )

    class Meta:
        model = UserProfile
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        current = list(self.instance.enrolled_classes or []) if self.instance.pk else []
        labels = list(class_catalogue())
        # Kelas lama yang sudah tidak ada di jadwal tetap ditampilkan agar tidak hilang diam-diam.
        choices = [(label, label) for label in labels]
        choices += [(label, f'{label} (tidak ada di jadwal)') for label in current if label not in labels]
        self.fields['enrolled_classes'].choices = choices
        self.initial['enrolled_classes'] = current
        self.initial['interests'] = ', '.join(self.instance.interests or []) if self.instance.pk else ''

    def clean_interests(self):
        raw = self.cleaned_data.get('interests') or ''
        seen, result = set(), []
        for item in (part.strip() for part in raw.split(',')):
            if item and item.casefold() not in seen:
                seen.add(item.casefold())
                result.append(item)
        return result


PROFILE_FIELDSETS = (
    ('Identitas', {'fields': ('display_name', 'npm', 'major', 'location', 'bio')}),
    ('Kelas dan minat', {'fields': ('enrolled_classes', 'interests')}),
    ('Kontak', {'fields': ('whatsapp', 'line_id', 'instagram_handle', 'github_handle', 'steam_handle', 'website_url')}),
    ('Tampilan', {'classes': ('collapse',), 'fields': ('custom_status', 'status_icon', 'avatar_url', 'banner_url')}),
)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    form = UserProfileForm
    list_display = ('user', 'display_name', 'major', 'class_count', 'interest_list')
    search_fields = ('user__username', 'display_name', 'npm')
    list_filter = ('major',)
    autocomplete_fields = ('user',)
    fieldsets = (('Akun', {'fields': ('user',)}),) + PROFILE_FIELDSETS

    @admin.display(description='Jumlah kelas')
    def class_count(self, obj):
        return len(obj.enrolled_classes or [])

    @admin.display(description='Minat')
    def interest_list(self, obj):
        return ', '.join(obj.interests or [])


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    form = UserProfileForm
    can_delete = False
    verbose_name_plural = 'Profil nongkee'
    fieldsets = PROFILE_FIELDSETS


User = get_user_model()
admin.site.unregister(User)


@admin.register(User)
class NongkeeUserAdmin(UserAdmin):
    inlines = (UserProfileInline,)


class ParticipationInline(admin.TabularInline):
    model = Participation
    extra = 0
    autocomplete_fields = ('user',)


@admin.register(Meet)
class MeetAdmin(admin.ModelAdmin):
    list_display = ('title', 'topic', 'date', 'window', 'room', 'host', 'join_mode', 'participant_count')
    list_filter = ('topic', 'join_mode', 'window', 'date')
    search_fields = ('title', 'room', 'host__username')
    date_hierarchy = 'date'
    autocomplete_fields = ('host',)
    inlines = (ParticipationInline,)

    @admin.display(description='Peserta')
    def participant_count(self, obj):
        return obj.participants.filter(status=Participation.Status.JOINED).count()


@admin.register(Participation)
class ParticipationAdmin(admin.ModelAdmin):
    list_display = ('meet', 'user', 'status')
    list_filter = ('status',)
    search_fields = ('meet__title', 'user__username')
    autocomplete_fields = ('meet', 'user')


@admin.register(RoomUse)
class RoomUseAdmin(admin.ModelAdmin):
    list_display = ('room_key', 'date', 'window', 'meet')
    list_filter = ('window', 'date')
    search_fields = ('room_key', 'meet__title')


@admin.register(Friendship)
class FriendshipAdmin(admin.ModelAdmin):
    list_display = ('user', 'friend', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('user__username', 'friend__username')
    autocomplete_fields = ('user', 'friend')


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'created_at')
    search_fields = ('title', 'author__username')


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ('sender', 'meet', 'recipient', 'created_at')
    search_fields = ('sender__username', 'text')

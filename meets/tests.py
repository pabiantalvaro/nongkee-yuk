from unittest import mock
from datetime import date

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from .models import Friendship, Meet, RoomUse, UserProfile
from .siak import build_timetable, parse_siak
from .timetable import class_catalogue, room_options, timetable

User = get_user_model()


class FreeUntilAndScheduleTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='tester', password='password123')
        # Pick a Monday so timetable entries exist
        self.monday = date(2026, 12, 7)

    def test_room_options_includes_free_until_and_sorts_longest_free_first(self):
        options = room_options(self.monday, Meet.Window.MORNING, '', include_day=True)
        self.assertTrue(len(options) > 0)
        free_rooms = [r for r in options if not r['busy']]
        busy_rooms = [r for r in options if r['busy']]
        # Free rooms appear before busy rooms
        self.assertEqual(options[:len(free_rooms)], free_rooms)
        self.assertEqual(options[len(free_rooms):], busy_rooms)
        # Among free rooms, free_until is sorted descending ('' / end-of-day first)
        keys = [r.get('free_until') or '99:99' for r in free_rooms]
        self.assertEqual(keys, sorted(keys, reverse=True))
        # Each room includes daily timeline segments
        for room in options[:5]:
            self.assertIn('day', room)
            self.assertTrue(len(room['day']['segments']) > 0)

    def test_free_until_respects_later_nongkee_meet(self):
        # Pick a room that is free in MORNING and later free or occupied after 13:00
        options = room_options(self.monday, Meet.Window.MORNING, '')
        free_all_day = next((r for r in options if not r['busy'] and not r['free_until']), None)
        if not free_all_day:
            self.skipTest('No all-day free room on Monday in timetable')
        meet = Meet.objects.create(
            title='Afternoon Study',
            topic=Meet.Topic.STUDIES,
            date=self.monday,
            window=Meet.Window.EARLY_AFTERNOON,
            room=free_all_day['name'],
            host=self.user,
        )
        RoomUse.objects.create(
            meet=meet,
            room_key=free_all_day['name'],
            date=self.monday,
            window=Meet.Window.EARLY_AFTERNOON,
        )
        updated = room_options(self.monday, Meet.Window.MORNING, '', include_day=True)
        target = next(r for r in updated if r['name'] == free_all_day['name'])
        self.assertEqual(target['free_until'], '13:00')
        self.assertTrue(any(seg['kind'] == 'meet' for seg in target['day']['segments']))

    def test_rooms_options_endpoint_renders_summary_and_day_schedule(self):
        response = self.client.get(reverse('meets:room_options'), {
            'date': self.monday.isoformat(),
            'window': Meet.Window.MORNING,
            'building': 'new',
            'picker': '0',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Jadwal Senin')
        self.assertContains(response, 'ruang kosong pada')


class SiakImportTests(TestCase):
    SAMPLE_HTML = """
    <table>
      <tr><td colspan="6"><strong>CSGE601020</strong> - Dasar-Dasar Pemrograman 1 (4 SKS)</td></tr>
      <tr>
        <td>1</td><td>Kelas DDP1-A</td><td>40</td><td>1</td>
        <td><ul><li>Senin, 08:00-09:40 (A1.10 (Ged Baru))</li></ul></td>
        <td><ul><li>Dosen A</li></ul></td>
      </tr>
    </table>
    """

    def test_parse_and_build_timetable(self):
        classes, problems = parse_siak(self.SAMPLE_HTML)
        self.assertEqual(problems, [])
        self.assertEqual(len(classes), 1)
        self.assertEqual(classes[0]['room'], 'A1.10 (Ged Baru)')
        combined, bad = build_timetable([self.SAMPLE_HTML, self.SAMPLE_HTML], ['Kantin Fasilkom'])
        self.assertEqual(bad, [])
        self.assertEqual(len(combined['classes']), 1)
        self.assertEqual(combined['academic'], ['A1.10 (Ged Baru)'])
        self.assertEqual(combined['casual'], ['Kantin Fasilkom'])


class FriendDetailTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username='alice', email='alice@ui.ac.id', password='password123')
        self.bob = User.objects.create_user(username='bob', email='bob@ui.ac.id', password='password123')
        self.charlie = User.objects.create_user(username='charlie', password='password123')
        UserProfile.objects.create(
            user=self.bob,
            display_name='Bob Pacil',
            whatsapp='081234567890',
            line_id='bobline',
            instagram_handle='bob.ig',
            github_handle='bobdev',
            website_url='bob.dev',
        )
        Friendship.objects.create(user=self.alice, friend=self.bob, status=Friendship.Status.ACCEPTED)
        Friendship.objects.create(user=self.bob, friend=self.alice, status=Friendship.Status.ACCEPTED)

    def test_friend_can_view_contact_details(self):
        self.client.login(username='alice', password='password123')
        response = self.client.get(reverse('meets:friend_detail', args=[self.bob.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '081234567890')
        self.assertContains(response, 'https://wa.me/6281234567890')
        self.assertContains(response, 'bobline')
        self.assertContains(response, '@bob.ig')
        self.assertContains(response, 'bobdev')
        self.assertContains(response, 'https://bob.dev')
        self.assertContains(response, 'bob@ui.ac.id')
        # The viewer's own email must not be shown on a friend's profile.
        self.assertNotContains(response, 'alice@ui.ac.id')

    def test_non_friend_is_forbidden(self):
        self.client.login(username='charlie', password='password123')
        response = self.client.get(reverse('meets:friend_detail', args=[self.bob.pk]))
        self.assertEqual(response.status_code, 403)


class AdminTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser('boss', password='pass12345')
        self.client.force_login(self.admin)

    def test_nongkee_models_listed(self):
        response = self.client.get('/admin/')
        for name in ('Meets', 'User profiles', 'Friendships', 'Participations'):
            self.assertContains(response, name)

    def test_profile_saves_classes_and_interests(self):
        student = get_user_model().objects.create_user('ani', password='pass12345')
        label = next(iter(class_catalogue()))
        response = self.client.post('/admin/meets/userprofile/add/', {
            'user': student.pk,
            'display_name': 'Ani',
            'major': 'Ilmu Komputer',
            'enrolled_classes': [label],
            'interests': 'WebDev, AI / ML, webdev',
        })
        self.assertEqual(response.status_code, 302)
        profile = UserProfile.objects.get(user=student)
        self.assertEqual(profile.enrolled_classes, [label])
        self.assertEqual(profile.interests, ['WebDev', 'AI / ML'])

    def test_change_pages_load(self):
        meet = Meet.objects.create(title='Belajar', topic=Meet.Topic.WEB, date=date(2026, 12, 8),
                                   window=Meet.Window.MORNING, room='A6.10 (Ged Baru)', host=self.admin)
        UserProfile.objects.create(user=self.admin, enrolled_classes=['Kelas lama'], interests=['WebDev'])
        for url in (f'/admin/meets/meet/{meet.pk}/change/', f'/admin/auth/user/{self.admin.pk}/change/',
                    f'/admin/meets/userprofile/{self.admin.profile.pk}/change/'):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertContains(self.client.get(f'/admin/meets/userprofile/{self.admin.profile.pk}/change/'),
                            'Kelas lama (tidak ada di jadwal)')


class SignupTests(TestCase):
    def test_duplicate_submit_shows_error_instead_of_500(self):
        data = {'username': 'budi', 'password1': 'Rahasia!12345', 'password2': 'Rahasia!12345'}
        # Simulate the race: the username check passed, but another request inserted the row first.
        with mock.patch('django.contrib.auth.forms.UserCreationForm.save', side_effect=IntegrityError('duplicate key')):
            response = self.client.post('/signup/', data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Username ini sudah dipakai')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_signup_logs_in(self):
        response = self.client.post('/signup/', {'username': 'ani', 'password1': 'Rahasia!12345', 'password2': 'Rahasia!12345'})
        self.assertRedirects(response, '/', fetch_redirect_response=False)
        self.assertTrue(get_user_model().objects.filter(username='ani').exists())


class ProfilePageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='ben', email='ben@ui.ac.id', password='password123')

    def test_requires_login(self):
        response = self.client.get(reverse('meets:profile'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('meets:login'), response['Location'])

    def test_profile_page_renders_with_and_without_semester(self):
        # Regression: suggested classes used to slice the class catalogue dict and crash with KeyError.
        self.client.login(username='ben', password='password123')
        self.assertEqual(self.client.get(reverse('meets:profile')).status_code, 200)
        UserProfile.objects.filter(user=self.user).update(semester=3)
        self.assertEqual(self.client.get(reverse('meets:profile')).status_code, 200)

    def test_profile_page_renders_own_profile(self):
        self.client.login(username='ben', password='password123')
        response = self.client.get(reverse('meets:profile'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'My Profile')
        self.assertContains(response, '@ben')
        self.assertContains(response, 'ben@ui.ac.id')

    def test_edit_profile_saves_fields(self):
        self.client.login(username='ben', password='password123')
        response = self.client.post(reverse('meets:profile'), {
            'display_name': 'Ben Pacil',
            'bio': 'Mahasiswa Fasilkom',
            'custom_status': 'Lagi ngoding',
            'major': 'Ilmu Komputer',
            'location': 'Gedung Baru, Depok',
            'banner_url': 'preset:violet',
            'interests': 'WebDev, AI, webdev',
            'github_handle': '@bendev',
        })
        self.assertRedirects(response, reverse('meets:profile'))
        profile = UserProfile.objects.get(user=self.user)
        self.assertEqual(profile.display_name, 'Ben Pacil')
        self.assertEqual(profile.banner_url, 'preset:violet')
        self.assertEqual(profile.interests, ['WebDev', 'AI'])
        page = self.client.get(reverse('meets:profile'))
        self.assertContains(page, 'Ben Pacil')
        self.assertContains(page, 'Lagi ngoding')
        self.assertContains(page, 'https://github.com/bendev')

    def test_invalid_avatar_url_is_rejected(self):
        self.client.login(username='ben', password='password123')
        response = self.client.post(reverse('meets:profile'), {
            'display_name': 'Ben', 'major': 'Ilmu Komputer', 'banner_url': 'preset:emerald',
            'avatar_url': 'javascript:alert(1)',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'http://')
        self.assertNotEqual(UserProfile.objects.get(user=self.user).avatar_url, 'javascript:alert(1)')

    def test_header_name_links_to_profile(self):
        self.client.login(username='ben', password='password123')
        response = self.client.get(reverse('meets:home'))
        self.assertContains(response, 'href="%s"' % reverse('meets:profile'))


TINY_PNG = (
    'data:image/png;base64,'
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='
)


class ProfileImageUploadTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='ben', email='ben@ui.ac.id', password='password123')
        self.client.login(username='ben', password='password123')

    def post(self, **extra):
        data = {'display_name': 'Ben', 'major': 'Ilmu Komputer', 'banner_url': 'preset:emerald'}
        data.update(extra)
        return self.client.post(reverse('meets:profile'), data)

    def test_uploaded_avatar_and_banner_are_saved_and_rendered(self):
        response = self.post(avatar_url=TINY_PNG, banner_url=TINY_PNG)
        self.assertRedirects(response, reverse('meets:profile'))
        profile = UserProfile.objects.get(user=self.user)
        self.assertEqual(profile.avatar_url, TINY_PNG)
        self.assertEqual(profile.banner_url, TINY_PNG)
        page = self.client.get(reverse('meets:profile'))
        self.assertContains(page, f"background-image:url('{TINY_PNG}')")
        self.assertContains(page, f'src="{TINY_PNG}"')

    def test_fake_image_data_url_is_rejected(self):
        fake = 'data:image/png;base64,' + 'QUFBQUFBQUFBQQ=='  # decodes to "AAAAAAAAAA", not a PNG
        response = self.post(avatar_url=fake)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(UserProfile.objects.get(user=self.user).avatar_url, '')

    def test_non_image_data_url_is_rejected(self):
        response = self.post(banner_url='data:text/html;base64,PHNjcmlwdD4=')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('data:text/html', UserProfile.objects.get(user=self.user).banner_url)

    def test_oversized_avatar_is_rejected(self):
        huge = 'data:image/png;base64,' + 'A' * 400_001
        response = self.post(avatar_url=huge)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(UserProfile.objects.get(user=self.user).avatar_url, '')

    def test_clearing_avatar_and_banner_resets_to_defaults(self):
        self.post(avatar_url=TINY_PNG, banner_url=TINY_PNG)
        self.post(avatar_url='', banner_url='')
        profile = UserProfile.objects.get(user=self.user)
        self.assertEqual(profile.avatar_url, '')
        self.assertEqual(profile.banner_url, 'preset:emerald')

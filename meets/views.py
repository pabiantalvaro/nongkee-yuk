from datetime import timedelta
import re
import requests

from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db import IntegrityError, transaction
from django.db.models import Prefetch, Q
from django.http import HttpResponseBadRequest, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import CreateMeetForm, ProfileForm, SlotForm, banner_parts
from .models import BlogPost, ChatMessage, Friendship, Meet, Participation, RoomUse, UserProfile
from .timetable import BUILDINGS, DAYS, class_catalogue, get_user_status, initial_slot, local_end, local_start, next_class, room_keys, room_options, timetable

User = get_user_model()


def meet_queryset():
    return Meet.objects.select_related('host').prefetch_related(
        Prefetch('participants', queryset=Participation.objects.select_related('user')),
    )


def active_meet(meet):
    return local_end(meet.date, meet.window) > timezone.now()


def membership(meet, user):
    return next((member for member in meet.participants.all() if member.user_id == user.pk), None)


def detail_context(meet, user):
    return {
        'meet': meet,
        'attendees': [member for member in meet.participants.all() if member.status == Participation.Status.JOINED],
        'pending': [member for member in meet.participants.all() if member.status == Participation.Status.PENDING],
        'member': membership(meet, user),
        'is_host': meet.host_id == user.pk,
        'active': active_meet(meet),
        'day_label': DAYS[meet.date.weekday()],
    }


@require_GET
def home(request, page='home'):
    date, window = initial_slot()
    today = timezone.localdate()
    days = [today + timedelta(days=offset) for offset in range(7)]
    meet_list = []
    if page != 'rooms_page':
        meets = meet_queryset()
        if page == 'mine':
            if request.user.is_authenticated:
                meets = meets.filter(Q(host=request.user) | Q(participants__user=request.user)).distinct()
            else:
                meets = meets.none()
        else:
            meets = meets.filter(date__gte=today)
        for meet in meets:
            if page == 'mine' or active_meet(meet):
                details = detail_context(meet, request.user)
                details['avatars'] = [meet.host] + [member.user for member in details['attendees']]
                details['extra'] = max(len(details['avatars']) - 3, 0)
                meet_list.append(details)

    detail = None
    selected = request.GET.get('meet', '')
    if selected.isascii() and selected.isdecimal() and len(selected) <= 18:
        meet = meet_queryset().filter(pk=int(selected)).first()
        if meet:
            detail = detail_context(meet, request.user)

    return render(request, 'meets/home.html', {
        'page': page,
        'meet_list': meet_list,
        'detail': detail,
        'date': date,
        'window': window,
        'day_options': [(day, DAYS[day.weekday()]) for day in days if day.weekday() < len(DAYS)],
        'windows': Meet.Window.choices,
        'topics': Meet.Topic.choices,
        'join_modes': Meet.JoinMode.choices,
        'buildings': BUILDINGS,
    })


@require_GET
@never_cache
def rooms(request):
    form = SlotForm(request.GET)
    building = request.GET.get('building', 'new')
    picker = request.GET.get('picker') == '1'
    allowed = {value for value, _ in BUILDINGS}
    if picker:
        allowed.add('casual')
    if building not in allowed or not form.is_valid():
        return HttpResponseBadRequest('Choose a valid day, time and area.')

    date = form.cleaned_data['date']
    window = form.cleaned_data['window']
    options = room_options(date, window, building, include_casual=picker, include_day=not picker)
    can_start = local_start(date, window) > timezone.now()
    return render(request, 'meets/room_cards.html', {
        'picker': picker,
        'rooms': options,
        'available': sum(not room['busy'] for room in options) if can_start else 0,
        'free_count': sum(not room['busy'] for room in options),
        'day_name': DAYS[date.weekday()],
        'window': Meet.Window(window).label,
        'can_start': can_start,
    })


@require_GET
@never_cache
def detail(request, pk):
    meet = get_object_or_404(meet_queryset(), pk=pk)
    return render(request, 'meets/detail.html', {
        'detail': detail_context(meet, request.user),
        'page': request.GET.get('page', 'home'),
    })


@login_required
@require_POST
def create(request):
    form = CreateMeetForm(request.POST)
    if not form.is_valid():
        return JsonResponse({'error': ' '.join(str(error) for errors in form.errors.values() for error in errors)}, status=400)

    try:
        with transaction.atomic():
            meet = Meet.objects.create(host=request.user, **form.cleaned_data)
            if meet.room in timetable()['academic']:
                RoomUse.objects.bulk_create([
                    RoomUse(meet=meet, room_key=key, date=meet.date, window=meet.window)
                    for key in room_keys(meet.room)
                ])
    except IntegrityError:
        return JsonResponse({'error': 'A meet already uses this classroom at that time. Choose another room.'}, status=409)
    return JsonResponse({'url': f'{reverse("meets:mine")}?meet={meet.pk}'}, status=201)


@login_required
@require_POST
def edit_meet(request, pk):
    meet = get_object_or_404(meet_queryset(), pk=pk)
    if meet.host_id != request.user.id:
        return HttpResponseForbidden('Only the host can edit this meet.')
    if not active_meet(meet):
        return HttpResponseBadRequest('This meet has already ended.')

    title = (request.POST.get('title') or '').strip()[:100]
    topic = request.POST.get('topic') or meet.topic
    join_mode = request.POST.get('join_mode') or meet.join_mode
    if not title:
        return HttpResponseBadRequest('Title cannot be empty.')
    if topic in dict(Meet.Topic.choices):
        meet.topic = topic
    if join_mode in dict(Meet.JoinMode.choices):
        meet.join_mode = join_mode
    meet.title = title
    meet.save(update_fields=['title', 'topic', 'join_mode'])

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'success': True})
    return redirect(f"{reverse('meets:home')}?meet={meet.pk}")


@login_required
@require_POST
def act(request, pk):
    action = request.POST.get('action')
    page = request.POST.get('page')
    destination = reverse(f'meets:{page}' if page in ('mine', 'rooms_page', 'friends') else 'meets:home')
    with transaction.atomic():
        meet = get_object_or_404(Meet.objects.select_for_update(), pk=pk)
        is_host = meet.host_id == request.user.pk
        if action in ('cancel', 'approve', 'decline') and not is_host:
            return HttpResponseForbidden('Only the host can manage this meet.')
        if action in ('join', 'leave') and is_host:
            return HttpResponseBadRequest('The host is already part of this meet.')

        if action == 'cancel':
            meet.delete()
            return redirect(destination)
        if action in ('join', 'approve') and not active_meet(meet):
            return HttpResponseBadRequest('This meet has ended.')
        if action == 'join':
            status = Participation.Status.JOINED if meet.join_mode == Meet.JoinMode.DIRECT else Participation.Status.PENDING
            Participation.objects.get_or_create(meet=meet, user=request.user, defaults={'status': status})
        elif action == 'leave':
            Participation.objects.filter(meet=meet, user=request.user).delete()
        elif action in ('approve', 'decline'):
            member_id = request.POST.get('member', '')
            if not (member_id.isascii() and member_id.isdecimal() and len(member_id) <= 18):
                return HttpResponseBadRequest('Choose a valid join request.')
            member = get_object_or_404(Participation, pk=int(member_id), meet=meet, status=Participation.Status.PENDING)
            if action == 'approve':
                member.status = Participation.Status.JOINED
                member.save(update_fields=['status'])
            else:
                member.delete()
        else:
            return HttpResponseBadRequest('Unknown meet action.')

    return redirect(f'{destination}?meet={pk}')


@require_http_methods(['GET', 'POST'])
def signup(request):
    if request.user.is_authenticated:
        return redirect('meets:home')
    next_url = request.POST.get('next') or request.GET.get('next', '')
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = ''
    form = UserCreationForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
        except IntegrityError:
            # Two submits of the same form (e.g. a double tap while the server is slow) can both
            # pass the username check; the second insert then hits the unique constraint.
            form.add_error('username', 'Username ini sudah dipakai. Kalau baru saja mendaftar, silakan masuk.')
        else:
            login(request, user)
            return redirect(next_url or 'meets:home')
    return render(request, 'meets/auth.html', {'form': form, 'signup': True, 'next': next_url})


@require_GET
def friends_view(request):
    date, window = initial_slot()
    today = timezone.localdate()
    days = [today + timedelta(days=offset) for offset in range(7)]
    day_options = [(day, DAYS[day.weekday()]) for day in days if day.weekday() < len(DAYS)]

    detail = None
    selected = request.GET.get('meet', '')
    if selected.isascii() and selected.isdecimal() and len(selected) <= 18:
        meet = meet_queryset().filter(pk=int(selected)).first()
        if meet:
            detail = detail_context(meet, request.user)

    shared_context = {
        'page': 'friends',
        'detail': detail,
        'date': date,
        'window': window,
        'day_options': day_options,
        'windows': Meet.Window.choices,
        'topics': Meet.Topic.choices,
        'join_modes': Meet.JoinMode.choices,
        'buildings': BUILDINGS,
    }

    if not request.user.is_authenticated:
        return render(request, 'meets/friends.html', {
            **shared_context,
            'authenticated': False,
            'friends': [],
            'my_meets': [],
        })

    # Ensure profile for user
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if not profile.display_name:
        profile.display_name = request.user.username.title()
        profile.save()

    own_classes = set(profile.enrolled_classes or [])
    own_interests = {i.casefold() for i in (profile.interests or [])}

    # Accepted friends list with shared classes, shared interests & next class
    friendships = Friendship.objects.filter(
        user=request.user,
        status=Friendship.Status.ACCEPTED,
    ).select_related('friend', 'friend__profile')

    friends_list = []
    for f in friendships:
        friend_user = f.friend
        f_prof, _ = UserProfile.objects.get_or_create(user=friend_user)
        status = get_user_status(friend_user)
        f_classes = set(f_prof.enrolled_classes or [])
        f_interests = f_prof.interests or []
        friends_list.append({
            'user': friend_user,
            'profile': f_prof,
            'status': status,
            'friendship_id': f.pk,
            'shared_classes': sorted(own_classes.intersection(f_classes)),
            'shared_interests': [i for i in f_interests if i.casefold() in own_interests],
            'next_class': next_class(f_prof.enrolled_classes or []),
        })

    # Priority sorting: ongoing meets first, ongoing classes second, free third
    state_order = {'meet': 0, 'class': 1, 'free': 2}
    friends_list.sort(key=lambda item: (state_order.get(item['status']['state'], 3), item['user'].username))

    # Incoming & Sent pending requests
    pending_incoming = Friendship.objects.filter(
        friend=request.user,
        status=Friendship.Status.PENDING,
    ).select_related('user', 'user__profile')

    sent_pending = Friendship.objects.filter(
        user=request.user,
        status=Friendship.Status.PENDING,
    ).select_related('friend', 'friend__profile')

    # Smart Suggested Classmates (prioritize shared classes & shared interests)
    excluded_ids = {f.friend_id for f in friendships} | {r.user_id for r in pending_incoming} | {r.friend_id for r in sent_pending}
    excluded_ids.add(request.user.id)
    candidates = User.objects.filter(is_active=True).exclude(id__in=excluded_ids).select_related('profile')[:30]
    suggested = []
    for u in candidates:
        u_prof = getattr(u, 'profile', None)
        u_classes = set((u_prof.enrolled_classes if u_prof else []) or [])
        u_interests = (u_prof.interests if u_prof else []) or []
        shared_c = sorted(own_classes.intersection(u_classes))
        shared_i = [i for i in u_interests if i.casefold() in own_interests]
        suggested.append({
            'user': u,
            'profile': u_prof,
            'shared_classes': shared_c,
            'shared_interests': shared_i,
            'score': len(shared_c) * 3 + len(shared_i),
        })
    suggested.sort(key=lambda s: (-s['score'], s['user'].username))
    suggested = suggested[:6]

    # My meets summary (hosted or joined)
    my_meets = meet_queryset().filter(Q(host=request.user) | Q(participants__user=request.user)).distinct()
    my_meets_list = []
    for m in my_meets:
        details = detail_context(m, request.user)
        details['avatars'] = [m.host] + [mbr.user for mbr in details['attendees']]
        my_meets_list.append(details)

    return render(request, 'meets/friends.html', {
        **shared_context,
        'authenticated': True,
        'friends': friends_list,
        'pending_requests': pending_incoming,
        'sent_requests': sent_pending,
        'suggested': suggested,
        'my_meets': my_meets_list,
        'my_status': get_user_status(request.user),
    })


@login_required
@require_POST
def friends_action(request):
    action = request.POST.get('action')  # 'add', 'accept', 'decline', 'remove', 'unfriend', 'cancel'
    target_username = request.POST.get('username')
    target_id = request.POST.get('user_id')

    target_user = None
    if target_username:
        target_user = User.objects.filter(username=target_username.strip().lstrip('@').lower()).first()
    elif target_id and target_id.isdecimal():
        target_user = User.objects.filter(pk=int(target_id)).first()

    if target_user and target_user != request.user:
        if action == 'add':
            Friendship.objects.get_or_create(user=request.user, friend=target_user, defaults={'status': Friendship.Status.ACCEPTED})
            Friendship.objects.get_or_create(user=target_user, friend=request.user, defaults={'status': Friendship.Status.ACCEPTED})
        elif action in ('remove', 'unfriend'):
            Friendship.objects.filter(
                Q(user=request.user, friend=target_user) | Q(user=target_user, friend=request.user)
            ).delete()
        elif action == 'cancel':
            Friendship.objects.filter(user=request.user, friend=target_user, status=Friendship.Status.PENDING).delete()
        elif action == 'accept':
            Friendship.objects.filter(user=target_user, friend=request.user).update(status=Friendship.Status.ACCEPTED)
            Friendship.objects.get_or_create(user=request.user, friend=target_user, defaults={'status': Friendship.Status.ACCEPTED})
        elif action == 'decline':
            Friendship.objects.filter(user=target_user, friend=request.user).delete()

    return redirect('meets:friends')


@login_required
def chat_messages(request):
    if request.method == 'GET':
        meet_id = request.GET.get('meet')
        friend_id = request.GET.get('friend')
        since_id = request.GET.get('since', 0)

        try:
            since_id = int(since_id)
        except ValueError:
            since_id = 0

        qs = ChatMessage.objects.select_related('sender', 'sender__profile')
        if meet_id and meet_id.isdecimal():
            qs = qs.filter(meet_id=int(meet_id))
        elif friend_id and friend_id.isdecimal():
            fid = int(friend_id)
            qs = qs.filter(
                (Q(sender=request.user, recipient_id=fid) | Q(sender_id=fid, recipient=request.user))
            )
        else:
            return JsonResponse({'error': 'Specify meet or friend ID.'}, status=400)

        if since_id > 0:
            qs = qs.filter(id__gt=since_id)
        else:
            qs = qs.order_by('-created_at')[:40]
            qs = list(reversed(qs))

        messages = []
        for msg in qs:
            profile = getattr(msg.sender, 'profile', None)
            sender_name = profile.display_name if profile and profile.display_name else msg.sender.username
            messages.append({
                'id': msg.id,
                'sender': msg.sender.username,
                'sender_name': sender_name,
                'text': msg.text,
                'time': timezone.localtime(msg.created_at).strftime('%H:%M'),
                'is_me': msg.sender_id == request.user.id,
            })
        return JsonResponse({'messages': messages})

    elif request.method == 'POST':
        meet_id = request.POST.get('meet_id')
        recipient_id = request.POST.get('recipient_id')
        text = (request.POST.get('text') or '').strip()

        if not text:
            return JsonResponse({'error': 'Message cannot be empty.'}, status=400)

        meet = None
        recipient = None
        if meet_id and meet_id.isdecimal():
            meet = get_object_or_404(Meet, pk=int(meet_id))
        elif recipient_id and recipient_id.isdecimal():
            recipient = get_object_or_404(User, pk=int(recipient_id))
        else:
            return JsonResponse({'error': 'Destination not specified.'}, status=400)

        msg = ChatMessage.objects.create(
            sender=request.user,
            meet=meet,
            recipient=recipient,
            text=text[:1200],
        )
        profile = getattr(request.user, 'profile', None)
        return JsonResponse({
            'message': {
                'id': msg.id,
                'sender': request.user.username,
                'sender_name': profile.display_name if profile and profile.display_name else request.user.username,
                'text': msg.text,
                'time': timezone.localtime(msg.created_at).strftime('%H:%M'),
                'is_me': True,
            }
        }, status=201)


@csrf_exempt
@require_POST
def google_auth(request):
    token = request.POST.get('credential') or request.POST.get('id_token')
    if not token:
        return JsonResponse({'error': 'Missing Google ID token.'}, status=400)

    try:
        resp = requests.get(f'https://oauth2.googleapis.com/tokeninfo?id_token={token}', timeout=6)
        if resp.status_code != 200:
            return JsonResponse({'error': 'Invalid or expired Google sign-in token.'}, status=400)
        data = resp.json()
    except Exception:
        return JsonResponse({'error': 'Could not reach Google authentication servers.'}, status=502)

    expected_aud = getattr(settings, 'GOOGLE_CLIENT_ID', '')
    if expected_aud and data.get('aud') != expected_aud:
        return JsonResponse({'error': 'Google token audience mismatch.'}, status=400)

    email = (data.get('email') or '').strip().lower()
    if not email:
        return JsonResponse({'error': 'Google account did not provide an email address.'}, status=400)

    name = (data.get('name') or data.get('given_name') or email.split('@')[0]).strip()
    given_name = (data.get('given_name') or '').strip()[:150]
    family_name = (data.get('family_name') or '').strip()[:150]
    picture = (data.get('picture') or '').strip()

    user = User.objects.filter(email__iexact=email).first()
    created = False
    if not user:
        raw_base = ''.join(ch for ch in email.split('@')[0].lower() if ch.isalnum() or ch in '._')[:24] or 'user'
        candidate = raw_base
        suffix = 1
        while User.objects.filter(username=candidate).exists():
            candidate = f'{raw_base[:20]}{suffix}'
            suffix += 1
        user = User.objects.create_user(
            username=candidate,
            email=email,
            first_name=given_name,
            last_name=family_name,
        )
        user.set_unusable_password()
        user.save()
        created = True

    profile, _ = UserProfile.objects.get_or_create(user=user)
    if name and not profile.display_name:
        profile.display_name = name[:100]
    if picture and not profile.avatar_url:
        profile.avatar_url = picture
    if not profile.banner_url:
        profile.banner_url = 'preset:emerald'
    profile.save()

    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    request.session.set_expiry(60 * 60 * 24 * 365)  # Stay signed in until explicit logout

    requested_next = request.POST.get('next') or request.GET.get('next') or ''
    next_url = requested_next if url_has_allowed_host_and_scheme(requested_next, {request.get_host()}, request.is_secure()) else reverse('meets:home')

    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.content_type == 'application/json':
        return JsonResponse({'success': True, 'redirect': next_url, 'created': created})
    return redirect(next_url)


def _whatsapp_url(raw):
    digits = re.sub(r'\D+', '', raw or '')
    if not digits:
        return ''
    if digits.startswith('0'):
        digits = '62' + digits[1:]
    return f'https://wa.me/{digits}' if len(digits) >= 8 else ''


def _suggested_users(viewer, limit=4):
    """Return suggested classmates for the viewer, prioritized by shared classes & interests."""
    if not viewer or not viewer.is_authenticated:
        return []
    viewer_prof, _ = UserProfile.objects.get_or_create(user=viewer)
    own_classes = set(viewer_prof.enrolled_classes or [])
    own_interests = {i.casefold() for i in (viewer_prof.interests or [])}
    excluded_ids = set(
        Friendship.objects.filter(user=viewer).values_list('friend_id', flat=True)
    ) | set(
        Friendship.objects.filter(friend=viewer).values_list('user_id', flat=True)
    )
    excluded_ids.add(viewer.id)
    candidates = User.objects.filter(is_active=True).exclude(id__in=excluded_ids).select_related('profile')[:30]
    suggested = []
    for u in candidates:
        u_prof = getattr(u, 'profile', None)
        u_classes = set((u_prof.enrolled_classes if u_prof else []) or [])
        u_interests = (u_prof.interests if u_prof else []) or []
        shared_c = sorted(own_classes.intersection(u_classes))
        shared_i = [i for i in u_interests if i.casefold() in own_interests]
        suggested.append({
            'user': u,
            'profile': u_prof,
            'shared_classes': shared_c,
            'shared_interests': shared_i,
            'score': len(shared_c) * 3 + len(shared_i),
        })
    suggested.sort(key=lambda s: (-s['score'], s['user'].username))
    return suggested[:limit]


def _top_suggested_classes(semester, limit=6):
    """Return top suggested classes from the catalogue tailored to the user's semester."""
    # class_catalogue() is a dict keyed by "Mata Kuliah · Kelas"; slice its labels, not the dict.
    catalogue = list(class_catalogue())
    if not semester or not catalogue:
        return catalogue[:limit]
    # Heuristic: early semesters (1-2) favor foundational courses (DDP, Kalkulus, Matdis, PSD),
    # mid (3-4) favor core (SDA, Basdat, PBP, OS, Jarkom), upper (5+) favor electives/advanced.
    if semester <= 2:
        keywords = ('ddp', 'kalkulus', 'matdis', 'psd', 'aljabar', 'pok', 'mpkt')
    elif semester <= 4:
        keywords = ('sda', 'basdat', 'pbp', 'os', 'jarkom', 'rpl', 'stat', 'kripto', 'tba')
    else:
        keywords = ('ai', 'ml', 'sc', 'ppl', 'manpro', 'kapita', 'ta', 'skripsi', 'cloud', 'sec')
    prioritized = [c for c in catalogue if any(k in c.lower() for k in keywords)]
    if len(prioritized) < limit:
        for c in catalogue:
            if c not in prioritized:
                prioritized.append(c)
            if len(prioritized) >= limit:
                break
    return prioritized[:limit]


@require_GET
@never_cache
def friend_detail(request, pk):
    target_user = get_object_or_404(User, pk=pk)
    if request.user.is_authenticated and request.user.pk != target_user.pk:
        is_friend = Friendship.objects.filter(
            user=request.user, friend=target_user, status=Friendship.Status.ACCEPTED
        ).exists()
        if not is_friend:
            return HttpResponseForbidden('Only friends can view contact details.')

    profile, _ = UserProfile.objects.get_or_create(user=target_user)
    viewer_profile = UserProfile.objects.get_or_create(user=request.user)[0] if request.user.is_authenticated else None
    my_classes = set(viewer_profile.enrolled_classes or []) if viewer_profile else set()
    my_interests = {i.casefold() for i in (viewer_profile.interests or [])} if viewer_profile else set()

    website = (profile.website_url or '').strip()
    if website and not re.match(r'^https?://', website, re.IGNORECASE):
        website = f'https://{website}'

    contact = {
        'whatsapp': (profile.whatsapp or '').strip(),
        'whatsapp_url': _whatsapp_url(profile.whatsapp),
        'line_id': (profile.line_id or '').strip(),
        'instagram_handle': (profile.instagram_handle or '').strip().lstrip('@'),
        'github_handle': (profile.github_handle or '').strip().lstrip('@'),
        'steam_handle': (profile.steam_handle or '').strip(),
        'website_url': website,
        'email': (target_user.email or '').strip(),
    }
    has_contact = any(contact[k] for k in ('whatsapp', 'line_id', 'instagram_handle', 'github_handle', 'steam_handle', 'website_url', 'email'))

    classes = list(profile.enrolled_classes or [])
    interests = list(profile.interests or [])
    banner_preset, banner_image = banner_parts(profile.banner_url)

    return render(request, 'meets/profile.html', {
        'page': 'friends',
        'is_own_profile': request.user.is_authenticated and request.user.pk == target_user.pk,
        'profile_user': target_user,
        'profile': profile,
        'banner_preset': banner_preset,
        'banner_image': banner_image,
        'website': website,
        'whatsapp_url': _whatsapp_url(profile.whatsapp),
        'live_status': get_user_status(target_user),
        'next_class': next_class(classes),
        'classes': classes,
        'interests': interests,
        'current_semester': profile.current_semester(),
        'stats': {
            'friends': Friendship.objects.filter(user=target_user, status=Friendship.Status.ACCEPTED).count(),
            'hosted': Meet.objects.filter(host=target_user).count(),
            'joined': Participation.objects.filter(user=target_user, status=Participation.Status.JOINED).count(),
        },
        'suggested': _suggested_users(request.user, limit=4),
    })


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def profile_page(request):
    """The signed-in user's own profile: view everything and edit it in a modal."""
    user = request.user
    profile, _ = UserProfile.objects.get_or_create(user=user)
    if not profile.display_name:
        profile.display_name = user.username.title()
        profile.save(update_fields=['display_name'])

    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            return redirect('meets:profile')
    else:
        form = ProfileForm(instance=profile)

    classes = list(profile.enrolled_classes or [])
    website = (profile.website_url or '').strip()
    if website and not re.match(r'^https?://', website, re.IGNORECASE):
        website = f'https://{website}'
    banner_preset, banner_image = banner_parts(profile.banner_url)
    eff_semester = profile.current_semester()

    return render(request, 'meets/profile.html', {
        'page': 'profile',
        'is_own_profile': True,
        'profile_user': user,
        'form': form,
        'form_open': request.method == 'POST',  # reopen the modal when validation fails
        'profile': profile,
        'banner_preset': banner_preset,
        'banner_image': banner_image,
        'website': website,
        'whatsapp_url': _whatsapp_url(profile.whatsapp),
        'live_status': get_user_status(user),
        'next_class': next_class(classes),
        'classes': classes,
        'interests': list(profile.interests or []),
        'current_semester': eff_semester,
        'top_suggested_classes': _top_suggested_classes(eff_semester),
        'stats': {
            'friends': Friendship.objects.filter(user=user, status=Friendship.Status.ACCEPTED).count(),
            'hosted': Meet.objects.filter(host=user).count(),
            'joined': Participation.objects.filter(user=user, status=Participation.Status.JOINED).count(),
        },
        'suggested': _suggested_users(user, limit=4),
    })

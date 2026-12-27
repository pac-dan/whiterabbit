from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for, current_app, abort
from app.models.package import Package
from app.models.video import Video
from app.models.testimonial import Testimonial
from app.models.newsletter import Newsletter
from app.models.public_booking import PublicBooking
from app.models.booking import Booking
from app.models.waiver import Waiver, WAIVER_TEXT, CURRENT_WAIVER_VERSION
from app import db, limiter, csrf
from sqlalchemy.exc import IntegrityError
from datetime import datetime
from app.utils.clock import utc_now
from app.utils.faq import FAQ_ENTRIES, faq_for
from app.utils.seo import (article_data, business_data, faq_data, film_data, offers_data, package_data,
                           site_root, website_data)
import re
import hashlib

main_bp = Blueprint('main', __name__)

STICKER_CODE = re.compile(r'[A-Za-z0-9-]{1,32}')


def _staff():
    """True for a signed-in, active admin. Adding anything to the map is staff only (Dan, 13 Dec 2026)."""
    from flask_login import current_user
    return bool(current_user.is_authenticated and current_user.is_admin and current_user.is_active)


@main_bp.route('/s/', defaults={'code': ''})
@main_bp.route('/s/<path:code>')
def sticker(code):
    """Printed sticker link: every code, known or not, is sent to the one target."""
    from app.experience.content import STICKER_TARGET
    from app.models.sticker_scan import StickerScan
    try:
        StickerScan.record(code if STICKER_CODE.fullmatch(code) else 'other')
    except Exception:  # a counting failure must never stop the redirect
        db.session.rollback()
        current_app.logger.exception('sticker scan count failed')
    return redirect(STICKER_TARGET, code=302)


def _signin_words():
    """The words in the sign-in box that opens by itself on the home page and the map page."""
    from app.experience.content import EXPERIENCE
    return EXPERIENCE['signin']


def _google_client_id():
    from app.services import crew
    return crew.google_client_id()


@main_bp.route('/')
def index():
    """Homepage"""
    # Get featured content
    featured_packages = Package.get_featured_packages(limit=3)
    featured_videos = Video.get_featured_videos(limit=6)
    featured_testimonials = Testimonial.get_featured_testimonials(limit=6)
    average_rating = Testimonial.get_average_rating()
    from app.experience.content import build_experience, VERSION
    experience = build_experience(featured_videos, featured_packages,
                                  url_for('main.gallery'),
                                  lambda ident: url_for('main.package_detail', package_id=ident))
    if current_app.config.get('PRICES_ON_REQUEST'):  # keep prices out of the page data too
        for item in experience['packages']:
            item['price'] = None

    return render_template(
        'index_video_legacy.html' if experience['journey']['mode'] == 'procedural' else 'index.html',
        packages=featured_packages,
        videos=featured_videos,
        testimonials=featured_testimonials,
        average_rating=average_rating,
        experience=experience,
        experience_version=VERSION,
        structured_data=[website_data(), business_data()],
        google_client_id=_google_client_id(),
    )


@main_bp.route('/about')
def about():
    """About page"""
    return render_template('about.html')


@main_bp.route('/gallery')
def gallery():
    """Video gallery page with filtering"""
    # Get filter parameters
    location = request.args.get('location', None)
    style = request.args.get('style', None)
    level = request.args.get('level', None)

    # Get all available tags for filter dropdowns
    all_tags = Video.get_all_tags()

    # Get filtered videos
    if any([location, style, level]):
        videos = Video.get_by_filters(location=location, style=style, level=level)
    else:
        videos = Video.get_recent_videos(limit=24)

    return render_template(
        'gallery/index.html',
        videos=videos,
        all_tags=all_tags,
        active_location=location,
        active_style=style,
        active_level=level
    )


@main_bp.route('/gallery/<int:video_id>')
def video_detail(video_id):
    """Individual video page"""
    video = Video.query.get_or_404(video_id)

    # Increment view count
    video.increment_views()

    # Get related videos (same tags)
    related_videos = Video.get_by_filters(
        location=video.location_tag,
        style=video.style_tag,
        limit=4
    )
    # Remove current video from related
    related_videos = [v for v in related_videos if v.id != video.id][:3]
    # A film whose tags no other film shares would end with nothing to watch next: fill up to three with the
    # newest films (design sweep, 22 Dec 2026).
    if len(related_videos) < 3:
        seen = {video.id, *(v.id for v in related_videos)}
        related_videos += [v for v in Video.get_recent_videos(limit=6) if v.id not in seen][:3 - len(related_videos)]

    return render_template(
        'gallery/video_detail.html',
        video=video,
        related_videos=related_videos,
        structured_data=[film_data(video)]
    )


@main_bp.route('/packages')
def packages():
    """Packages listing page"""
    all_packages = Package.get_active_packages()

    return render_template(
        'packages.html',
        packages=all_packages,
        structured_data=[offers_data(all_packages)],
    )


@main_bp.route('/packages/<int:package_id>')
def package_detail(package_id):
    """Individual package detail page"""
    package = Package.query.get_or_404(package_id)
    # GAPS.md G-03: the public pages show only active packages, so an
    # inactive one has no page and no Book button.
    if not package.is_active:
        abort(404)

    # Get sample videos for this package type
    sample_videos = Video.get_featured_videos(limit=3)

    return render_template(
        'package_detail.html',
        package=package,
        sample_videos=sample_videos,
        structured_data=[package_data(package)]
    )


@main_bp.route('/testimonials')
def testimonials():
    """All testimonials page"""
    all_testimonials = Testimonial.get_recent_testimonials(limit=50)
    average_rating = Testimonial.get_average_rating()
    rating_distribution = Testimonial.get_rating_distribution()

    return render_template(
        'testimonials.html',
        testimonials=all_testimonials,
        average_rating=average_rating,
        rating_distribution=rating_distribution
    )


@main_bp.route('/contact', methods=['GET', 'POST'])
@limiter.limit('30 per hour', methods=['POST'])
def contact():
    """Save the enquiry first, then email it to the team; a failed send never loses the message."""
    from app.models.inquiry import Inquiry
    from app.services.enquiry_emails import notify_team
    if request.method == 'POST':
        fields = {key: request.form.get(key, '').strip() for key in ('name','email','subject','message')}
        valid = (2 <= len(fields['name']) <= 100 and len(fields['email']) <= 200
                 and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', fields['email'])
                 and 2 <= len(fields['subject']) <= 200 and 10 <= len(fields['message']) <= 3000)
        if not valid:
            flash('Please check your name, email, subject and message.', 'danger')
            return render_template('contact.html'), 400
        enquiry = Inquiry(**fields)
        db.session.add(enquiry)
        db.session.commit()
        notify_team(enquiry)
        flash(f'Your message is saved with the team. Reference ENQ-{enquiry.id}.', 'success')
        return redirect(url_for('main.contact'))
    return render_template('contact.html')


@main_bp.route('/ride-with-us', methods=['POST'])
@limiter.limit('30 per hour')
def ride_with_us():
    """The homepage form: a rider says when they are in Bansko. Saved as an enquiry;
    the email joins the news list only if they ticked the box. The enquiry is emailed to the team."""
    from app.models.inquiry import Inquiry
    from app.services.enquiry_emails import notify_team
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip().lower()
    when = request.form.get('when', '').strip()
    phone = request.form.get('phone', '').strip()
    riders = request.form.get('riders', '').strip()
    back = lambda sent: url_for('main.index', sent=sent) + '#ride'
    if not (2 <= len(name) <= 100 and len(email) <= 120 and len(when) <= 300 and len(phone) <= 30
            and (not riders or (riders.isdigit() and 1 <= int(riders) <= 30))
            and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email)):
        return redirect(back('no'))
    enquiry = Inquiry(name=name, email=email, subject='Ride with us',
                      message=f'In Bansko: {when or "not said"}. Phone or WhatsApp: {phone or "not given"}. '
                              f'How many: {riders or "not said"}.')
    db.session.add(enquiry)
    if request.form.get('news') == 'yes':
        row = Newsletter.query.filter_by(email=email).first()
        if row:
            row.is_active = True
        else:
            db.session.add(Newsletter(email=email))
    db.session.commit()
    notify_team(enquiry)
    return redirect(back('yes'))


@main_bp.route('/map')
def mountain_map():
    """The 3D mountain map: runs by number, lifts, Where am I, and today's crew spot."""
    from app.models.crew_spot import CrewSpot
    from app.models.map_spot import MapSpot
    from app.services import mountain_map as data
    spot = CrewSpot.current()
    if spot and spot.run_ref not in data.run_refs():
        spot = None
    static = lambda name: url_for('static', filename=f'experience/terrain/{name}', v='map-6')
    config = {'runs': url_for('static', filename='experience/terrain/bansko-runs.json', v='map-7'),   # the runs were rejoined on 17 Dec 2026: a new address so phones fetch them
              'meta': static('bansko-height.json'),
              'heights': static('bansko-height-256.bin'), 'heightsBig': static('bansko-height.bin'),
              'surface': static('bansko-surface-2048.webp'), 'surfaceSmall': static('bansko-surface-1024.webp'),
              'forest': static('bansko-forest.png'), 'places': static('bansko-places.json'),
              'spot': {'ref': spot.run_ref, 'note': spot.note or ''} if spot else None}
    from app.services import lift_status, crew, run_tags, rider_reports, tricks
    rider = crew.current_rider()
    staff = _staff()  # staff also keep the older tools: add a clip for a rider, pick a place for a sponsored spot
    spots = tricks.spots(rider, staff)   # a member gets the clips and battles; a visitor gets the place and the holder's name
    config['spots'] = spots
    if staff:
        config['claim'] = url_for('main.claim_spot', spot_id=0)
    if staff and request.args.get('pick'):
        config['pick'] = url_for('admin.spots')
    config.update(rider_reports.closed_now(rider))   # closed, closedRuns, resort, reports
    config['resortRead'] = bool(lift_status.checked_at())
    config['reportsUrl'] = url_for('main.map_reports', what='WHAT')
    config['tags'] = run_tags.live(rider)
    config['tagWords'] = run_tags.suggestions()
    config['tagsUrl'] = url_for('main.map_tags', what='WHAT')
    config['staff'] = staff
    if staff:
        config['clips'] = {'js': url_for('static', filename='js/mountain-clips.js', v='map-6'), 'send': url_for('main.offer_clip')}
    config['crew'] = {'js': url_for('static', filename='js/mountain-crew.js', v='map-10'), 'state': url_for('main.crew_state'),
                      'do': url_for('main.crew_do', what='WHAT'), 'google': crew.google_client_id(),
                      'members': url_for('static', filename='js/mountain-members.js', v='map-1'),
                      'tricks': url_for('main.map_tricks', what='WHAT'), 'meetups': url_for('main.map_meetups', what='WHAT'),
                      'privacy': url_for('main.privacy'), 'battleDays': tricks.battle_days(),
                      'me': {'id': rider.id, 'name': rider.name, 'google': bool(rider.google_sub), 'email': bool(rider.email), 'news': rider.news_ok} if rider else None}
    from app.services import conditions
    config['conditions'] = {'js': url_for('static', filename='js/mountain-snow.js', v='map-1'), 'url': url_for('main.map_conditions'),
                            'do': url_for('main.map_conditions_do', what='WHAT'), 'form': conditions.FORM, 'words': conditions.WORDS,
                            'now': conditions.now(rider, staff, closed=config['closed'])}   # from the database only: the page never waits on the forecast
    response = current_app.make_response(render_template(
        'mountain_map.html', runs=data.runs(), spot=spot, map_config=config, closed_runs=config['closedRuns'],
        spots=spots, credit=data.map_data()['credit'], staff=staff, member=bool(rider), snow=config['conditions']['now'],
        signin=None if (staff or rider or 'snow' in request.args) else _signin_words(),   # a shared /map?snow link opens the conditions box, so no sign-in box over it
        google_client_id=crew.google_client_id()))
    if staff or rider:
        response.headers['Cache-Control'] = 'private, no-store'  # a member's or staff view is never kept by a shared cache
    return response


@main_bp.route('/map/spots/<int:spot_id>/claim', methods=['POST'])
@limiter.limit('5 per hour')
def claim_spot(spot_id):
    """Staff log a rider's challenge for a spot. Saved as an enquiry. Signed-in admins only."""
    if not _staff():
        abort(403)
    from app.models.inquiry import Inquiry
    from app.models.map_spot import MapSpot
    spot = db.session.get(MapSpot, spot_id)
    if not spot or not spot.is_live:
        abort(404)
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip().lower()
    clip = request.form.get('clip', '').strip()
    ok = bool(2 <= len(name) <= 100 and len(email) <= 120 and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email)
              and len(clip) <= 300 and clip.startswith(('https://', 'http://')))
    if ok:
        holder = spot.holder.rider if spot.holder else 'nobody'
        db.session.add(Inquiry(name=name, email=email, subject=f'Spot challenge: {spot.name}'[:200],
                               message=f'{name} says they own {spot.name} (held by {holder}).\nTheir clip: {clip}'))
        db.session.commit()
    return redirect(url_for('main.mountain_map', spot=spot.id, sent='yes' if ok else 'no') + '#mountain-map')


@main_bp.route('/map/clips', methods=['POST'])
@limiter.limit('8 per hour')
def offer_clip():
    """Staff add a clip and the place it happened; it still waits for a yes in admin. Signed-in admins only."""
    if not _staff():
        return jsonify({'error': 'Only the crew can add a clip. Write to us and we will add yours.'}), 403
    from app.models.map_spot import SpotOffer
    from app.services import mountain_map as data
    from app.services.guest_films import youtube_id
    sent = request.get_json(silent=True) or {}
    text = lambda key, size: ' '.join(str(sent.get(key) or '').split())[:size]
    try:
        lat, lon = float(sent.get('lat')), float(sent.get('lon'))
    except (TypeError, ValueError):
        return jsonify({'error': 'Pick the place on the map first.'}), 400
    if not data.on_the_map(lon, lat):
        return jsonify({'error': 'That place is not on the mountain map.'}), 400
    video, rider, email = youtube_id(text('video', 300)), text('rider', 80), text('email', 120).lower()
    if not video:
        return jsonify({'error': 'That needs a YouTube link (youtube.com or youtu.be). Upload the clip to YouTube as Unlisted and paste its link.'}), 400
    if len(rider) < 2 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        return jsonify({'error': 'Check your name and your email.'}), 400
    found = sent.get('found') if sent.get('found') in ('gps', 'tap', 'file', 'mark') else None
    db.session.add(SpotOffer(rider=rider, email=email, trick=text('trick', 120) or None, spot_name=text('spot', 80) or None,
                             youtube_id=video, lat=lat, lon=lon, found_by=found))
    db.session.commit()
    return jsonify({'ok': True})


@main_bp.route('/map/crew.json')
@limiter.limit('400 per hour')
def crew_state():
    """What a rider sees on the map right now: pings, asks to link up, their party, closed lifts."""
    from app.services import crew
    response = jsonify(crew.state(crew.current_rider(), _staff()))
    response.headers['Cache-Control'] = 'no-store'
    return response


@main_bp.route('/map/crew/<what>', methods=['POST'])
@limiter.limit('300 per hour')
def crew_do(what):
    """Sign in, ping, stop a ping, ask to link up, answer, share a place, leave a party, change name, news, sign out."""
    from app.services import crew
    data = request.get_json(silent=True) or {}
    rider = crew.current_rider()
    fresh = None
    if what == 'google':
        rider, why = crew.sign_in(data.get('credential'))
        if not rider:
            return jsonify({'error': why}), 400
        fresh = rider
    elif what == 'out':
        response = jsonify(crew.state(None, _staff()))
        response.headers['Cache-Control'] = 'no-store'
        response.delete_cookie(crew.COOKIE)
        return response
    elif what == 'join':
        if not rider:
            rider, why = crew.join(data.get('name'), data.get('code'), data.get('email'))
            if not rider:
                return jsonify({'error': why}), 400
            fresh = rider
    elif not rider:
        return jsonify({'error': 'Sign in to the crew map first.', 'join': True}), 403
    elif what == 'ping':
        place = crew.place_from(data)
        if not place:
            return jsonify({'error': 'That place is not on the mountain map.'}), 400
        crew.ping(rider, place, data.get('kind'), data.get('note'))
    elif what == 'stop':
        crew.stop_ping(rider)
    elif what == 'link':
        if not crew.ask(rider, data.get('ping') if isinstance(data.get('ping'), int) else 0):
            return jsonify({'error': 'That ping has gone.'}), 404
    elif what == 'answer':
        if not crew.answer(rider, data.get('ask') if isinstance(data.get('ask'), int) else 0, data.get('yes') is True):
            return jsonify({'error': 'That ask has gone.'}), 404
    elif what == 'here':
        place = crew.place_from(data)
        if place and (crew.in_party(rider) or crew.my_ping(rider)):
            crew.here(rider, place)
    elif what == 'leave':
        crew.leave(rider)
    elif what == 'name':
        why = crew.rename(rider, data.get('name'))
        if why:
            return jsonify({'error': why}), 400
    elif what == 'news':
        crew.news(rider, data.get('yes') is True)
    else:
        abort(404)
    response = jsonify(crew.state(rider, _staff()))
    response.headers['Cache-Control'] = 'no-store'
    if fresh:
        response.set_cookie(crew.COOKIE, crew.cookie_value(fresh), max_age=crew.COOKIE_AGE, httponly=True,
                            secure=request.is_secure, samesite='Lax')
    return response


@main_bp.route('/map/tricks/<what>', methods=['POST'])
@limiter.limit('120 per hour')
def map_tricks(what):
    """Members only: claim a spot with a clip, go for someone's spot, vote in a battle, report a clip."""
    from app.services import crew, tricks
    data = request.get_json(silent=True) or {}
    rider = crew.current_rider()
    if not rider:
        return jsonify({'error': 'Sign in to the crew map first.', 'join': True}), 403
    number = lambda key: data.get(key) if isinstance(data.get(key), int) else 0
    message, spot_id = '', number('spot')
    if what == 'claim':
        spot, why, near = tricks.claim(rider, crew.place_from(data), data.get('video'), data.get('trick'), data.get('name'))
        if not spot:
            return jsonify({'error': why, 'near': near}), 400
        message, spot_id = 'The spot is yours. Anyone can go for it now.', spot.id
    elif what == 'challenge':
        battle, why = tricks.challenge(rider, spot_id, data.get('video'), data.get('trick'))
        if not battle:
            return jsonify({'error': why}), 400
        message = 'Your clip is up. The crew votes now.'
    elif what == 'vote':
        battle, why = tricks.vote(rider, number('battle'), data.get('side'))
        if not battle:
            return jsonify({'error': why}), 400
        message, spot_id = 'Vote counted.', battle.spot_id
    elif what == 'report':
        if not tricks.report(rider, 'clip', number('clip'), data.get('why')):
            return jsonify({'error': 'That clip has gone.'}), 404
        message = 'Thanks. Dan or Kevin will look at it.'
    else:
        abort(404)
    response = jsonify({'spots': tricks.spots(rider), 'spot': spot_id, 'message': message})
    response.headers['Cache-Control'] = 'no-store'
    return response


@main_bp.route('/map/meetups/<what>', methods=['POST'])
@limiter.limit('120 per hour')
def map_meetups(what):
    """Members only: make a meetup, say you are in or out, call your own off, report one."""
    from app.services import crew, meetups, tricks
    data = request.get_json(silent=True) or {}
    rider = crew.current_rider()
    if not rider:
        return jsonify({'error': 'Sign in to the crew map first.', 'join': True}), 403
    number = data.get('meetup') if isinstance(data.get('meetup'), int) else 0
    if what == 'make':
        row, why = meetups.make(rider, data, crew.place_from(data), staff=_staff())
        if not row:
            return jsonify({'error': why}), 400
    elif what in ('in', 'out'):
        if not meetups.going(rider, number, what == 'in'):
            return jsonify({'error': 'That meetup has gone.'}), 404
    elif what == 'off':
        if not meetups.call_off(rider, number):
            return jsonify({'error': 'That meetup has gone.'}), 404
    elif what == 'report':
        if not tricks.report(rider, 'meetup', number, data.get('why')):
            return jsonify({'error': 'That meetup has gone.'}), 404
    else:
        abort(404)
    response = jsonify(crew.state(rider, _staff()))
    response.headers['Cache-Control'] = 'no-store'
    return response


@main_bp.route('/map/reports/<what>', methods=['POST'])
@limiter.limit('60 per hour')
def map_reports(what):
    """A rider says a run or lift is really open or closed, or says another rider's word is still true or not any more."""
    from app.services import crew, rider_reports
    data = request.get_json(silent=True) or {}
    rider = crew.current_rider()
    if not rider:
        return jsonify({'error': 'Join the crew map first.', 'join': True}), 403
    message = ''
    if what == 'report':
        row, message = rider_reports.report(rider, data.get('target'), data.get('says'))
        if not row:
            return jsonify({'error': message}), 400
    elif what == 'vote':
        if not rider_reports.vote(rider, data.get('report'), data.get('still') is True):
            return jsonify({'error': 'That report has gone.'}), 404
        message = 'Thanks.'
    else:
        abort(404)
    response = jsonify({**rider_reports.closed_now(rider), 'message': message})
    response.headers['Cache-Control'] = 'no-store'
    return response


@main_bp.route('/map/conditions.json')
@limiter.limit('400 per hour')
def map_conditions():
    """What it is like up there: the forecast in words and today's rider reports. The only address that sets off a forecast read."""
    from app.services import conditions, crew, rider_reports
    rider = crew.current_rider()
    conditions.refresh_if_old()
    response = jsonify(conditions.now(rider, _staff(), closed=rider_reports.closed_now(rider)['closed']))
    response.headers['Cache-Control'] = 'no-store'
    return response


@main_bp.route('/map/conditions/<what>', methods=['POST'])
@limiter.limit('60 per hour')
def map_conditions_do(what):
    """Members only: say how it is up there, say a report is still true, take your own down, flag one. Staff can pull one."""
    from app.services import conditions, crew, rider_reports
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    rider, staff = crew.current_rider(), _staff()

    def answer(body, status=200):
        response = jsonify(body)
        response.headers['Cache-Control'] = 'no-store'
        return response, status
    if not rider and not (staff and what == 'pull'):   # staff may have no rider cookie
        return answer({'error': conditions.SIGN_IN, 'join': True}, 403)
    if what == 'post':
        row, why = conditions.post(rider, data, staff)
        if not row:
            return answer({'error': why}, 400)
    elif what == 'pull':
        if not staff or not conditions.staff_set(data.get('report'), 'pulled'):
            return answer({'error': conditions.GONE}, 404)
    elif what in ('same', 'off', 'flag'):
        if not getattr(conditions, what)(rider, data.get('report')):
            return answer({'error': conditions.GONE}, 404)
    else:
        abort(404)
    return answer({**conditions.now(rider, staff, closed=rider_reports.closed_now(rider)['closed']), 'message': conditions.THANKS[what]})


@main_bp.route('/map/tags/<what>', methods=['POST'])
@limiter.limit('60 per hour')
def map_tags(what):
    """Suggest what a run is good for (riders wait for staff; staff go live at once), or agree with a tag."""
    from app.services import crew, run_tags
    data = request.get_json(silent=True) or {}
    rider, staff = crew.current_rider(), _staff()
    if not rider and not staff:
        return jsonify({'error': 'Join the crew map first.', 'join': True}), 403
    message = ''
    if what == 'suggest':
        tag, message = run_tags.suggest(rider, data.get('run'), data.get('text'), staff=staff)
        if not tag:
            return jsonify({'error': message}), 400
    elif what == 'agree':
        if not rider:
            return jsonify({'error': 'Join the crew map first.', 'join': True}), 403
        if not run_tags.agree(rider, data.get('tag')):
            return jsonify({'error': 'That tag has gone.'}), 404
    else:
        abort(404)
    response = jsonify({'tags': run_tags.live(rider), 'suggestions': run_tags.suggestions(), 'message': message})
    response.headers['Cache-Control'] = 'no-store'
    return response


@main_bp.route('/my-films', methods=['GET', 'POST'])
@limiter.limit('5 per hour', methods=['POST'])
def my_films():
    """A guest's own page: their bookings, their films, what is still to pay."""
    from app.services import guest_films
    from app.services.checkout_service import balance_token
    from app.services.email_service import EmailService
    email = guest_films.signed_in_email()
    if request.method == 'POST':
        asked = request.form.get('email', '').strip().lower()
        if len(asked) <= 200 and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', asked):
            # Only an email with a paid booking gets a link; the answer never says which.
            if PublicBooking.query.filter(db.func.lower(PublicBooking.customer_email) == asked, PublicBooking.paid_at.isnot(None)).first():
                link = url_for('main.my_films_in', token=guest_films.sign_in_token(asked), _external=True)
                EmailService().send_email(to=asked, subject='Your films page',
                                          body=f'Open your films page:\n\n{link}\n\nThe link works for 30 days.')
        return render_template('my_films.html', email=None, sent=True)
    if not email:
        return render_template('my_films.html', email=None, sent=False)
    orders = guest_films.films_for(email)
    for item in orders:
        item['balance_link'] = (url_for('payment.balance', token=balance_token(item['booking']))
                                if item['booking'].balance_due else None)
    return render_template('my_films.html', email=email, orders=orders)


@main_bp.route('/my-films/in/<token>')
def my_films_in(token):
    from app.services import guest_films
    email = guest_films.email_from_token(token)
    if not email:
        flash('That link has expired. Enter your email for a new one.', 'warning')
        return redirect(url_for('main.my_films'))
    response = redirect(url_for('main.my_films'))
    response.set_cookie(guest_films.COOKIE, guest_films.cookie_value(email), max_age=guest_films.COOKIE_AGE,
                        httponly=True, samesite='Lax', secure=not current_app.debug and not current_app.testing)
    return response


@main_bp.route('/my-films/out', methods=['POST'])
def my_films_out():
    from app.services import guest_films
    response = redirect(url_for('main.my_films'))
    response.delete_cookie(guest_films.COOKIE)
    return response


@main_bp.route('/faq')
def faq():
    """FAQ page"""
    entries = faq_for(current_app.config.get('PRICES_ON_REQUEST'))
    return render_template('faq.html', faq_entries=entries,
                           structured_data=[faq_data(entries)])


@main_bp.route('/is-this-a-snowboard-tour')
def tour_question():
    """The tour question page (GAPS.md G-02): we film your day, we do not run tours."""
    return render_template('tour_question.html')


# The service page (GAPS.md G-18): the three FAQ entries it shows, by question.
SERVICE_FAQ_QUESTIONS = (
    'When is my day fixed?',
    'What if the weather or an injury stops the session?',
    'Do I need my own lift pass and kit?',
)


@main_bp.route('/snowboard-filming-bansko')
def service_page():
    """The service page (GAPS.md G-18): what we do, the packages, the booking steps."""
    from app.utils.seo import priced_packages
    active = Package.get_active_packages()
    entries = [e for q in SERVICE_FAQ_QUESTIONS for e in faq_for(current_app.config.get('PRICES_ON_REQUEST')) if e['question'] == q]
    return render_template('service.html', packages=priced_packages(active), faq_entries=entries,
                           structured_data=[offers_data(active)])


@main_bp.route('/partners')
def partners():
    """For Bansko businesses: what we do and how to work with us."""
    return render_template('partners.html', alpine_page=True)


# The three tips pages (GAPS.md G-18): (endpoint, address, template, link text).
TIPS_PAGES = (
    ('tips_what_to_wear', '/tips/what-to-wear-on-camera', 'tips/what_to_wear_on_camera.html',
     'What to wear on camera'),
    ('tips_best_video', '/tips/getting-the-best-snowboard-video', 'tips/getting_the_best_snowboard_video.html',
     'Getting the best snowboard video'),
    ('tips_holiday_on_film', '/tips/your-bansko-snowboard-holiday-on-film',
     'tips/your_bansko_snowboard_holiday_on_film.html', 'Your Bansko snowboard holiday on film'),
)


def _tips_view(template, path, label):
    def view():
        return render_template(template, tips_pages=TIPS_PAGES, structured_data=[article_data(label, path)])
    return view


for _endpoint, _path, _template, _label in TIPS_PAGES:
    main_bp.add_url_rule(_path, _endpoint, _tips_view(_template, _path, _label))


@main_bp.route('/booking-terms')
def booking_terms():
    """The booking terms page (GAPS.md G-10): the body is fixed word for word."""
    return render_template('booking_terms.html')


@main_bp.route('/privacy')
def privacy():
    """The privacy page (GAPS.md G-17): what the site stores and why. Draft for the legal check."""
    return render_template('privacy.html')


@main_bp.route('/showcase')
def showcase():
    """The showcase switch (GAPS.md G-10): the homepage journey with no booking parts.

    Kept out of search, the sitemap and the navigation: it is shown to a resort.
    """
    from app.experience.content import build_experience, VERSION
    from app.experience.public import showcase_experience
    experience = showcase_experience(build_experience(
        Video.get_featured_videos(limit=6), [], url_for('main.gallery'),
        lambda ident: url_for('main.package_detail', package_id=ident)))
    response = current_app.make_response(render_template(
        'index.html', experience=experience, experience_version=VERSION,
        testimonials=[], showcase=True))
    response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    return response


@main_bp.route('/feedback', methods=['GET', 'POST'])
@limiter.limit("10 per hour")
def feedback():
    """Public feedback form. Accepts {rating 1-5, text, email (optional)}.

    Shows the thanks template on success; redisplays the form with inline
    errors on invalid input. Stored in the `feedback` table; reviewed via
    the admin shell for now (no admin UI yet — see launch-prime HANDOFF).
    """
    from app.models.feedback import Feedback

    if request.method == 'POST':
        rating_raw = (request.form.get('rating') or '').strip()
        text = (request.form.get('text') or '').strip()
        email = (request.form.get('email') or '').strip().lower()

        errors = {}
        try:
            rating = int(rating_raw)
        except ValueError:
            rating = 0
        if rating < 1 or rating > 5:
            errors['rating'] = 'Pick a rating from 1 to 5.'
        if not (10 <= len(text) <= 2000):
            errors['text'] = 'Say a sentence or two (10-2000 characters).'
        if email:
            email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            if len(email) > 200 or not re.fullmatch(email_regex, email):
                errors['email'] = 'That email address does not look right. Leave it blank if you prefer.'

        if errors:
            return render_template(
                'feedback.html',
                errors=errors,
                values={'rating': rating_raw, 'text': text, 'email': email},
            ), 400

        entry = Feedback(
            rating=rating,
            text=text,
            email=email or None,
            user_agent=(request.headers.get('User-Agent') or '')[:500],
            ip_address=(request.remote_addr or '')[:64],
        )
        db.session.add(entry)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            current_app.logger.exception('Feedback save failed')
            flash('We could not save that just now. Please try again.', 'danger')
            return render_template(
                'feedback.html',
                errors={},
                values={'rating': rating_raw, 'text': text, 'email': email},
            ), 500

        return render_template('feedback_thanks.html', entry=entry), 200

    return render_template('feedback.html', errors={}, values={})


# API endpoints for AJAX requests

@main_bp.route('/api/videos')
def api_videos():
    """API endpoint to get videos with filters"""
    location = request.args.get('location', None)
    style = request.args.get('style', None)
    level = request.args.get('level', None)
    limit = request.args.get('limit', 12, type=int)

    videos = Video.get_by_filters(location=location, style=style, level=level, limit=limit)

    return jsonify({
        'success': True,
        'videos': [video.to_dict() for video in videos],
        'count': len(videos)
    })


@main_bp.route('/api/packages')
def api_packages():
    """API endpoint to get all active packages"""
    packages = Package.get_active_packages()
    rows = [pkg.to_dict() for pkg in packages]
    if current_app.config.get('PRICES_ON_REQUEST'):
        # The pages say "Price on request"; this address must not give the number away either.
        for row in rows:
            row['price'] = None

    return jsonify({
        'success': True,
        'packages': rows
    })


@main_bp.route('/api/testimonials')
def api_testimonials():
    """API endpoint to get testimonials"""
    limit = request.args.get('limit', 10, type=int)
    testimonials = Testimonial.get_recent_testimonials(limit=limit)

    return jsonify({
        'success': True,
        'testimonials': [test.to_dict() for test in testimonials],
        'average_rating': Testimonial.get_average_rating()
    })


@main_bp.route('/api/video/<int:video_id>/like', methods=['POST'])
@limiter.limit("10 per minute")
def like_video(video_id):
    """API endpoint to like a video"""
    video = Video.query.get_or_404(video_id)
    video.increment_likes()

    return jsonify({
        'success': True,
        'like_count': video.like_count
    })


def _back_to_their_page():
    """Where the visitor was when they used a footer form: their own page on this site, never another site."""
    from urllib.parse import urlsplit
    ref = urlsplit(request.referrer or '')
    if ref.netloc == request.host and ref.path.startswith('/') and not ref.path.startswith('//'):
        return ref.path
    return url_for('main.index')


@main_bp.route('/newsletter/subscribe', methods=['POST'])
@limiter.limit("30 per hour")
def newsletter_subscribe():
    """Subscribe to newsletter"""
    email = request.form.get('email', '').strip().lower()
    
    # Validate email
    email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not email or len(email) > 120 or not re.fullmatch(email_regex, email):
        flash('Please enter a valid email address.', 'danger')
        return redirect(_back_to_their_page())
    
    try:
        # Check if already subscribed
        existing = Newsletter.query.filter_by(email=email).first()
        if existing:
            if existing.is_active:
                flash('You are already subscribed to our newsletter!', 'info')
            else:
                # Reactivate subscription
                existing.is_active = True
                db.session.commit()
                flash('Welcome back! Your subscription has been reactivated.', 'success')
        else:
            # Create new subscription
            subscriber = Newsletter(email=email)
            db.session.add(subscriber)
            db.session.commit()
            
            # Send onboarding welcome (first of a 3-email sequence; the
            # feature-intro and feedback-request templates ship with the
            # project but are not auto-fired until drip scheduling lands).
            try:
                from app.services.email_service import EmailService
                base_url = (current_app.config.get('BASE_URL') or '').rstrip('/')
                EmailService().send_email(
                    to=email,
                    subject='Welcome to Momentum Crew!',
                    template='onboarding_welcome',
                    email=email,
                    base_url=base_url or site_root(),
                )
            except Exception as e:
                current_app.logger.error(f'Newsletter welcome email error: {str(e)}')
            
            flash('Thanks for subscribing! Your email has been added to our list.', 'success')
        
        return redirect(_back_to_their_page())
        
    except IntegrityError:
        db.session.rollback()
        flash('You are already subscribed!', 'info')
        return redirect(_back_to_their_page())
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'Newsletter subscription error: {str(e)}')
        flash('An error occurred. Please try again later.', 'danger')
        return redirect(_back_to_their_page())


# ============== WAIVER ROUTES ==============

@main_bp.route('/waiver/<token>')
def waiver_form(token):
    """Display waiver form for signing"""
    # Decode token to get booking ID
    try:
        booking_id = decode_waiver_token(token)
        booking = Booking.query.get_or_404(booking_id)
    except:
        flash('Invalid or expired waiver link.', 'danger')
        return redirect(url_for('main.index'))
    
    # Check if already signed
    existing_waiver = Waiver.get_by_booking(booking_id)
    if existing_waiver:
        return render_template(
            'waiver_complete.html',
            booking=booking,
            waiver=existing_waiver
        )
    
    return render_template(
        'waiver.html',
        booking=booking,
        token=token,
        waiver_text=WAIVER_TEXT,
        waiver_version=CURRENT_WAIVER_VERSION
    )


@main_bp.route('/waiver/<token>', methods=['POST'])
@limiter.limit("5 per hour")
def waiver_submit(token):
    """Process waiver signature submission"""
    # Decode token to get booking ID
    try:
        booking_id = decode_waiver_token(token)
        booking = Booking.query.get_or_404(booking_id)
    except:
        flash('Invalid or expired waiver link.', 'danger')
        return redirect(url_for('main.index'))
    
    # Check if already signed
    if Waiver.is_signed(booking_id):
        flash('This waiver has already been signed.', 'info')
        return redirect(url_for('main.waiver_form', token=token))
    
    # Get form data
    legal_name = request.form.get('legal_name', '').strip()
    agreement = request.form.get('agreement')
    
    # Validate
    if not 3 <= len(legal_name) <= 100:
        flash('Please enter your full legal name.', 'danger')
        return redirect(url_for('main.waiver_form', token=token))
    
    if not agreement:
        flash('You must agree to the terms to proceed.', 'danger')
        return redirect(url_for('main.waiver_form', token=token))
    
    # Get client info
    ip_address = request.remote_addr
    if ip_address:
        ip_address = ip_address.split(',')[0].strip()  # Get first IP if multiple
    user_agent = request.headers.get('User-Agent', '')[:500]  # Limit length
    
    # Get client name/email from booking
    client_name = booking.user.name if booking.user else 'Unknown'
    client_email = booking.user.email if booking.user else 'unknown@unknown.com'
    
    try:
        # Create waiver record
        waiver = Waiver(
            booking_id=booking_id,
            client_name=client_name,
            client_email=client_email,
            legal_name_signature=legal_name,
            ip_address=ip_address,
            user_agent=user_agent,
            waiver_version=CURRENT_WAIVER_VERSION,
            signed_at=utc_now()
        )
        db.session.add(waiver)
        
        # Update booking status
        booking.waiver_signed = True
        
        db.session.commit()
        
        # Send confirmation email
        try:
            from app.services.email_service import EmailService
            email_service = EmailService()
            email_service.send_email(
                to=client_email,
                subject='Waiver Signed - Momentum Crew',
                template='waiver_confirmation',
                client_name=client_name,
                legal_name=legal_name,
                signed_at=waiver.signed_at,
                booking=booking
            )
        except Exception as e:
            current_app.logger.error(f'Waiver confirmation email error: {str(e)}')
        
        flash('Thank you! Your waiver has been signed successfully.', 'success')
        return render_template(
            'waiver_complete.html',
            booking=booking,
            waiver=waiver
        )
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'Waiver submission error: {str(e)}')
        flash('An error occurred. Please try again.', 'danger')
        return redirect(url_for('main.waiver_form', token=token))


@main_bp.route('/waiver/standalone', methods=['GET', 'POST'])
def waiver_standalone():
    """Standalone waiver for walk-ins without a booking"""
    if request.method == 'GET':
        return render_template(
            'waiver_standalone.html',
            waiver_text=WAIVER_TEXT,
            waiver_version=CURRENT_WAIVER_VERSION
        )
    
    # POST - process submission
    legal_name = request.form.get('legal_name', '').strip()
    client_name = request.form.get('client_name', '').strip()
    client_email = request.form.get('client_email', '').strip().lower()
    agreement = request.form.get('agreement')
    
    # Validate
    if not 3 <= len(legal_name) <= 100:
        flash('Please enter your full legal name.', 'danger')
        return redirect(url_for('main.waiver_standalone'))
    
    if len(client_email) > 200 or len(client_name) > 100 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', client_email):
        flash('Please enter a valid email address.', 'danger')
        return redirect(url_for('main.waiver_standalone'))
    
    if not agreement:
        flash('You must agree to the terms to proceed.', 'danger')
        return redirect(url_for('main.waiver_standalone'))
    
    # Get client info
    ip_address = request.remote_addr
    if ip_address:
        ip_address = ip_address.split(',')[0].strip()
    user_agent = request.headers.get('User-Agent', '')[:500]
    
    try:
        # Create waiver record (without booking)
        waiver = Waiver(
            booking_id=None,
            client_name=client_name or legal_name,
            client_email=client_email,
            legal_name_signature=legal_name,
            ip_address=ip_address,
            user_agent=user_agent,
            waiver_version=CURRENT_WAIVER_VERSION,
            signed_at=utc_now(),
            # GAPS.md G-08: the same separate, optional box; unticked means no.
            may_post=request.form.get('may_post') == 'on',
            may_post_at=utc_now()
        )
        db.session.add(waiver)
        db.session.commit()
        
        flash('Thank you! Your waiver has been signed successfully.', 'success')
        return render_template(
            'waiver_complete.html',
            booking=None,
            waiver=waiver
        )
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'Standalone waiver error: {str(e)}')
        flash('An error occurred. Please try again.', 'danger')
        return redirect(url_for('main.waiver_standalone'))


def generate_waiver_token(booking_id):
    """Generate a secure token for waiver link"""
    secret = current_app.config.get('SECRET_KEY', 'default-secret')
    data = f"{booking_id}-{secret}"
    return hashlib.sha256(data.encode()).hexdigest()[:32]


def decode_waiver_token(token):
    """Decode waiver token - for now just look up booking by checking all"""
    # In production, you'd want to store token->booking_id mapping
    # For now, iterate through recent bookings to find match
    from app.models.booking import Booking
    bookings = Booking.query.order_by(Booking.created_at.desc()).limit(1000).all()
    for booking in bookings:
        if generate_waiver_token(booking.id) == token:
            return booking.id
    raise ValueError("Invalid token")


@main_bp.route('/favicon.ico')
@limiter.exempt
def favicon():
    return redirect(url_for('static', filename='images/logo.png'), code=302)


@main_bp.route('/health')
def health_check():
    """
    Health check endpoint for monitoring and load balancers
    Returns JSON with status of critical services
    """
    from app import db
    
    health_status = {
        'status': 'healthy',
        'services': {},
        'version': '1.0.0',
    }
    
    # Check database connectivity
    try:
        db.session.execute(db.text('SELECT 1'))
        health_status['services']['database'] = 'ok'
    except Exception:
        # The reason goes to the log, never to the public answer (it can name the database host).
        current_app.logger.exception('Health check: database unreachable')
        health_status['services']['database'] = 'error'
        health_status['status'] = 'unhealthy'
    
    # GAPS.md G-06: whether bookings survive a restart
    try:
        from app.services.bookings_kept import bookings_are_kept
        health_status['bookings_kept'] = bookings_are_kept()
    except Exception:
        health_status['bookings_kept'] = False

    # Return appropriate status code
    status_code = 200 if health_status['status'] == 'healthy' else 503
    
    return jsonify(health_status), status_code

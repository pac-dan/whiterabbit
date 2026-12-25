from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, current_app, abort
from flask_login import login_required, current_user
from functools import wraps
from app import db
from app.models.user import User
from app.models.booking import Booking  # legacy (user-login flow)
from app.models.public_booking import PublicBooking
from app.models.public_booking_waiver import PublicBookingWaiver
from app.models.package import Package
from app.models.video import Video
from app.models.testimonial import Testimonial
from app.models.waiver import Waiver
from app.utils.validators import (
    validate_required, validate_price, validate_integer,
    validate_youtube_id, validate_url, validate_rating,
    validate_text_length, sanitize_string
)
from datetime import datetime, timedelta
from app.utils.clock import utc_now
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from app.services.admin_forms import SCHEMAS, validate_record
from app.models.package_schedule import PackageSchedule
from app.services.email_service import EmailService
from app.services.bookings_kept import payments_closed
from urllib.parse import urlparse

admin_bp = Blueprint('admin', __name__)


def admin_required(f):
    """Decorator to require admin access"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin or not current_user.is_active:
            flash('You do not have permission to access this page.', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function


@admin_bp.route('/')
@login_required
@admin_required
def dashboard():
    """Admin dashboard with overview statistics"""
    # Get statistics
    total_users = User.query.count()
    total_bookings = PublicBooking.query.count()
    total_videos = Video.query.count()
    total_testimonials = Testimonial.query.count()

    # Get revenue statistics
    revenue_cents = db.session.query(func.coalesce(func.sum(PublicBooking.amount_cents), 0))\
        .filter(PublicBooking.status.in_(['paid', 'waiver_signed', 'date_requested', 'scheduled', 'completed']))\
        .scalar()
    total_revenue = float(revenue_cents or 0) / 100.0

    # Get upcoming bookings
    upcoming_bookings = PublicBooking.query.filter(
        PublicBooking.calendly_event_start.isnot(None),
        PublicBooking.calendly_event_start >= utc_now()
    ).order_by(PublicBooking.calendly_event_start.asc()).limit(10).all()

    # Get recent bookings
    recent_bookings = PublicBooking.query.order_by(PublicBooking.created_at.desc()).limit(10).all()

    # Get booking statistics by status
    booking_stats = db.session.query(
        PublicBooking.status,
        func.count(PublicBooking.id).label('count')
    ).group_by(PublicBooking.status).all()

    return render_template(
        'admin/dashboard.html',
        bookings_not_kept=payments_closed(),
        total_users=total_users,
        total_bookings=total_bookings,
        total_videos=total_videos,
        total_testimonials=total_testimonials,
        total_revenue=total_revenue,
        upcoming_bookings=upcoming_bookings,
        recent_bookings=recent_bookings,
        booking_stats=dict(booking_stats)
    )


# Booking Management

@admin_bp.route('/bookings')
@login_required
@admin_required
def bookings():
    """Manage all bookings"""
    status_filter = request.args.get('status', None)
    page = request.args.get('page', 1, type=int)

    query = PublicBooking.query

    if status_filter:
        query = query.filter_by(status=status_filter)

    bookings = query.order_by(PublicBooking.created_at.desc())\
        .paginate(page=page, per_page=current_app.config['ADMIN_ITEMS_PER_PAGE'], error_out=False)

    return render_template(
        'admin/bookings.html',
        bookings=bookings,
        status_filter=status_filter
    )


@admin_bp.route('/bookings/<int:booking_id>')
@login_required
@admin_required
def view_booking(booking_id):
    """View and manage a specific booking"""
    booking = PublicBooking.query.get_or_404(booking_id)
    waiver_links = PublicBookingWaiver.query.filter_by(public_booking_id=booking_id).all()
    waiver_ids = [wl.waiver_id for wl in waiver_links]
    waivers = Waiver.query.filter(Waiver.id.in_(waiver_ids)).order_by(Waiver.signed_at.desc()).all() if waiver_ids else []
    from app.services.checkout_service import balance_token
    return render_template('admin/booking_detail.html', booking=booking, waivers=waivers,
                           guest_link=_guest_link(booking) if booking.customer_email else None,
                           balance_link=url_for('payment.balance', token=balance_token(booking), _external=True))


@admin_bp.route('/bookings/<int:booking_id>/update-status', methods=['POST'])
@login_required
@admin_required
def update_booking_status(booking_id):
    """Update booking status"""
    booking = PublicBooking.query.get_or_404(booking_id)
    new_status = request.form.get('status')
    admin_notes = request.form.get('admin_notes')

    if new_status not in ('paid', 'waiver_signed', 'date_requested', 'scheduled', 'cancelled') or not booking.paid_at:
        flash('Choose a valid status for a verified paid order.', 'danger')
        return redirect(url_for('admin.view_booking', booking_id=booking_id))
    if new_status == 'waiver_signed' and not booking.latest_waiver_id:
        flash('This order has no signed waiver.', 'danger')
        return redirect(url_for('admin.view_booking', booking_id=booking_id))
    if new_status == 'date_requested' and not booking.date_requested_at:
        flash('This order has no days asked for yet.', 'danger')
        return redirect(url_for('admin.view_booking', booking_id=booking_id))
    if new_status == 'scheduled':
        try:
            booking.calendly_event_start = datetime.strptime(request.form.get('scheduled_at', ''), '%Y-%m-%dT%H:%M')
            booking.calendly_timezone = 'UTC'
        except ValueError:
            flash('Enter the confirmed session date and time in UTC.', 'danger')
            return redirect(url_for('admin.view_booking', booking_id=booking_id))
    booking.status = new_status
    if admin_notes is not None: booking.admin_notes = admin_notes[:10000]
    db.session.commit()
    flash('Booking updated successfully.', 'success')

    return redirect(url_for('admin.view_booking', booking_id=booking_id))


@admin_bp.route('/bookings/<int:booking_id>/may-post-no', methods=['POST'])
@login_required
@admin_required
def set_may_post_no(booking_id):
    """GAPS.md G-08: staff can set permission to post to no, never to yes."""
    booking = PublicBooking.query.get_or_404(booking_id)
    booking.may_post, booking.may_post_at = False, utc_now()
    db.session.commit()
    flash('May post: no. Clips that show this guest must not be posted.', 'success')
    return redirect(url_for('admin.view_booking', booking_id=booking_id))


@admin_bp.route('/bookings/<int:booking_id>/send-emails-again', methods=['POST'])
@login_required
@admin_required
def send_booking_emails_again(booking_id):
    """GAPS.md G-09: staff send again whichever booking email has not gone yet."""
    from app.services.booking_emails import send_booking_emails
    booking = PublicBooking.query.get_or_404(booking_id)
    if not booking.date_requested_at:
        flash('This order has no days asked for yet, so there is nothing to send.', 'danger')
        return redirect(url_for('admin.view_booking', booking_id=booking_id))
    sent = send_booking_emails(booking)
    if all(sent.values()):
        flash('Both booking emails are sent.', 'success')
    else:
        unsent = ' and '.join(name for name in ('guest', 'staff') if not sent[name])
        flash(f'The {unsent} email did not send. Check the mail settings and try again.', 'danger')
    return redirect(url_for('admin.view_booking', booking_id=booking_id))


@admin_bp.route('/crew-spot', methods=['GET', 'POST'])
@login_required
@admin_required
def crew_spot():
    """Pick the run the crew is on today; it lights up on the mountain map."""
    from app.models.crew_spot import CrewSpot
    from app.services import mountain_map as data
    row = db.session.get(CrewSpot, 1) or CrewSpot(id=1)
    if request.method == 'POST':
        ref = request.form.get('run_ref', '').strip()
        row.run_ref = ref if ref in data.run_refs() else None
        row.note = request.form.get('note', '').strip()[:200] or None
        db.session.add(row)
        db.session.commit()
        flash('Crew spot saved.' if row.run_ref else 'Crew spot cleared.', 'success')
        return redirect(url_for('admin.crew_spot'))
    return render_template('admin/crew_spot.html', spot=row, runs=data.runs())


@admin_bp.route('/crew-map', methods=['GET', 'POST'])
@login_required
@admin_required
def crew_map():
    """Lifts open or closed (the resort's word, or ours), run tags waiting for a yes, and the pings live on the map."""
    from app.services import conditions, crew, lift_status, run_tags, rider_reports
    from app.services import mountain_map as data
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'lift' and lift_status.overrule(request.form.get('name', ''), request.form.get('staff', '')):
            flash('Lift saved.', 'success')
        elif action == 'end-ping':
            ping = db.session.get(crew.CrewPing, request.form.get('ping_id', type=int) or 0)
            if ping:
                ping.expires_at = utc_now()
                db.session.commit()
                flash('Ping removed.', 'success')
        elif action in ('tag-yes', 'tag-no') and run_tags.review(request.form.get('tag_id', type=int) or 0, action == 'tag-yes'):
            flash('Tag is on the map.' if action == 'tag-yes' else 'Tag binned.', 'success')
        elif action == 'end-report' and rider_reports.remove(request.form.get('report_id', type=int) or 0):
            flash('Report removed.', 'success')
        elif action == 'tag-add':
            tag, message = run_tags.suggest(None, request.form.get('run', ''), request.form.get('text', ''), staff=True)
            flash(message, 'success' if tag else 'error')
        return redirect(url_for('admin.crew_map') + ('#tags' if action and action.startswith('tag') else ''))
    lift_status.refresh_if_old()
    return render_template('admin/crew_map.html', board=lift_status.board(), pings=crew.live_pings(),
                           kinds=crew.KINDS, code=crew.crew_code(), waiting=run_tags.waiting(),
                           live_tags=run_tags.live(), runs=data.runs(), reports=rider_reports.live_reports(), weather=conditions.board())


@admin_bp.route('/members', methods=['GET', 'POST'])
@login_required
@admin_required
def members():
    """Who has signed in to the map, what members have flagged (clips, meetups, snow reports), battles running, and meetups. Ban, pull, put back."""
    from datetime import timedelta
    from app.models.crew_ping import CrewRider
    from app.models.map_spot import SpotClip
    from app.models.members import SpotBattle, Meetup
    from app.services import conditions, crew, tricks, meetups
    if request.method == 'POST':
        action, number = request.form.get('action'), request.form.get('id', type=int) or 0
        rider = db.session.get(CrewRider, number) if action in ('ban', 'unban') else None
        clip = db.session.get(SpotClip, number) if action in ('pull-clip', 'keep-clip') else None
        if rider:
            crew.ban(rider, action == 'ban')
            flash(f'{rider.name} is off the map.' if action == 'ban' else f'{rider.name} is back on the map.', 'success')
        elif clip:
            if action == 'pull-clip':
                tricks.hide_clip(clip, 'staff')
                tricks.MemberReport.query.filter_by(kind='clip', target_id=clip.id, status='new').update({'status': 'pulled'})
                db.session.commit()
            else:
                tricks.show_clip(clip)
            flash('Clip pulled.' if action == 'pull-clip' else 'Clip is back up.', 'success')
        elif action in ('pull-meetup', 'keep-meetup') and meetups.staff_set(number, 'pulled' if action == 'pull-meetup' else 'live'):
            flash('Meetup pulled.' if action == 'pull-meetup' else 'Meetup is back up.', 'success')
        elif action in ('pull-snow', 'keep-snow') and conditions.staff_set(number, 'pulled' if action == 'pull-snow' else 'live'):
            flash('Report pulled.' if action == 'pull-snow' else 'Report is back up.', 'success')
        elif action == 'end-battle' and tricks.end_now(number):
            flash('Battle ended and counted.', 'success')
        return redirect(url_for('admin.members'))
    tricks.settle()
    conditions.sweep()                  # flags on snow reports from before today stop waiting
    everyone = CrewRider.query.filter(CrewRider.google_sub.isnot(None)).order_by(CrewRider.id.desc()).all()
    if request.args.get('csv'):
        import csv, io
        out = io.StringIO()
        sheet = csv.writer(out)
        sheet.writerow(['name', 'email', 'joined', 'last sign-in', 'news by email', 'banned'])
        for r in everyone:
            sheet.writerow([r.name, r.email, r.created_at.strftime('%Y-%m-%d'), r.login_at.strftime('%Y-%m-%d') if r.login_at else '',
                            'yes' if r.news_ok else 'no', 'yes' if r.banned_at else ''])
        return current_app.response_class(out.getvalue(), mimetype='text/csv', headers={
            'Content-Disposition': 'attachment; filename=crew-members.csv', 'Cache-Control': 'no-store'})
    week = utc_now() - timedelta(days=7)
    counts = {'all': len(everyone), 'week': sum(1 for r in everyone if r.created_at > week),
              'news': sum(1 for r in everyone if r.news_ok), 'back': sum(1 for r in everyone if r.login_at and r.login_at > week),
              'old': CrewRider.query.filter(CrewRider.google_sub.is_(None)).count()}
    return render_template('admin/members.html', members=everyone, counts=counts, google=bool(crew.google_client_id()),
                           reports=tricks.waiting_reports(), battles=SpotBattle.query.filter_by(status='open').all(),
                           meetups=Meetup.query.filter(Meetup.starts_at > utc_now() - timedelta(hours=3)).order_by(Meetup.starts_at).all(),
                           hidden=SpotClip.query.filter(SpotClip.hidden.isnot(None)).order_by(SpotClip.id.desc()).limit(30).all(),
                           days=tricks.battle_days(), votes=tricks._votes, said=conditions.sentence, where=conditions.WHERE)


@admin_bp.route('/spots', methods=['GET', 'POST'])
@admin_bp.route('/spots/<int:spot_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def spots(spot_id=None):
    """Named places on the mountain map, each with a rider's clip. Staff add every one."""
    from app.models.map_spot import MapSpot, SpotClip, SpotOffer
    from app.services import mountain_map as data
    from app.services.guest_films import youtube_id
    spot = db.session.get(MapSpot, spot_id) if spot_id else None
    if spot_id and not spot:
        abort(404)
    form = request.form
    text = lambda key, size: form.get(key, '').strip()[:size]
    link = lambda key: text(key, 300) if text(key, 300).startswith(('https://', 'http://')) else None

    def clip_from_form():
        video = youtube_id(form.get('video', '').strip())
        if not (video and text('rider', 80)):
            flash('That needs a rider and a YouTube link (youtube.com or youtu.be).', 'danger')
            return None
        return SpotClip(rider=text('rider', 80), trick=text('trick', 120) or None, youtube_id=video)

    if request.method == 'POST':
        action = form.get('action')
        offer = db.session.get(SpotOffer, form.get('offer_id', type=int) or 0) if (action or '').startswith('offer-') else None
        if offer and offer.status == 'new':
            clip = SpotClip(rider=offer.rider, trick=offer.trick, youtube_id=offer.youtube_id)
            home = db.session.get(MapSpot, form.get('to_spot', type=int) or 0)
            if action == 'offer-no':
                offer.status = 'no'
                flash('Clip turned down. Nothing went on the map.', 'success')
            elif action == 'offer-add' and home:
                clip.spot, offer.status = home, 'live'
                db.session.add(clip)
                flash(f'{offer.rider} now holds {home.name}.', 'success')
            elif action == 'offer-new':
                made = MapSpot(name=text('name', 80) or offer.title()[:80], lat=offer.lat, lon=offer.lon, clips=[clip])
                offer.status = 'live'
                db.session.add(made)
                flash(f'{made.name} is on the map.', 'success')
            db.session.commit()
            return redirect(url_for('admin.spots'))
        if action == 'new':
            try:
                lat, lon = float(form.get('lat', '')), float(form.get('lon', ''))
            except ValueError:
                return redirect(url_for('admin.spots'))
            clip = clip_from_form()
            if not (clip and text('name', 80) and data.on_the_map(lon, lat)):
                if clip:
                    flash('That needs a name and a place on the map.', 'danger')
                return redirect(url_for('admin.spots', lat=lat, lon=lon))
            spot = MapSpot(name=text('name', 80), lat=lat, lon=lon, sponsor_name=text('sponsor_name', 80) or None,
                           sponsor_url=link('sponsor_url'), clips=[clip])
            db.session.add(spot)
            db.session.commit()
            flash(f'{spot.name} is on the map.', 'success')
        elif spot and action == 'save':
            spot.name = text('name', 80) or spot.name
            spot.sponsor_name, spot.sponsor_url = text('sponsor_name', 80) or None, link('sponsor_url')
            spot.is_live = form.get('is_live') == 'yes'
            db.session.commit()
            flash('Spot saved.', 'success')
        elif spot and action == 'clip':
            clip = clip_from_form()
            if clip:
                clip.spot = spot
                db.session.add(clip)
                db.session.commit()
                flash(f'{clip.rider} now holds {spot.name}.', 'success')
        elif spot and action == 'drop-clip':
            clip = db.session.get(SpotClip, form.get('clip_id', type=int) or 0)
            if clip and clip.spot_id == spot.id:
                db.session.delete(clip)
                db.session.commit()
                flash('Clip removed.', 'success')
        elif spot and action == 'delete' and form.get('sure') == 'yes':
            db.session.delete(spot)
            db.session.commit()
            flash('Spot removed.', 'success')
            return redirect(url_for('admin.spots'))
        return redirect(url_for('admin.spots', spot_id=spot.id) if spot else url_for('admin.spots'))
    place = None
    lat, lon = request.args.get('lat', type=float), request.args.get('lon', type=float)
    if not spot and lat is not None and lon is not None and data.on_the_map(lon, lat):
        place = {'lat': lat, 'lon': lon, 'words': request.args.get('near', '')[:160] or f'{lat:.5f}, {lon:.5f}.'}
    spots_all = MapSpot.query.order_by(MapSpot.id.desc()).all()
    km = lambda a, b: (((a.lat - b.lat) * 110.5) ** 2 + ((a.lon - b.lon) * 83.0) ** 2) ** .5
    offers = [{'offer': o, 'near': sorted((s for s in spots_all if km(s, o) <= .2), key=lambda s: km(s, o))[:3]}
              for o in SpotOffer.query.filter_by(status='new').order_by(SpotOffer.id).all()]
    return render_template('admin/spots.html', spot=spot, place=place, spots=spots_all, offers=offers)


def _guest_link(booking):
    from app.services.guest_films import sign_in_token
    return url_for('main.my_films_in', token=sign_in_token(booking.customer_email), _external=True)


@admin_bp.route('/bookings/<int:booking_id>/balance-paid', methods=['POST'])
@login_required
@admin_required
def mark_balance_paid(booking_id):
    """Staff record that the guest paid the second half in cash."""
    booking = PublicBooking.query.get_or_404(booking_id)
    if booking.balance_due and booking.paid_at:
        booking.balance_paid_at, booking.balance_method = utc_now(), 'cash'
        db.session.commit()
        flash('The rest is marked as paid in cash.', 'success')
    return redirect(url_for('admin.view_booking', booking_id=booking_id))


@admin_bp.route('/bookings/<int:booking_id>/deliver', methods=['POST'])
@login_required
@admin_required
def deliver_booking(booking_id):
    """Mark booking as completed and add video links"""
    booking = PublicBooking.query.get_or_404(booking_id)
    links = [line.strip() for line in request.form.get('video_links', '').splitlines() if line.strip()]
    if booking.balance_due:
        flash('The rest is not paid yet. Films go out once the full price is paid.', 'danger')
        return redirect(url_for('admin.view_booking', booking_id=booking_id))
    if not booking.paid_at or not booking.customer_email or not links or any(urlparse(link).scheme != 'https' or not urlparse(link).hostname for link in links):
        flash('A verified order, customer email and valid HTTPS film links are required.', 'danger')
        return redirect(url_for('admin.view_booking', booking_id=booking_id))
    booking.video_links = '\n'.join(links)
    db.session.commit()
    if booking.delivered_at and request.form.get('resend') != 'on':
        flash('Delivery already sent. Select resend to send it again.', 'info')
    elif EmailService().send_email(to=booking.customer_email, subject='Your Momentum Crew films', body=f'Your films for {booking.package_name} are ready.\n\nWatch them on your own page:\n{_guest_link(booking)}\n\nOr use the links:\n{booking.video_links}\n\nThank you for riding with us.'):
        booking.status = 'completed'
        booking.delivered_at = utc_now()
        db.session.commit()
        flash('Film links emailed to the customer.', 'success')
    else:
        flash('Links saved, but email delivery failed. Check mail settings and retry; delivery is not marked complete.', 'warning')
    return redirect(url_for('admin.view_booking', booking_id=booking_id))


def _edit_record(kind, record=None):
    model, endpoint = {'package': (Package, 'admin.packages'), 'video': (Video, 'admin.videos'), 'testimonial': (Testimonial, 'admin.testimonials')}[kind]
    calendar = db.session.get(PackageSchedule, record.id) if kind == 'package' and record else None
    if request.method == 'POST':
        values, errors = validate_record(kind, request.form)
        if not errors:
            record = record or model()
            calendar_url = values.pop('calendly_url', '')
            for key, value in values.items(): setattr(record, key, value)
            if kind == 'video' and not record.is_comparison:
                record.before_youtube_id = record.after_youtube_id = None
            db.session.add(record)
            try:
                db.session.flush()
                if kind == 'package':
                    calendar = calendar or PackageSchedule(package_id=record.id)
                    calendar.calendly_url = calendar_url
                    db.session.add(calendar)
                db.session.commit()
                flash('Saved successfully.', 'success')
                return redirect(url_for(endpoint))
            except IntegrityError:
                db.session.rollback()
                errors.append('This record already exists. Check the video ID or other unique fields.')
        for error in errors: flash(error, 'danger')
    values = {field[0]: getattr(record, field[0], field[5]) if record else field[5] for field in SCHEMAS[kind]}
    if kind == 'package': values['calendly_url'] = calendar.calendly_url if calendar else ''
    if request.method == 'POST':
        values.update({f[0]: request.form.get(f[0], '') == 'on' if f[2] == 'checkbox' else request.form.get(f[0], '') for f in SCHEMAS[kind]})
    return render_template('admin/record_form.html', kind=kind, record=record, fields=SCHEMAS[kind], values=values)


# Package Management

@admin_bp.route('/packages')
@login_required
@admin_required
def packages():
    """Manage packages"""
    packages = Package.query.order_by(Package.display_order, Package.name).all()
    return render_template('admin/packages.html', packages=packages)


@admin_bp.route('/packages/new', methods=['GET', 'POST'])
@login_required
@admin_required
def new_package():
    return _edit_record('package')


@admin_bp.route('/packages/<int:package_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_package(package_id):
    return _edit_record('package', Package.query.get_or_404(package_id))


@admin_bp.route('/packages/<int:package_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_package(package_id):
    """Delete a package"""
    package = Package.query.get_or_404(package_id)

    # Check if package has bookings
    if package.booking_count > 0 or PublicBooking.query.filter_by(package_key=str(package.id)).first():
        flash('Cannot delete package with existing bookings. Deactivate it instead.', 'warning')
        return redirect(url_for('admin.packages'))

    PackageSchedule.query.filter_by(package_id=package.id).delete()
    db.session.delete(package)
    db.session.commit()

    flash('Package deleted successfully.', 'success')
    return redirect(url_for('admin.packages'))


# Video Management

@admin_bp.route('/videos')
@login_required
@admin_required
def videos():
    """Manage videos"""
    videos = Video.query.order_by(Video.created_at.desc()).all()
    return render_template('admin/videos.html', videos=videos)


@admin_bp.route('/videos/new', methods=['GET', 'POST'])
@login_required
@admin_required
def new_video():
    return _edit_record('video')


@admin_bp.route('/videos/<int:video_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_video(video_id):
    return _edit_record('video', Video.query.get_or_404(video_id))


@admin_bp.route('/videos/<int:video_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_video(video_id):
    """Delete a video"""
    video = Video.query.get_or_404(video_id)
    db.session.delete(video)
    db.session.commit()

    flash('Video deleted successfully.', 'success')
    return redirect(url_for('admin.videos'))


# Testimonial Management

@admin_bp.route('/testimonials')
@login_required
@admin_required
def testimonials():
    """Manage testimonials"""
    testimonials = Testimonial.query.order_by(Testimonial.created_at.desc()).all()
    return render_template('admin/testimonials.html', testimonials=testimonials)


@admin_bp.route('/testimonials/new', methods=['GET', 'POST'])
@login_required
@admin_required
def new_testimonial():
    return _edit_record('testimonial')


@admin_bp.route('/testimonials/<int:testimonial_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_testimonial(testimonial_id):
    return _edit_record('testimonial', Testimonial.query.get_or_404(testimonial_id))


@admin_bp.route('/testimonials/<int:testimonial_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_testimonial(testimonial_id):
    """Delete a testimonial"""
    testimonial = Testimonial.query.get_or_404(testimonial_id)
    db.session.delete(testimonial)
    db.session.commit()

    flash('Testimonial deleted successfully.', 'success')
    return redirect(url_for('admin.testimonials'))


# User Management

@admin_bp.route('/users')
@login_required
@admin_required
def users():
    """Manage users"""
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=users)


@admin_bp.route('/users/<int:user_id>')
@login_required
@admin_required
def view_user(user_id):
    """View user details"""
    user = User.query.get_or_404(user_id)
    user_bookings = Booking.query.filter_by(user_id=user_id).order_by(Booking.booking_date.desc()).all()

    return render_template('admin/user_detail.html', user=user, bookings=user_bookings)


# Waiver Management

@admin_bp.route('/waivers')
@login_required
@admin_required
def waivers():
    """View all signed waivers"""
    all_waivers = Waiver.query.order_by(Waiver.signed_at.desc()).all()

    # Map waiver_id -> public_booking_id (if linked)
    links = PublicBookingWaiver.query.all()
    waiver_to_booking = {l.waiver_id: l.public_booking_id for l in links}

    # Group by email (case-insensitive)
    groups = {}
    for w in all_waivers:
        key = (w.client_email or '').strip().lower()
        groups.setdefault(key, []).append(w)

    waiver_groups = []
    for key, ws in groups.items():
        if not key:
            continue
        ws_sorted = sorted(ws, key=lambda x: x.signed_at or datetime.min, reverse=True)
        latest = ws_sorted[0]
        latest_booking_id = waiver_to_booking.get(latest.id)
        waiver_groups.append({
            'email': latest.client_email,
            'count': len(ws_sorted),
            'latest': latest,
            'latest_booking_id': latest_booking_id
        })

    waiver_groups.sort(key=lambda g: g['latest'].signed_at or datetime.min, reverse=True)

    linked_count = len(waiver_to_booking)
    return render_template('admin/waivers.html', waiver_groups=waiver_groups, total_waivers=len(all_waivers), linked_count=linked_count)


@admin_bp.route('/waivers/email/<path:email>')
@login_required
@admin_required
def waivers_by_email(email):
    """View all waiver signatures for a given email."""
    waivers = Waiver.query.filter(func.lower(Waiver.client_email) == email.strip().lower())\
        .order_by(Waiver.signed_at.desc()).all()
    links = PublicBookingWaiver.query.all()
    waiver_to_booking = {l.waiver_id: l.public_booking_id for l in links}
    return render_template('admin/waiver_email.html', email=email, waivers=waivers, waiver_to_booking=waiver_to_booking)


# Social Media Management (Future Integration)

@admin_bp.route('/readiness')
@login_required
@admin_required
def readiness():
    """Go-live readiness: one Ready / Not ready line per GAPS.md G-11 fact, no secret shown"""
    from app.services.readiness import readiness_lines
    lines = readiness_lines()
    return render_template('admin/readiness.html', lines=lines,
                           ready_count=sum(1 for line in lines if line['ready']))


@admin_bp.route('/inquiries', methods=['GET', 'POST'])
@login_required
@admin_required
def inquiries():
    from app.models.inquiry import Inquiry
    if request.method == 'POST':
        row = Inquiry.query.get_or_404(request.form.get('inquiry_id', type=int))
        row.resolved = request.form.get('resolved') == 'on'
        db.session.commit()
        flash('Enquiry updated.', 'success')
        return redirect(url_for('admin.inquiries'))
    rows = Inquiry.query.order_by(Inquiry.resolved, Inquiry.created_at.desc()).paginate(page=request.args.get('page',1,type=int), per_page=20,error_out=False)
    return render_template('admin/inquiries.html', inquiries=rows)


@admin_bp.route('/subscribers')
@login_required
@admin_required
def subscribers():
    from app.models.newsletter import Newsletter
    rows = Newsletter.query.order_by(Newsletter.subscribed_at.desc()).paginate(page=request.args.get('page',1,type=int),per_page=50,error_out=False)
    return render_template('admin/subscribers.html', subscribers=rows)


@admin_bp.route('/stickers')
@login_required
@admin_required
def stickers():
    """Sticker scan totals per code (GAPS.md G-09): last 30 days and all time."""
    from datetime import timezone
    from app.models.sticker_scan import StickerScan
    since = datetime.now(timezone.utc).date() - timedelta(days=29)
    recent = func.coalesce(func.sum(db.case((StickerScan.day >= since, StickerScan.count), else_=0)), 0)
    total = func.coalesce(func.sum(StickerScan.count), 0)
    rows = (db.session.query(StickerScan.code, recent.label('recent'), total.label('total'))
            .group_by(StickerScan.code).order_by(total.desc(), StickerScan.code).all())
    return render_template('admin/stickers.html', rows=rows)

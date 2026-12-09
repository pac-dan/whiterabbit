# Legal check: wording waiting for review

> 9 Dec 2026: the owners decided not to use a lawyer. Waiver 1.2 replaces 1.1: it adds riding in the company of the crew and crew meetups, a section on the rider's own responsibility (own lift pass, own insurance, resort and FIS rules, off-piste at own risk, 18 or a guardian signs), Bulgarian law, and it no longer claims to exclude liability the law does not allow to be excluded. The booking terms page gained two lines on riding with the crew. The notes below describe 1.1 and the questions that were never put to a lawyer.

Six pieces of public wording need a lawyer's reading before launch. None of
them has had one yet. This list says where each lives, what it says and what
to ask about. The waiver changes, the permission to post and the booking
terms are new in this run (GAPS.md G-07, G-08, G-10) and are drafts written
for this check. Until a lawyer has read them, the readiness page
(`/admin/readiness`) shows `Waiver and booking terms legally checked` as Not
ready; it reads the setting `LEGAL_CHECKED`, which is no unless set. Customers
never see the word "draft".

## Waiver 1.1

- Where: `WAIVER_TEXT` and `CURRENT_WAIVER_VERSION = '1.1'` (draft for this check; waivers signed before 1.1 keep `1.0`) in
  `app/models/waiver.py`. Shown on `/waiver/<token>` (template
  `app/templates/waiver.html`) and `/waiver/standalone` (template
  `app/templates/waiver_standalone.html`). The code itself already carries the
  note "IMPORTANT: Have this reviewed by a lawyer".
- What it says: an assumption of risk, waiver of liability and indemnity
  agreement in eight parts: description of activities (snowboard filming and
  videography, and that Momentum Clips is a film crew that does not direct the
  rider), assumption of risk, release and waiver of liability including
  the company's negligence, indemnification, medical acknowledgment, film and
  photos (no posting without the separate permission box, GAPS.md G-07 and
  G-08), governing law, acknowledgment of understanding, signed by typing a
  full legal name.
- Questions for the lawyer:
  - Does a release that covers the company's own negligence hold under
    Bulgarian law, where the filming takes place?
  - Part 7 names "the jurisdiction where the Services are provided" rather
    than a named country. Should it name Bulgaria?
  - Is a typed full name enough as a signature for this agreement?
  - Part 6 (film and photos) replaced the old media release in 1.1: posting
    needs the separate, unticked permission box. Is that opt-in enough under
    GDPR, and is the take-down promise workable?
  - Does it need a version in Bulgarian, or for minors a parent's signature?
- If the text changes: raise `CURRENT_WAIVER_VERSION`, because signed records
  store the version they agreed to.
- What changed from 1.0 to 1.1 (GAPS.md G-07), the two changes waiting
  for this check:
  - Section 6 "MEDIA RELEASE", which let the company use any footage for any
    purpose, is replaced, word for word, by:
    `6. FILM AND PHOTOS`
    `Momentum Clips films me in order to make my film. Momentum Clips will not post or publish footage that shows me unless I have ticked the separate permission box. I can withdraw that permission at any time by writing to Momentum Clips, and footage already posted will then be taken down.`
  - Section 1 gains one sentence:
    `Momentum Clips is a film crew. It does not guide, teach or supervise my riding, and I choose where and how I ride.`
  - Nothing else in the text changed. Waivers signed before 1.1 keep showing
    `1.0`; the admin booking page shows each signed waiver's version.
- Questions for the lawyer on the changes:
  - Does the new section 6 leave the company free to use footage it needs to
    make and deliver the guest's own film, while ruling out posting?
  - Does the new sentence in section 1 sit well with the release in section
    3, or does saying "I choose where and how I ride" need more?
  - Do guests who signed 1.0 (with the old media release) need to be asked
    again, or can their old consent to use footage simply be ignored?

## Permission to post

- Where: a separate tick box on the booking waiver page (template
  `app/templates/payment/waiver.html`, saved in `app/routes/payment.py`) and
  on the walk-in waiver page `/waiver/standalone` (template
  `app/templates/waiver_standalone.html`, saved in `app/routes/main.py`).
  Stored as `may_post` and `may_post_at` on the booking
  (`app/models/public_booking.py`) and on the walk-in waiver
  (`app/models/waiver.py`). Wording fixed by GAPS.md G-08; checked by
  `tests/test_posting_permission.py`. Draft for this check.
- What it says, exactly, next to a box that starts unticked and is not
  required:
  `You may post clips that show me on Momentum Clips' pages. (Optional. You can change your mind at any time.)`
- How it works: yes or no is stored with the time it was given. The admin
  booking page shows `May post: yes` or `May post: no` and has a staff button
  to set it to no; staff cannot set it to yes. The staff email for a new
  booking says whether posting is allowed. The older session waiver page
  `/waiver/<token>` has no box, so nothing signed there allows posting.
- Questions for the lawyer:
  - Is an unticked, optional box with this wording a valid consent under
    GDPR to post footage that shows a person, and does it need to say where
    clips will be posted (the site, social media) and for how long?
  - When one guest says yes and another rider in the same clip says no (or
    never signed), may the clip be posted at all?
  - Is "write to us" (support address) enough as the way to withdraw, and how
    fast must footage then come down?
  - Is a stored time of the tick enough record of consent, or must the site
    also keep the exact wording shown and the waiver version with it?

## Booking terms

- Where: route `/booking-terms` (`app/routes/main.py`, template
  `app/templates/booking_terms.html`), linked from the footer of every public
  page (`app/templates/base.html`), the package page, the service page, both
  waiver pages and the guest booking email (`app/services/booking_emails.py`).
  Wording fixed by GAPS.md G-02 and G-10; checked by
  `tests/test_booking_terms.py`. Draft for this check.
- What it says, exactly (title and heading `Booking terms`):
  - `You pay the full price when you book.`
  - `Your day is fixed only when we confirm it by email.`
  - `If the weather, closed lifts, illness or injury stop the session, we move it to another day of your stay. If no other day works, write to us and we will sort it out together.`
  - `You need your own lift pass, your own kit and your own insurance.`
  - `We are a film crew. We do not guide, teach or supervise your riding.`
  - `We post clips that show you only if you have said we may.`
  - `Questions: ` followed by the support email address (`SUPPORT_EMAIL`).
- What it leaves out on purpose (GAPS.md G-02): any automatic refund, a
  deposit, and a cancellation window. Any refund is decided by the owners
  and made by them in Stripe.
- Questions for the lawyer:
  - EU consumer law gives a 14-day right to cancel online purchases, with an
    exception for leisure services on a specific date. Does that exception
    apply when the day is fixed only later by email, and must the page say
    so either way?
  - Is "we move it to another day ... write to us and we will sort it out
    together" enough when no other day works, or must the page say a refund
    is then due?
  - What must the page say if the owners themselves cancel (crew ill,
    equipment broken)?
  - Must the page name the seller, their address and the law that applies,
    as with the privacy questions below?
  - Do these terms need the guest to tick that they agree before paying,
    rather than being linked?

## Tour page

- Where: route `/is-this-a-snowboard-tour` (`app/routes/main.py`, template
  `app/templates/tour_question.html`), and the FAQ entry that links to it
  (`app/templates/includes/faq_items.html`, id `tour-question`). Wording fixed
  by GAPS.md G-02.
- What it says:
  - Title and heading: `Is this a Bansko snowboard tour?`
  - `No. You ride your own day, wherever you like. We come along and film it.`
  - `We are a film crew. We are not guides or instructors, and we do not run tours or lessons.`
  - `You bring your own lift pass and kit. You go home with your holiday on film.`
  - FAQ entry: `No. We are a film crew, not a tour. You ride your own day and we film it.`
- Questions for the lawyer:
  - Does this wording keep the business clear of the rules for mountain
    guides, ski or snowboard instructors and tour operators in Bulgaria?
  - Is anything else needed on the page (for example that the rider is
    responsible for their own route and safety) to match the waiver?

## Independence line

- Where: the footer of every public page, in `app/templates/base.html`
  (element with `data-independence`). Wording fixed by GAPS.md G-01; checked on
  every public route by `tests/test_public_footer.py`.
- What it says, exactly:
  `Momentum Clips is an independent film crew. We are not connected to the lift operator or any ski school.`
- Questions for the lawyer:
  - Is this enough to avoid any suggestion of a link with the lift operator,
    given the pages use the name Bansko and show the real mountain?
  - Does filming on the lift company's slopes for money need its permission,
    whatever the website says?

## Privacy

- Where: route `/privacy` (`app/routes/main.py`, template
  `app/templates/privacy.html`), linked from the footer of every public page
  (`app/templates/base.html`), both waiver pages and the date page. Wording
  set by GAPS.md G-17; checked by `tests/test_privacy_page.py`. Draft for this
  check.
- What it says: what the site stores and why, taken from the models: the name
  and email a guest gives when booking; the answers on the date page (days
  asked for, riders, riding style, phone if given, note); the signed waiver
  with the typed name, email, time, internet address and browser; whether
  posting is allowed and when that was said; contact and feedback messages;
  newsletter addresses with their sign-up time. Card details go to Stripe and
  never reach the site. Sticker scans are counted per day with nothing about
  the visitor. One cookie keeps a booking in progress; none is used for
  tracking. Films kept on YouTube load from YouTube only when play is
  pressed. To see, correct or delete details, write to the support address
  (`SUPPORT_EMAIL`).
- What it leaves out on purpose (GAPS.md G-17): who the seller is, their
  address, and how long details are kept. These are the questions below.
- Questions for the lawyer:
  - Who is the seller and data controller the page must name: a company (its
    registered name and number) or the owners as individuals?
  - What postal address must the page give for the seller, and must it name
    a contact person for data questions?
  - How long may each kind of detail be kept: bookings and date-page answers,
    signed waivers (which may be needed if a claim is made years later),
    posting permissions, contact and feedback messages, newsletter
    addresses? Should the page state each period?
  - Is "write to the support address" enough to meet GDPR requests to see,
    correct or delete details, and must the page also name the right to
    complain to the Bulgarian data protection authority (or the one where the
    guest lives)?
  - Does keeping the internet address and browser with a signed waiver or
    feedback need a stated legal reason on the page?
  - Is one cookie that keeps a booking in progress free of any consent
    banner, as a strictly necessary cookie?
  - Must Stripe and YouTube be named as recipients or processors, and does
    either one move details outside the EU in a way the page must mention?

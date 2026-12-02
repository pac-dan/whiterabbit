# Legal check: wording waiting for review

Four pieces of public wording need a lawyer's reading before launch. None of
them has had one yet. This list says where each lives, what it says and what
to ask about. Changing the waiver is plan 2 work (BRIEF.md off limits, GAPS.md
G-12); this run only lists it.

## Waiver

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

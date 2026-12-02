# Going live: the owner's list

This is the list of what is left before the site can take real bookings and
real money. Work down it in order. Each step says where to click or what to
type, which setting it touches, and how to tell it worked.

Some words used below:

- **Hosting settings**: the list of named settings (also called environment
  variables) in your hosting dashboard, for the project that runs the site.
  You add a setting by typing its name exactly as written here and pasting
  its value. This list only ever names settings; the values are yours and
  never go in a document, an email or a chat.
- **Redeploy**: tell the host to start the site again so it reads the new
  settings. In the hosting dashboard, open the project's latest deployment
  and choose Redeploy. A setting you add does nothing until you redeploy.
- **The readiness page**: sign in to the admin and click `Readiness` in the
  admin menu (address `/admin/readiness`). It has one line for each fact
  below, marked `Ready` or `Not ready`, with what to do. It never shows a key,
  a password or a database address. You can work down that page alongside
  this one.

Before step 1, two things to know:

- **Having a Stripe account is not enough by itself.** The site can only take
  money when the settings below are in the hosting project. As seen by
  setting name on 27 Nov 2026, the hosting project had a database address
  (`DATABASE_URL`) and a secret key (`SECRET_KEY`) and no payment or email
  setting at all.
- **Check your hosting plan.** Running a business on a free hosting plan may
  break that host's terms of use. Read your host's terms for the plan you are
  on before going live, and move to a paid plan or another host if they do not
  allow a business site.

The site starts with only two settings: `SECRET_KEY` and `DATABASE_URL`. A
missing payment or email setting does not stop the site; those features stay
switched off, and the readiness page says so.

## 1. Database

Every booking must be kept in a hosted database. Without one, the site
forgets bookings when the host restarts, so it refuses to take payments.

1. Deploy the merged branch, sign in to the admin and open the readiness page.
2. Look at the line `Bookings are kept`.
3. Only if it says `Not ready`: in the hosting dashboard, add a free Postgres
   database with the host's database add-on. Copy the connection address it
   gives you into the setting `DATABASE_URL` (the setting already exists;
   replace its value). Redeploy.
4. Make sure `SECRET_KEY` is set too. If it is missing, add it with a long
   random value only you know, and redeploy.

Worked when: the readiness page shows `Ready` next to `Bookings are kept`, and opening `/health` on the site shows `"bookings_kept": true`.

## 2. Payments

Payments go through your own Stripe account. Sign in to Stripe in the name of
whoever is the seller (ask the lawyer in step 8 if you are unsure who that
should be). "Working" needs all six of these, in this order:

- [ ] (a) `STRIPE_SECRET_KEY` set where the site runs. In Stripe, open
  Developers, then API keys, while in test mode, and copy the secret key. In
  the hosting settings, add it under the name `STRIPE_SECRET_KEY`.
- [ ] (b) A webhook in the Stripe dashboard pointing at `/payment/webhook` on
  the site's real address. In Stripe, open Developers, then Webhooks, then
  Add endpoint. For the address, type the site's real address followed by
  `/payment/webhook`. Choose these two events:
  `checkout.session.completed` and `checkout.session.async_payment_succeeded`.
  Save it.
- [ ] (c) That webhook's signing secret in `STRIPE_WEBHOOK_SECRET`. On the
  webhook's page in Stripe, reveal the signing secret, copy it, and add it to
  the hosting settings under the name `STRIPE_WEBHOOK_SECRET`.
- [ ] (d) The site redeployed, so it reads the two new settings.
- [ ] (e) One booking paid with Stripe's test card while the key is a test
  key. Book the cheapest package on the site and pay with the test card that
  Stripe lists in its testing documentation. No real money moves.
- [ ] (f) The same again with the live key and a real card, then refunded in
  Stripe. First activate the live account in Stripe (business details, bank
  account). Then swap the test secret key and the test webhook signing secret
  for the live ones, under the same two setting names (a live webhook is made
  the same way as in (b), with Stripe switched out of test mode). Redeploy.
  Book once with a real card, then refund that payment in Stripe, and write
  down the date.

Until (a) to (d) are done, the site sends anyone who tries to pay to the
contact page instead. That is on purpose.

Worked when: the readiness page shows `Ready` for `Payment key present` and for `Payment webhook secret present`, the note under the key line says `Test key` during (e) and `Live key` after (f), and each test booking from (e) and (f) shows in the admin under `Bookings`, and its own page says `Payment verified`.

## 3. Email

The site sends two emails when a booking's date page is sent: one to the guest
and one to the staff address. It needs an account with an email sending
service to do that.

1. Create an account with an email sending service that offers SMTP and a free
   plan.
2. The service gives you a few DNS records for momentumclips.com. Add them at
   the place where the domain's DNS is managed, exactly as the service shows.
3. In the hosting settings, add the service's details under these names:
   `MAIL_SERVER` (its server name), `MAIL_PORT` (its port), `MAIL_USERNAME`
   (the user name it gives you) and `MAIL_PASSWORD` (the password it gives
   you). The emails are sent from the `MAIL_USERNAME` address.
4. Check the two address settings: `ADMIN_EMAIL` is where staff booking emails
   go, and `SUPPORT_EMAIL` is the address guests are told to write to. Set
   both to inboxes you read.
5. Redeploy.

A failed email never breaks a booking. Each booking page in the admin shows
when its emails were sent and has a `Send again` button.

Worked when: the readiness page shows `Ready` next to `Email sender set`, and after the test booking in step 7 the guest's inbox has `Your booking with Momentum Clips` and the `ADMIN_EMAIL` inbox has `New booking:` followed by the package name.

## 4. Staff account

The live database starts with no staff login. You make the first one yourself,
once, from your own computer.

1. On your computer, open a terminal in the project folder (the merged
   project).
2. Point it at the live database: set the setting `DATABASE_URL` in that
   terminal to the same value as in the hosting settings. In PowerShell this
   is `$env:DATABASE_URL = "` followed by the address and a closing `"`.
3. Type `flask --app app create-admin --email` followed by your email, then
   `--name` followed by your name in quotes, and press Enter.
4. It asks for a password twice. Use one of at least 12 characters. It is not
   shown as you type.
5. Close the terminal when it says `Administrator created.`, so the live
   address does not stay set on your computer.
6. Do the same for the second owner if they need their own login.

Worked when: you can sign in at `/auth/login` on the live site with that email and password, and the readiness page shows `Ready` next to `A staff account exists`.

## 5. Packages and prices

The site starts with three packages: Plateau Session at 220 euro, Two Days and
a Night at 650 euro, and Hosted Weekend at 1390 euro, each for a group of up
to 4. You can change every word and number.

1. Sign in to the admin and click `Packages`.
2. Open each package with its edit button. Change any name, description,
   feature line or price that is wrong, and save.
3. The Hosted Weekend includes the group's pub crawl tickets: check that 1390
   euro still covers them at the crawl's own price.
4. Untick `Active (visible to customers)` on any package that should not be
   sold yet. A package with no price cannot be made active; the form says
   `Set a price before publishing`.

Worked when: the readiness page shows `Ready` next to `At least one package published with a price`, and the public packages page shows exactly the packages and prices you meant, each with a `Book this session` button.

## 6. Main address

The site should answer at momentumclips.com, which at last look still pointed
at the old, suspended host.

1. In the hosting dashboard, open the project's domains and add
   `momentumclips.com` and `www.momentumclips.com`.
2. The dashboard shows the DNS records it needs. At the place where the
   domain's DNS is managed, replace the old records with those.
3. In the hosting settings, set `SITE_URL` to the main address, starting with
   `https://`. Search pages, the sitemap and links in emails are built from it.
4. Redeploy. DNS changes can take a few hours to reach everyone.
5. If the Stripe webhook from step 2 (b) was made with a different address,
   edit it in Stripe to use the main address.

Worked when: the readiness page shows `Ready` next to `The site address is the main address`, and https://momentumclips.com opens the homepage on a phone with a padlock in the address bar.

## 7. One real test booking

This is the real proof that everything above works together. Do it once with
the test key (step 2 (e)) and once with the live key (step 2 (f)).

1. On a phone, open the site, choose a package and press `Book this session`.
2. Pay on Stripe's page.
3. Back on the site, read and sign the waiver. Leave the posting box as you
   like.
4. Fill in the date page: a first choice of day, the number of riders and how
   you ride, then send it.
5. Read the confirmation page: it shows what was bought, the amount paid and
   the days asked for.
6. Sign in to the admin, open `Bookings` and open the new booking. Confirm the
   day with the guest by email, then set its status to scheduled and save.
7. With the live key only: refund the payment in Stripe and write down the
   date.

Worked when: the booking shows in the admin with the right package, amount, days, riders and `May post` answer and says `Payment verified`, both emails from step 3 arrived, the payment shows in Stripe, and (live run) the refund shows in Stripe.

## 8. Legal check

The waiver (version 1.1), the permission to post and the booking terms are
drafts. Customers do not see the word "draft", but they have not been read by
a lawyer.

1. Give `docs/legal-check.md` to someone qualified in Bulgarian law. It lists
   each piece of wording, where it lives and the questions to ask.
2. Ask the same person who the seller should be for Stripe and for tax.
3. Make any changes they ask for. If the waiver text changes, its version
   number must go up too (the developer does this).
4. When it is checked, add the setting `LEGAL_CHECKED` with the value `yes` in
   the hosting settings, and redeploy.

Worked when: the readiness page shows `Ready` next to `Waiver and booking terms legally checked`, and every line on the readiness page says `Ready`.

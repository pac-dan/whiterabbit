# Members-only mountain map: design

Date: 17 Dec 2026. Branch `crew/members-map`.

## Intent
Looking at the map (runs, lifts, open or closed, Where am I) stays free. Every action needs a signed-in member:
pings, link up, run tags, rider reports, meetups, claiming a trick spot, battles, votes. The member list is the
asset: people to tell about events, and a number to show Bansko businesses.

## Decided by Dan
- Sign-in is Google only. No password, no email link.
- Clips and meetups go up at once. Members flag, staff pull, staff can take a member off the map.
- Later, in this order: OwnTracks link for Kevin (pocket location), then our own app if that proves worth it.

## Approaches considered
1. Reuse the site's `users` table and Flask-Login for members. Rejected: that login is the staff login; mixing riders
   into it risks the admin gate, and every map feature already hangs off `crew_riders`.
2. Add Google identity to `crew_riders` and keep the signed `mc_rider` cookie (chosen). Pings, tags, reports and
   votes already point at that table, so nothing else moves.
3. Server-side OAuth redirect. Rejected: Google Identity Services gives one tap and a button with no redirect, and
   the token is checked with one call to Google's tokeninfo endpoint (no new dependency).

## How it works
- `GOOGLE_CLIENT_ID` set: `crew.current_rider()` only returns riders with `google_sub`, not banned. Name-only join
  is refused. Not set: the old name join works, so the code can ship before the setting exists.
- `POST /map/crew/google {credential}` -> `crew.verify_google` (aud, iss, email_verified) -> member + cookie.
- Tricks (`app/services/tricks.py`): `claim` makes a `MapSpot` + live `SpotClip`; `challenge` adds a clip in state
  `battle` and a `SpotBattle` (one open per spot, `BATTLE_DAYS`, default 7); `vote` one per member, changeable, not
  in your own; `settle()` runs on every read: more votes wins, a tie keeps the holder. Holder = newest live clip.
- Flags (`MemberReport`): three from different members hide a clip or meetup until staff look. Hiding a holder's
  clip mid-battle gives the challenger the spot; hiding a challenger's ends the battle.
- Meetups (`app/services/meetups.py`): title, place in words, optional map point, Bansko time, shown until three
  hours after the start; "I'm in" list.
- Visitors get teasers only: spot names and holders, ping count, meetup count.
- Admin > Members: counts, list, CSV, ban, flags, battles (end now), meetups.

## My calls, for Dan to overrule
News emails are opt-in (asked once after sign-in). Battle length 7 days. Three flags hide. 40 m around a spot counts
as the same spot. Six clips a member a day. Five live meetups a member. Google's script loads only when a visitor
opens a members' part, not on page load.

## Not in this work
Pocket location, run tracking, own app, account deletion by the member (write to us for now), home page changes.

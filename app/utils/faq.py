"""The FAQ entries (one list for the FAQ page and its JSON-LD, GAPS.md G-18).

Every answer is taken from GAPS.md: paying and refunds from G-02, the booking
steps from G-04, the booking terms from G-10, the group size from G-03. Nothing
here promises a refund, a fixed day, a delivery time, a camera or a format.

Each entry has a group (crew, film, money): the FAQ page shows the crew's questions
first (12 Dec 2026). The order here is the order on the page and in the JSON-LD.

While prices are on request (PRICES_ON_REQUEST, the live setting since 8 Dec 2026) nothing is paid on the site:
an entry's 'on_request' answer is used instead, and a 'shop_only' entry is left out. See faq_for().
"""

FAQ_ENTRIES = (
    {'question': 'Can I just ride with the crew?', 'answer': 'Yes, and it is free. Meet us at Sky Bansko in the morning and head up together. You need your own lift pass and you ride at your own pace. Some days we are filming, so the crew heads up without us.', 'group': 'crew'},
    {'question': 'I am in Bansko on my own. Can I come?', 'answer': 'Yes. That is who the crew is for. Leave your name on the home page and we will message you where and when the next meet is.', 'group': 'crew'},
    {'question': 'Where do you meet?', 'answer': 'Mostly at Tipsy Bar and Sky Bansko. Some days it is up on the mountain, so ask us where.', 'group': 'crew'},
    {'question': 'How do I find the crew on the mountain?', 'answer': 'Open the mountain map and tap Crew pings. Riders on the crew map see your ping for 30 minutes and get the way to meet you.', 'group': 'crew'},
    {'question': 'Do I need my own lift pass and kit?', 'answer': 'Yes. You need your own lift pass, your own kit and your own insurance.', 'group': 'crew'},
    {'question': 'Is this a Bansko snowboard tour?', 'answer': 'No. We are a film crew, not a tour. You ride your own day and we film it.', 'id': 'tour-question', 'link_endpoint': 'main.tour_question', 'link_text': 'Read the full answer ↗', 'group': 'crew'},
    {'question': 'How do I book a film day?', 'answer': 'Pick a package and pay half on the secure checkout page. Then sign the waiver and tell us which days you would like, how many riders and how you ride. We will confirm your day by email. Nothing is fixed until we do.', 'group': 'film',
     'on_request': 'Tell us your dates, how many riders and how you ride. We come back with a day and a price. Nothing is fixed until we confirm it by email.'},
    {'question': 'How far in advance should I book?', 'answer': 'Your first choice of day can be any day from today up to 180 days ahead. Asking early gives us the best chance of saying yes to it.', 'group': 'film'},
    {'question': 'When is my day fixed?', 'answer': 'Only when we confirm it by email. Until then the days you gave us are a request.', 'group': 'film'},
    {'question': 'What if the weather or an injury stops the session?', 'answer': 'If the weather, closed lifts, illness or injury stop the session, we move it to another day of your stay. If no other day works, write to us and we will sort it out together. There is no automatic refund.', 'group': 'film'},
    {'question': 'How long will you film?', 'answer': 'For the time your package gives, shown on the packages page. We ride with you and film you on the snow.', 'group': 'film'},
    {'question': 'Do you film with a drone?', 'answer': 'Not at the moment. We film from the snow, riding with you.', 'group': 'film'},
    {'question': 'Can you film groups?', 'answer': 'Yes. Each package is one price for your group of up to 4 riders. More than 4 riders? Talk to us.', 'group': 'film'},
    {'question': 'Do you work with all skill levels?', 'answer': 'Yes. When you ask for your day we ask how you ride, from your first week on a board to anywhere on the mountain, and plan the filming around it.', 'group': 'film'},
    {'question': 'How will I receive my videos?', 'answer': 'Once your films are edited we send them to you by email, as links you can download and share.', 'group': 'film'},
    {'question': 'Will you post clips of me?', 'answer': 'Only if you have said we may. You choose when you sign the waiver.', 'group': 'film'},
    {'question': 'How do I pay?', 'answer': "Half when you book, by card on Stripe's checkout page. The other half after your session, before we send your film.", 'group': 'money',
     'on_request': 'We agree the price and how you pay when we confirm your day. You do not pay anything on this site.'},
    {'question': 'Can I cancel or move my day?', 'answer': 'Tell us at least 48 hours before and we move your day once at no cost. The deposit is not refundable.', 'on_request': 'Tell us at least 48 hours before and we move your day once at no cost.', 'group': 'money'},
    {'question': 'Is my payment information secure?', 'answer': 'Your card details go to Stripe and never reach this site. We never see or store them.', 'group': 'money', 'shop_only': True},
)


def faq_for(on_request):
    """The entries as the site is set. With prices on request the answers about the checkout change
    and the question about card details goes, because nobody pays on the site."""
    if not on_request:
        return FAQ_ENTRIES
    return tuple({**e, 'answer': e.get('on_request', e['answer'])} for e in FAQ_ENTRIES if not e.get('shop_only'))

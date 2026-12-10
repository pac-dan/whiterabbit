"""The FAQ entries (one list for the FAQ page and its JSON-LD, GAPS.md G-18).

Every answer is taken from GAPS.md: paying and refunds from G-02, the booking
steps from G-04, the booking terms from G-10, the group size from G-03. Nothing
here promises a refund, a fixed day, a delivery time, a camera or a format.
"""

FAQ_ENTRIES = (
    {'question': 'Is this a Bansko snowboard tour?', 'answer': 'No. We are a film crew, not a tour. You ride your own day and we film it.', 'id': 'tour-question', 'link_endpoint': 'main.tour_question', 'link_text': 'Read the full answer ↗'},
    {'question': 'Can I just ride with the crew?', 'answer': 'Yes, and it is free. Meet us for morning coffee at Sky Bansko and head up together. You need your own lift pass and you ride at your own pace. Some days we are filming, so the crew heads up without us.'},
    {'question': 'How do I book a film day?', 'answer': 'Pick a package and pay the €50 deposit on the secure checkout page. Then sign the waiver and tell us which days you would like, how many riders and how you ride. We will confirm your day by email. Nothing is fixed until we do.'},
    {'question': 'How far in advance should I book?', 'answer': 'Your first choice of day can be any day from today up to 180 days ahead. Asking early gives us the best chance of saying yes to it.'},
    {'question': 'When is my day fixed?', 'answer': 'Only when we confirm it by email. Until then the days you gave us are a request.'},
    {'question': 'What if the weather or an injury stops the session?', 'answer': 'If the weather, closed lifts, illness or injury stop the session, we move it to another day of your stay. If no other day works, write to us and we will sort it out together. There is no automatic refund.'},
    {'question': 'Do I need my own lift pass and kit?', 'answer': 'Yes. You need your own lift pass, your own kit and your own insurance.'},
    {'question': 'How long will you film?', 'answer': 'For the time your package gives, shown on the packages page. We ride with you and film you on the snow.'},
    {'question': 'Do you film with a drone?', 'answer': 'Not at the moment. We film from the snow, riding with you.'},
    {'question': 'How will I receive my videos?', 'answer': 'Once your films are edited we send them to you by email, as links you can download and share.'},
    {'question': 'Will you post clips of me?', 'answer': 'Only if you have said we may. You choose when you sign the waiver.'},
    {'question': 'How do I pay?', 'answer': "A €50 deposit when you book, by card on Stripe's checkout page. The rest after your session, before we send your film."},
    {'question': 'Can I cancel or move my day?', 'answer': 'Tell us at least 48 hours before and we move your day once at no cost. The deposit is not refundable.'},
    {'question': 'Is my payment information secure?', 'answer': 'Your card details go to Stripe and never reach this site. We never see or store them.'},
    {'question': 'Can you film groups?', 'answer': 'Yes. Each package is one price for your group of up to 4 riders. More than 4 riders? Talk to us.'},
    {'question': 'Do you work with all skill levels?', 'answer': 'Yes. When you ask for your day we ask how you ride, from your first week on a board to anywhere on the mountain, and plan the filming around it.'},
)

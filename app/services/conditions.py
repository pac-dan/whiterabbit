"""Conditions on the map: the forecast in words at three heights, and what riders say it is like up there today.

Every sentence and every label a rider reads is a string in this file, so one test can read them all.
The page draws them; mountain-snow.js holds no words of its own.
"""

# The report form: the places, then the rows of taps, then the one short line.
FORM = {'places': [['base', 'Gondola queue'], ['low', 'Lower down'], ['mid', 'Mid mountain'], ['top', 'Up top']],
        'rows': [{'key': 'snow', 'label': 'Snow', 'options': [['powder', 'Powder'], ['groomed', 'Groomed'], ['icy', 'Icy'], ['slush', 'Slush']]},
                 {'key': 'sight', 'label': 'Visibility', 'options': [['clear', 'Clear'], ['flat', 'Flat light'], ['cloud', 'Cloud']]},
                 {'key': 'wind', 'label': 'Wind', 'options': [['calm', 'Calm'], ['breezy', 'Breezy'], ['strong', 'Blowing hard']]},
                 {'key': 'queue', 'label': 'Queues', 'options': [['none', 'Walk on'], ['q15', '15 min'], ['q30', '30 min'], ['q60', '1 hour+']]}],
        'note': {'hint': 'Plato is scraped, Shiligarnik is good', 'max': 80}}

# Every label the page draws. {n} is a number and {t} a clock time, filled in on the phone.
WORDS = {
    'say': 'Say how it is',
    'send': 'Send it',
    'back': 'Back',
    'where': 'Where are you',
    'dot': 'From your dot on the map.',
    'now_q': 'What is it like now?',
    'add_line': 'Add a line',
    'still': 'Still true',
    'changed': 'It has changed',
    'flag': 'Flag it',
    'flag_sure': 'Flag this for Dan and Kevin to look at?',
    'down': 'Take it down',
    'pull': 'Pull it',
    'pull_sure': 'Pull this report?',
    'crew': 'Crew',
    'earlier': 'Earlier today',
    'none': 'No word from the hill yet today.',
    'none_late': 'Nobody reported today.',
    'signin': 'Sign in to say how it is up there.',
    'ask': 'How is it up there?',
    'just_now': 'just now',
    'min_ago': '{n} min ago',
    'read_min': 'Forecast from {n} min ago.',
    'read_hour': 'Forecast from an hour ago.',
    'read_old': 'This forecast is {n} hours old.',
    'no_forecast': 'No forecast just now.',
    'foot': "The forecast is a guess and a report is one rider's view. Follow the resort's signs and ski patrol.",
    'credit': 'Weather data by Open-Meteo.com',
    'credit_url': 'https://open-meteo.com/',
    'offline': 'No signal. This is from {t}.',
    'oops': 'That did not work. Try again.',
    'no_signal': 'No signal just now. Try again.',
}

# What the message line says after each thing a rider can do to a report.
THANKS = {'post': 'Thanks. Riders can see it now.', 'same': 'Thanks.', 'off': '', 'flag': 'Thanks. Dan or Kevin will look at it.', 'pull': 'Pulled.'}
SIGN_IN = 'Sign in to the crew map first.'
GONE = 'That report has gone.'


def refresh_if_old():
    """STUB until the forecast read is built: does nothing, and never asks anything outside."""
    return


def now(rider=None, staff=False, closed=(), at=None):
    """Everything the chip and the box show, for this viewer.

    STUB, to be replaced by the real thing: the same made-up morning for everyone (24 Dec 2026, 10:50 in Bansko),
    in the shape the page is built against. Nothing here is read from the database or from outside."""
    top, mid, town = 'Up top · 2500 m', 'Mid mountain · gondola top, 1600 m', 'Town · 990 m'
    return {
        'date': '2026-12-24', 'now': 1798102200, 'clock': '10:50', 'open': True, 'tomorrow': False,
        'chip': {'text': 'Icy up top', 'said': True, 'at': 1798101000, 'when': '20 min ago', 'until': 1798106400},
        'calm': '10 cm forecast up top',
        'line': 'About 10 cm forecast up top overnight.',
        'hints': ['Rain in town, snow from the gondola top up.',
                  'Strong wind up top, gusts near 60 km/h. The top chairs may stop.',
                  'Wind picks up around 1 pm.'],
        'shut': 'The Todorka chair is shut right now.',
        'days': [
            {'name': 'Today', 'sum': '−5° up top now · about 10 cm · windy', 'rows': [
                {'label': top, 'temp': '−5°', 'words': 'Feels like −12°. Snowing. About 10 cm forecast. Strong wind, gusts near 60 km/h. In the cloud.'},
                {'label': mid, 'temp': '−1°', 'words': 'Snowing. About 5 cm forecast. Breezy.'},
                {'label': town, 'temp': '3°', 'words': 'Rain. Light wind.'}]},
            {'name': 'Fri', 'sum': '−9° to −4° up top · about 10 cm · breezy', 'rows': [
                {'label': top, 'temp': '−9° to −4°', 'words': 'Snowing. About 10 cm forecast. Breezy.'},
                {'label': mid, 'temp': '−5° to −1°', 'words': 'Snowing. About 5 cm forecast. Light wind.'},
                {'label': town, 'temp': '0° to 3°', 'words': 'Rain. Light wind.'}]},
            {'name': 'Sat', 'sum': '−12° to −8° up top · clear · light wind', 'rows': [
                {'label': top, 'temp': '−12° to −8°', 'words': 'Light wind. Clear.'},
                {'label': mid, 'temp': '−8° to −3°', 'words': 'Light wind. Clear.'},
                {'label': town, 'temp': '−3° to 2°', 'words': 'Light wind. Clear.'}]},
            {'name': 'Sun', 'sum': '−6° to −2° up top · cloudy · very windy', 'rows': [
                {'label': top, 'temp': '−6° to −2°', 'words': 'Very strong wind, gusts near 85 km/h. Cloudy.'},
                {'label': mid, 'temp': '−3° to 1°', 'words': 'Windy, gusts near 45 km/h. Cloudy.'},
                {'label': town, 'temp': '1° to 5°', 'words': 'Breezy. Cloudy.'}]},
        ],
        'read': {'at': 1798101000},
        'said': [
            {'id': 41, 'who': 'Kev and 1 more', 'crew': False, 'place': 'top', 'where': 'up top',
             'at': 1798101000, 'clock': 'at 10:30', 'stale': 1798115400,
             'words': 'Icy. Flat light. Blowing hard.', 'note': 'Left side of Plato is scraped',
             'more': 1, 'mine': False, 'backed': False},
        ],
    }

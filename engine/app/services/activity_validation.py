from datetime import date
from app.services.trail_validation import number

WEATHER = ('SUNNY', 'CLOUDY', 'RAIN', 'SNOW', 'FOG')


def completion_data(data):
    if not isinstance(data, dict):
        raise ValueError('Neispravan zapis prelaska.')
    try:
        day = date.fromisoformat(data.get('completed_on', ''))
    except (ValueError, TypeError):
        raise ValueError('Unesite ispravan datum prelaska.') from None
    if day > date.today() or day.year < 1900:
        raise ValueError('Datum prelaska ne može biti u budućnosti ili pre 1900.')
    if data.get('weather') not in WEATHER:
        raise ValueError('Izaberite vremenske uslove.')
    return dict(completed_on=day, duration_minutes=number(data, 'duration_minutes', 1, 525600, True),
                distance_km=number(data, 'distance_km', 0.01, 10000), weather=data['weather'])

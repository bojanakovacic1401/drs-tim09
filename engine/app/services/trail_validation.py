import math


TEXT_FIELDS = {
    'name': 160, 'mountain_range': 100, 'trail_type': 80, 'season': 120,
    'departure_time': 80, 'equipment': 3000,
}
BOOLEAN_FIELDS = ('marked', 'water_source', 'mountain_hut', 'child_friendly', 'pets_allowed')
DIFFICULTIES = ('EASY', 'MEDIUM', 'HARD')


def required_text(data, key, maximum):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        raise ValueError(f'Proverite polje {key} (do {maximum} znakova).')
    return value.strip()


def number(data, key, minimum, maximum, integer=False):
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f'Polje {key} mora biti broj.')
    # First check bounds to reject even arbitrarily large Python integers;
    # math.isfinite on huge integers could raise OverflowError.
    if not minimum <= value <= maximum or not math.isfinite(value):
        raise ValueError(f'Polje {key} mora biti između {minimum} i {maximum}.')
    if integer and not isinstance(value, int):
        raise ValueError(f'Polje {key} mora biti ceo broj.')
    return value


def trail_data(data):
    if not isinstance(data, dict):
        raise ValueError('Neispravan zahtev.')
    result = {key: required_text(data, key, maximum) for key, maximum in TEXT_FIELDS.items()}
    result.update(
        length_km=number(data, 'length_km', 0.01, 10000),
        elevation_gain_m=number(data, 'elevation_gain_m', 0, 100000, True),
        highest_point_m=number(data, 'highest_point_m', 0, 9000, True),
        latitude=number(data, 'latitude', -90, 90),
        longitude=number(data, 'longitude', -180, 180),
        duration_minutes=number(data, 'duration_minutes', 1, 525600, True),
        group_size=number(data, 'group_size', 1, 1000, True),
    )
    if data.get('difficulty') not in DIFFICULTIES:
        raise ValueError('Izaberite težinu staze.')
    result['difficulty'] = data['difficulty']
    steps = data.get('route_steps')
    if (not isinstance(steps, list) or not 1 <= len(steps) <= 50 or
            any(not isinstance(step, str) or not step.strip() or len(step.strip()) > 1000 for step in steps)):
        raise ValueError('Unesite od 1 do 50 deonica (do 1000 znakova po deonici).')
    result['route_steps'] = [step.strip() for step in steps]
    for key in BOOLEAN_FIELDS:
        if not isinstance(data.get(key), bool):
            raise ValueError(f'Oznaka {key} mora biti true ili false.')
        result[key] = data[key]
    return result


def rating_data(data):
    if not isinstance(data, dict):
        raise ValueError('Neispravan zahtev.')
    return number(data, 'score', 1, 5, True)


def comment_data(data):
    if not isinstance(data, dict):
        raise ValueError('Neispravan zahtev.')
    return {'title': required_text(data, 'title', 160), 'text': required_text(data, 'text', 4000)}

import re
from datetime import date


FIELDS = {'first_name': 80, 'last_name': 80, 'gender': 32,
          'country': 100, 'street': 150, 'street_number': 20}


def normalize_email(value):
    if not isinstance(value, str):
        raise ValueError('Unesite ispravan email.')
    email = value.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", email):
        raise ValueError('Unesite ispravan email.')
    return email


def registration_data(data):
    if not isinstance(data, dict):
        raise ValueError('Neispravan zahtev.')
    result = {'email': normalize_email(data.get('email'))}
    for key, maximum in FIELDS.items():
        value = data.get(key)
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
            raise ValueError(f'Neispravno polje: {key}.')
        result[key] = value.strip()
    if result['gender'] not in ('F', 'M', 'OTHER'):
        raise ValueError('Izaberite pol.')
    try:
        birth = date.fromisoformat(data.get('birth_date', ''))
    except (ValueError, TypeError):
        raise ValueError('Unesite ispravan datum rođenja.') from None
    if birth > date.today() or birth.year < 1900:
        raise ValueError('Unesite ispravan datum rođenja.')
    result['birth_date'] = birth
    password = data.get('password')
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise ValueError('Lozinka mora imati od 8 do 128 znakova.')
    return result, password

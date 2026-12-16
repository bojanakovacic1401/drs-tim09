import unittest
from app.services.auth_validation import registration_data, normalize_email


class ValidationTests(unittest.TestCase):
    def data(self):
        return dict(first_name='Ana', last_name='Anić', email=' ANA@example.com ',
                    birth_date='2000-05-02', gender='F', country='Srbija',
                    street='Test', street_number='5A', password='test-password')

    def test_normalize_email(self):
        self.assertEqual(normalize_email(' ANA@example.com '), 'ana@example.com')

    def test_valid_registration(self):
        data = self.data() | {'role': 'ADMIN'}
        fields, password = registration_data(data)
        self.assertNotIn('role', fields)
        self.assertEqual(password, 'test-password')

    def test_required_fields(self):
        for key in self.data():
            with self.subTest(key=key), self.assertRaises(ValueError):
                registration_data({k: v for k, v in self.data().items() if k != key})

    def test_invalid_values(self):
        for key, value in [('email', 'bad'), ('birth_date', '2999-01-01'), ('password', 'short'), ('gender', 'bad')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                registration_data(self.data() | {key: value})

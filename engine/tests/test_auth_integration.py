"""Run only against the local development stack, with disposable test accounts."""
import unittest
import uuid
from app import create_app
from app.extensions import db
from app.models import User
from app.services.auth_service import login_keys


class AuthIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.client = self.app.test_client()
        self.cache = self.app.extensions['redis_client']
        self.email = f'test-{uuid.uuid4().hex}@example.com'
        self.data = dict(first_name='Ana', last_name='Test', email=self.email,
                         birth_date='2000-01-01', gender='F', country='Srbija',
                         street='Test', street_number='1', password='test-password')

    def tearDown(self):
        db.session.rollback()
        db.session.execute(db.delete(User).where(User.email == self.email))
        db.session.commit()
        self.cache.delete(*login_keys(self.email))
        self.ctx.pop()

    def register(self):
        response = self.client.post('/api/auth/register', json=self.data | {'role': 'ADMIN'})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json['user']['role'], 'HIKER')
        user = db.session.scalar(db.select(User).where(User.email == self.email))
        self.assertNotEqual(user.password_hash, self.data['password'])
        self.assertNotIn('password_hash', response.json['user'])

    def login(self, password='test-password'):
        return self.client.post('/api/auth/login', json={'email': self.email, 'password': password})

    def test_register_login_logout(self):
        self.register()
        self.assertEqual(self.client.post('/api/auth/register', json=self.data).status_code, 409)
        self.assertEqual(self.client.get('/api/auth/me').status_code, 401)
        response = self.login()
        self.assertEqual(response.status_code, 200)
        headers = {'Authorization': 'Bearer ' + response.json['access_token']}
        self.assertEqual(self.client.get('/api/auth/me', headers=headers).status_code, 200)
        self.assertEqual(self.client.post('/api/auth/logout', headers=headers).status_code, 200)
        self.assertEqual(self.client.get('/api/auth/me', headers=headers).status_code, 401)

    def test_three_failures_and_lock(self):
        self.register()
        for status in (401, 401, 429):
            self.assertEqual(self.login('wrong').status_code, status)
        self.assertEqual(self.login().status_code, 429)
        self.assertTrue(0 < self.cache.ttl(login_keys(self.email)[1]) <= 900)
        self.cache.delete(login_keys(self.email)[1])
        self.assertEqual(self.login().status_code, 200)

    def test_unknown_email_and_reset_on_success(self):
        for status in (401, 401, 429):
            self.assertEqual(self.login().status_code, status)
        self.cache.delete(*login_keys(self.email))
        self.register()
        self.assertEqual(self.login('wrong').status_code, 401)
        self.assertEqual(self.login().status_code, 200)
        self.assertFalse(self.cache.exists(login_keys(self.email)[0]))

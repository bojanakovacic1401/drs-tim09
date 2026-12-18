"""Run in the local dev Docker stack (Mailpit, not real SMTP)."""
import io
import unittest
import uuid
from datetime import date
from PIL import Image
from app import create_app
from app.extensions import db, socketio
from app.models import User, AuthorRequest, EmailNotification, ProfileImage
from app.services.auth_service import issue_token, login_keys


class UsersIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'SOCKETIO_MESSAGE_QUEUE': None})
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.client = self.app.test_client()
        self.base = dict(first_name='Ana', last_name='Test', birth_date=date(2000, 1, 1),
                         gender='F', country='Srbija', street='Test', street_number='1')
        self.admin, self.hiker = self.make_user('ADMIN'), self.make_user('HIKER')
        self.admin_id, self.hiker_id = self.admin.id, self.hiker.id
        self.emails = [self.admin.email, self.hiker.email]
        self.admin_token, self.token = issue_token(self.admin), issue_token(self.hiker)
        self.admin_headers, self.headers = self.bearer(self.admin_token), self.bearer(self.token)

    @staticmethod
    def bearer(token):
        return {'Authorization': 'Bearer ' + token}

    def make_user(self, role):
        user = User(**self.base, email=f'test-{uuid.uuid4().hex}@example.test', role=role)
        user.set_password('test-password')
        db.session.add(user)
        db.session.commit()
        return user

    def tearDown(self):
        db.session.rollback()
        db.session.execute(db.delete(EmailNotification).where(EmailNotification.recipient.in_(self.emails)))
        db.session.execute(db.delete(User).where(User.id.in_([self.admin_id, self.hiker_id])))
        db.session.commit()
        for email in self.emails:
            self.app.extensions['redis_client'].delete(*login_keys(email))
        self.ctx.pop()

    def create_request(self):
        response = self.client.post('/api/users/me/author-requests', headers=self.headers)
        self.assertEqual(response.status_code, 201)
        return response.json['item']['id']

    def test_approve_and_websocket(self):
        admin_socket = socketio.test_client(self.app, auth={'token': self.admin_token})
        hiker_socket = socketio.test_client(self.app, auth={'token': self.token})
        self.assertTrue(admin_socket.is_connected())
        self.assertTrue(hiker_socket.is_connected())
        try:
            request_id = self.create_request()
            self.assertIn('author_requests_changed', [e['name'] for e in admin_socket.get_received()])
            self.assertNotIn('author_requests_changed', [e['name'] for e in hiker_socket.get_received()])
            self.assertEqual(self.client.post('/api/users/me/author-requests', headers=self.headers).status_code, 409)
            self.assertEqual(self.client.get('/api/admin/users', headers=self.headers).status_code, 403)
            url = f'/api/admin/author-requests/{request_id}/decision'
            self.assertEqual(self.client.post(url, headers=self.headers, json={'status': 'APPROVED'}).status_code, 403)
            self.assertEqual(self.client.post(url, headers=self.admin_headers, json={'status': 'APPROVED'}).status_code, 200)
            self.assertEqual(self.client.post(url, headers=self.admin_headers, json={'status': 'APPROVED'}).status_code, 409)
            self.assertEqual(self.client.get('/api/auth/me', headers=self.headers).json['user']['role'], 'AUTHOR')
            self.assertEqual(self.client.post('/api/users/me/author-requests', headers=self.headers).status_code, 403)
            self.assertEqual(len(db.session.scalars(db.select(EmailNotification).where(
                EmailNotification.recipient == self.hiker.email)).all()), 1)
        finally:
            if hiker_socket.is_connected():
                hiker_socket.disconnect()
            if admin_socket.is_connected():
                admin_socket.disconnect()

    def test_reject_then_resubmit(self):
        request_id = self.create_request()
        url = f'/api/admin/author-requests/{request_id}/decision'
        self.assertEqual(self.client.post(url, headers=self.admin_headers, json={'status': 'REJECTED'}).status_code, 400)
        response = self.client.post(url, headers=self.admin_headers, json={'status': 'REJECTED', 'reason': 'Dopuni podatke'})
        self.assertEqual(response.status_code, 200)
        requests = self.client.get('/api/users/me/author-requests', headers=self.headers).json['items']
        self.assertEqual(requests[0]['reason'], 'Dopuni podatke')
        self.assertNotEqual(self.create_request(), request_id)

    def test_profile_update_and_image_and_deletion(self):
        new_email = f'changed-{uuid.uuid4().hex}@example.test'
        self.emails.append(new_email)
        data = self.base | {'birth_date': '2000-01-01', 'first_name': 'Izmenjeno', 'email': new_email, 'role': 'ADMIN'}
        self.assertEqual(self.client.put('/api/users/me', headers=self.headers, json=data).status_code, 403)
        response = self.client.put('/api/users/me', headers=self.headers,
                                   json=data | {'current_password': 'test-password', 'password': 'new-password'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['user']['role'], 'HIKER')
        self.assertEqual(response.json['user']['first_name'], 'Izmenjeno')
        self.assertEqual(self.client.get('/api/auth/me', headers=self.headers).status_code, 401)
        headers = self.bearer(response.json['access_token'])
        self.assertEqual(self.client.get('/api/auth/me', headers=headers).status_code, 200)
        response = self.client.post('/api/users/me/image', headers=headers,
                                    data={'image': (io.BytesIO(b'not an image'), 'x.jpg')})
        self.assertEqual(response.status_code, 400)
        image = io.BytesIO()
        Image.new('RGB', (20, 20), 'green').save(image, 'PNG')
        image.seek(0)
        self.assertEqual(self.client.post('/api/users/me/image', headers=headers,
                                        data={'image': (image, 'photo.png')}).status_code, 201)
        self.assertEqual(self.client.get('/api/users/me/image', headers=headers).mimetype, 'image/jpeg')
        self.headers = headers
        self.create_request()
        self.assertEqual(self.client.delete(f'/api/admin/users/{self.admin_id}', headers=self.admin_headers).status_code, 403)
        self.assertEqual(self.client.delete(f'/api/admin/users/{self.hiker_id}', headers=self.admin_headers).status_code, 200)
        db.session.expire_all()
        self.assertIsNone(db.session.get(ProfileImage, self.hiker_id))
        self.assertEqual(db.session.scalars(db.select(AuthorRequest).where(AuthorRequest.user_id == self.hiker_id)).all(), [])
        self.assertEqual(self.client.get('/api/auth/me', headers=headers).status_code, 401)

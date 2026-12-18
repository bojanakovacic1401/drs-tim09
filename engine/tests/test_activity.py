"""PostgreSQL/Redis integration tests for stage 60."""
import io
import json
import unittest
import uuid
from datetime import date, timedelta
from PIL import Image
from app import create_app
from app.extensions import db, socketio
from app.models import User, Trail, Completion, CompletionImage, Follow, Notification
from app.services.auth_service import issue_token
from app.services.author_cache import invalidate_authors
from app.services.activity_validation import completion_data
from test_trails import example, photo


def entry():
    return dict(completed_on='2026-01-10', duration_minutes=180, distance_km=12.5, weather='SUNNY')


class ActivityValidationTests(unittest.TestCase):
    def test_validation(self):
        self.assertEqual(completion_data(entry())['duration_minutes'], 180)
        for changes in ({'completed_on': (date.today() + timedelta(days=2)).isoformat()},
                        {'completed_on': 'bad'}, {'completed_on': '1800-01-01'},
                        {'duration_minutes': 0}, {'duration_minutes': True},
                        {'duration_minutes': 3.5}, {'distance_km': float('nan')},
                        {'distance_km': -1}, {'weather': 'UNKNOWN'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                completion_data(entry() | changes)


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'SOCKETIO_MESSAGE_QUEUE': None})
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.client = self.app.test_client()
        self.ids = []
        self.author = self.user('AUTHOR')
        self.hiker = self.user('HIKER')
        self.other = self.user('HIKER')
        self.admin = self.user('ADMIN')
        self.author_h = self.headers(self.author)
        self.hiker_h = self.headers(self.hiker)
        self.other_h = self.headers(self.other)
        self.admin_h = self.headers(self.admin)
        self.tokens = {u.id: issue_token(u) for u in [self.author, self.hiker, self.other, self.admin]}
        result = self.client.post('/api/trails', headers=self.author_h,
                                  data={'data': json.dumps(example()), 'image': photo()})
        self.assertEqual(result.status_code, 201, result.get_json())
        self.trail_id = result.json['item']['id']
        self.path = f'/api/trails/{self.trail_id}'

    def user(self, role):
        u = User(first_name='Test', last_name=role, email=f'{uuid.uuid4().hex}@example.test',
                 birth_date=date(2000, 1, 1), gender='OTHER', country='Srbija',
                 street='Test', street_number='1', role=role)
        u.set_password('test-password')
        db.session.add(u)
        db.session.commit()
        self.ids.append(u.id)
        return u

    @staticmethod
    def headers(user):
        return {'Authorization': 'Bearer ' + issue_token(user)}

    def tearDown(self):
        db.session.rollback()
        db.session.execute(db.delete(User).where(User.id.in_(self.ids)))
        db.session.commit()
        invalidate_authors()
        self.ctx.pop()

    def create(self, headers=None, data=None):
        result = self.client.post(self.path + '/completions', headers=headers or self.hiker_h,
                                  json=data or entry())
        self.assertEqual(result.status_code, 201, result.get_json())
        return result.json['item']

    def test_crud_record_and_image(self):
        self.assertEqual(self.client.get(self.path + '/record').status_code, 401)
        self.assertEqual(self.client.post(self.path + '/completions', headers=self.admin_h, json=entry()).status_code, 403)
        self.assertEqual(self.client.post(self.path + '/completions', headers=self.hiker_h,
                                          json=entry() | {'distance_km': 0}).status_code, 400)
        result = self.client.post(self.path + '/completions', headers=self.hiker_h,
                                  data={'data': json.dumps(entry()), 'image': photo()})
        self.assertEqual(result.status_code, 201, result.get_json())
        item = result.json['item']
        self.assertTrue(item['has_image'])
        cid = item['id']
        image = self.client.get(f'/api/completions/{cid}/image', headers=self.other_h)
        self.assertEqual(image.mimetype, 'image/jpeg')
        faster = self.create(self.other_h, entry() | {'duration_minutes': 120})
        self.assertEqual(self.client.get(self.path + '/record', headers=self.hiker_h).json['item']['id'], faster['id'])
        self.assertEqual(len(self.client.get(self.path + '/completions?limit=1', headers=self.hiker_h).json['items']), 1)
        self.assertTrue(self.client.get(self.path + '/completions?limit=1', headers=self.hiker_h).json['has_more'])
        self.assertEqual(self.client.get('/api/users/me/completions', headers=self.hiker_h).json['items'][0]['id'], cid)
        url = f'/api/completions/{cid}'
        self.assertEqual(self.client.put(url, headers=self.other_h, json=entry()).status_code, 403)
        self.assertEqual(self.client.delete(url, headers=self.other_h).status_code, 403)
        result = self.client.put(url, headers=self.hiker_h, json=entry() | {'duration_minutes': 90, 'remove_image': True})
        self.assertEqual(result.status_code, 200, result.get_json())
        self.assertFalse(result.json['item']['has_image'])
        self.assertEqual(self.client.get(f'/api/completions/{cid}/image', headers=self.hiker_h).status_code, 404)
        self.assertEqual(self.client.get(self.path + '/record', headers=self.hiker_h).json['item']['id'], cid)
        self.assertEqual(self.client.delete(url, headers=self.hiker_h).status_code, 200)
        self.assertEqual(self.client.get(self.path + '/record', headers=self.hiker_h).json['item']['id'], faster['id'])

    def test_follow_notifications_and_socket_isolation(self):
        hiker_socket = socketio.test_client(self.app, auth={'token': self.tokens[self.hiker.id]})
        other_socket = socketio.test_client(self.app, auth={'token': self.tokens[self.other.id]})
        invalid_socket = socketio.test_client(self.app, auth={'token': 'invalid'})
        try:
            self.assertFalse(invalid_socket.is_connected())
            self.assertTrue(hiker_socket.is_connected())
            for _ in range(2):
                self.assertTrue(self.client.put(self.path + '/follow', headers=self.hiker_h).json['following'])
            self.assertTrue(self.client.get(self.path + '/following', headers=self.hiker_h).json['following'])
            self.create(self.other_h)
            self.assertIn('notifications_changed', [e['name'] for e in hiker_socket.get_received()])
            self.assertEqual(other_socket.get_received(), [])
            result = self.client.get('/api/notifications', headers=self.hiker_h).json
            self.assertEqual(result['unread'], 1)
            nid = result['items'][0]['id']
            self.assertEqual(self.client.patch(f'/api/notifications/{nid}/read', headers=self.other_h).status_code, 404)
            self.assertEqual(self.client.patch(f'/api/notifications/{nid}/read', headers=self.hiker_h).status_code, 200)
            self.assertEqual(self.client.get('/api/notifications', headers=self.hiker_h).json['unread'], 0)
            self.create(self.hiker_h)
            self.assertEqual(self.client.get('/api/notifications', headers=self.hiker_h).json['unread'], 0)
            self.assertFalse(self.client.delete(self.path + '/follow', headers=self.hiker_h).json['following'])
            self.create(self.other_h)
            self.assertEqual(self.client.get('/api/notifications', headers=self.hiker_h).json['unread'], 0)
            self.assertEqual(self.client.post('/api/notifications/read-all', headers=self.hiker_h).status_code, 200)
            self.assertEqual(self.client.put(self.path + '/follow', headers=self.admin_h).status_code, 403)
        finally:
            if hiker_socket.is_connected(): hiker_socket.disconnect()
            if other_socket.is_connected(): other_socket.disconnect()

    def test_author_stats_cache_and_cascade(self):
        top = self.client.get('/api/authors/top', headers=self.hiker_h)
        self.assertEqual(top.status_code, 200, top.get_json())
        self.assertTrue(self.client.get('/api/authors/top', headers=self.hiker_h).json['cached'])
        self.assertEqual(self.client.put(self.path + '/rating', headers=self.hiker_h, json={'score': 4}).status_code, 200)
        self.assertFalse(self.client.get('/api/authors/top', headers=self.hiker_h).json['cached'])
        self.create(self.author_h)
        result = self.client.get(f'/api/authors/{self.author.id}', headers=self.hiker_h)
        self.assertEqual(result.status_code, 200, result.get_json())
        author = result.json['author']
        self.assertEqual(author['trail_count'], 1)
        self.assertEqual(author['average_rating'], 4)
        self.assertEqual(author['highest_summit_m'], 2169)
        self.assertNotIn('email', author)
        self.assertNotIn('street', author)
        self.assertEqual(result.json['items'][0]['id'], self.trail_id)
        self.assertEqual(self.client.get(f'/api/authors/{self.hiker.id}', headers=self.hiker_h).status_code, 404)
        self.client.put(self.path + '/follow', headers=self.hiker_h)
        self.create(self.other_h)
        self.assertEqual(self.client.delete(self.path, headers=self.author_h).status_code, 200)
        db.session.expire_all()
        self.assertEqual(db.session.scalars(db.select(Completion).where(Completion.trail_id == self.trail_id)).all(), [])
        self.assertIsNone(db.session.get(Follow, (self.hiker.id, self.trail_id)))
        notice = self.client.get('/api/notifications', headers=self.hiker_h).json['items'][0]
        self.assertIsNone(notice['trail_id'])
        self.assertEqual(self.client.get(f'/api/authors/{self.author.id}', headers=self.hiker_h).json['author']['trail_count'], 0)

"""Integration tests on a disposable PostgreSQL/Redis development instance."""
import io
import json
import unittest
import uuid
from datetime import date
from PIL import Image
from app import create_app
from app.extensions import db
from app.models import User, Trail, TrailImage, Rating, Favorite, Comment, CommentImage, EmailNotification
from app.services.auth_service import issue_token, login_keys
from app.services.trail_cache import POPULAR_GENERATION, invalidate_trails
from app.services.trail_validation import trail_data


def example():
    return dict(name='Midžor – probna staza', mountain_range='Stara planina',
                trail_type='Uspon na vrh', length_km=16.5, elevation_gain_m=750,
                highest_point_m=2169, latitude=43.394, longitude=22.679,
                season='Leto / jesen', departure_time='07:00', duration_minutes=360,
                difficulty='MEDIUM', group_size=4, equipment='Voda i planinarske cipele',
                route_steps=['Polazak', 'Uspon', 'Povratak'], marked=True, water_source=False,
                mountain_hut=True, child_friendly=False, pets_allowed=True)


def photo():
    f = io.BytesIO()
    Image.new('RGB', (30, 40), 'green').save(f, 'PNG')
    f.seek(0)
    return f, 'image.png'


class TrailValidationTests(unittest.TestCase):
    def test_valid(self):
        data = trail_data(example() | {'author_id': 999})
        self.assertNotIn('author_id', data)
        self.assertEqual(data['route_steps'], ['Polazak', 'Uspon', 'Povratak'])

    def test_invalid(self):
        for fields in ({'latitude': 91}, {'longitude': float('nan')}, {'length_km': 0},
                       {'elevation_gain_m': -1}, {'duration_minutes': 1.5}, {'group_size': True},
                       {'difficulty': 'UNKNOWN'}, {'route_steps': []}, {'marked': 'false'},
                       {'equipment': ''}, {'highest_point_m': 10**500}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                trail_data(example() | fields)


class TrailTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.client = self.app.test_client()
        self.ids, self.emails = [], []
        self.author = self.create_user('AUTHOR')
        self.other = self.create_user('AUTHOR')
        self.hiker = self.create_user('HIKER')
        self.admin = self.create_user('ADMIN')
        self.author_id = self.author.id
        self.headers = self.auth(self.author)
        self.other_headers = self.auth(self.other)
        self.hiker_headers = self.auth(self.hiker)
        self.admin_headers = self.auth(self.admin)
        self.data = example()
        self.data['name'] += ' ' + uuid.uuid4().hex[:8]
        self.path = '/api/trails'

    def create_user(self, role):
        email = f'test-{uuid.uuid4().hex}@example.test'
        user = User(first_name='Test', last_name=role, email=email,
                    birth_date=date(2000, 1, 1), gender='OTHER', country='Srbija',
                    street='Test', street_number='1', role=role)
        user.set_password('test-password')
        db.session.add(user)
        db.session.commit()
        self.ids.append(user.id)
        self.emails.append(email)
        return user

    @staticmethod
    def auth(user):
        return {'Authorization': 'Bearer ' + issue_token(user)}

    def tearDown(self):
        db.session.rollback()
        db.session.execute(db.delete(EmailNotification).where(EmailNotification.recipient.in_(self.emails)))
        db.session.execute(db.delete(User).where(User.id.in_(self.ids)))
        db.session.commit()
        for email in self.emails:
            self.app.extensions['redis_client'].delete(*login_keys(email))
        invalidate_trails()
        self.ctx.pop()

    def create(self, author_id=None):
        data = self.data | ({'author_id': author_id} if author_id else {})
        response = self.client.post(self.path, headers=self.headers,
                                    data={'data': json.dumps(data), 'image': photo()})
        self.assertEqual(response.status_code, 201, response.get_json())
        self.assertEqual(response.json['item']['author_id'], self.author_id)
        return response.json['item']['id']

    def test_permissions_and_crud(self):
        self.assertEqual(self.client.get(self.path).status_code, 401)
        self.assertEqual(self.client.post(self.path, headers=self.hiker_headers, json=self.data).status_code, 403)
        self.assertEqual(self.client.post(self.path, headers=self.admin_headers, json=self.data).status_code, 403)
        self.assertEqual(self.client.post(self.path, headers=self.headers, json=self.data).status_code, 400)
        self.assertEqual(self.client.post(self.path, headers=self.headers,
           data={'data': json.dumps(self.data), 'image': (io.BytesIO(b'fake'), 'image.jpg')}).status_code, 400)
        trail_id = self.create(self.other.id)
        url = f'{self.path}/{trail_id}'
        self.assertEqual(self.client.get(url, headers=self.hiker_headers).json['item']['route_steps'], self.data['route_steps'])
        self.assertEqual(self.client.get(url + '/image', headers=self.hiker_headers).mimetype, 'image/jpeg')
        self.assertEqual(self.client.put(url, headers=self.other_headers, json=self.data).status_code, 403)
        self.assertEqual(self.client.delete(url, headers=self.admin_headers).status_code, 403)
        self.assertEqual(self.client.put(url, headers=self.headers, json=self.data | {'length_km':20}).json['item']['length_km'], 20)
        result = self.client.get(self.path, headers=self.headers, query_string={'q':self.data['name'], 'difficulty':'MEDIUM','scope':'mine'})
        self.assertEqual([t['id'] for t in result.json['items']], [trail_id])
        self.assertEqual(self.client.delete(url, headers=self.headers).status_code, 200)
        self.assertEqual(self.client.get(url, headers=self.hiker_headers).status_code, 404)
        self.assertIsNone(db.session.get(TrailImage, trail_id))

    def test_interactions_cache_and_cascade(self):
        trail_id = self.create()
        url = f'{self.path}/{trail_id}'
        cache = self.app.extensions['redis_client']
        start = self.client.get(self.path + '/popular', headers=self.hiker_headers)
        self.assertEqual(start.status_code, 200, start.get_json())
        self.assertTrue(self.client.get(self.path + '/popular', headers=self.hiker_headers).json['cached'])
        gen = cache.get(POPULAR_GENERATION)
        self.assertEqual(self.client.put(url + '/rating', headers=self.headers, json={'score': 5}).status_code, 403)
        self.assertEqual(self.client.put(url + '/rating', headers=self.hiker_headers, json={'score': 6}).status_code, 400)
        self.assertEqual(self.client.put(url + '/rating', headers=self.hiker_headers, json={'score': 4}).status_code, 200)
        self.assertNotEqual(gen, cache.get(POPULAR_GENERATION))
        result = self.client.get(self.path + '/popular', headers=self.hiker_headers).json
        self.assertFalse(result['cached'])
        self.assertTrue(0 < cache.ttl('cache:popular-trails:' + cache.get(POPULAR_GENERATION)) <= 600)
        self.client.put(url + '/rating', headers=self.hiker_headers, json={'score': 5})
        rating = self.client.put(url + '/rating', headers=self.other_headers, json={'score': 3})
        self.assertEqual(rating.json['item']['average_rating'], 4)
        self.assertEqual(rating.json['item']['rating_count'], 2)
        for i in range(2):
            result = self.client.put(url + '/favorite', headers=self.hiker_headers)
            self.assertEqual(result.json['item']['favorite_count'], 1)
        result = self.client.get(self.path, headers=self.hiker_headers, query_string={'scope':'favorites'})
        self.assertIn(trail_id, [t['id'] for t in result.json['items']])
        self.assertEqual(self.client.delete(url + '/favorite', headers=self.hiker_headers).json['item']['favorite_count'], 0)
        self.client.put(url + '/favorite', headers=self.hiker_headers)
        result = self.client.post(url + '/comments', headers=self.hiker_headers,
            data={'data':json.dumps({'title':'Sjajno','text':'Lep uspon!'}),'image':photo()})
        self.assertEqual(result.status_code, 201, result.get_json())
        comment_id = result.json['item']['id']
        comment_url = f'{url}/comments/{comment_id}'
        self.assertTrue(self.client.get(url + '/comments', headers=self.other_headers).json['items'][0]['has_image'])
        self.assertEqual(self.client.get(comment_url + '/image', headers=self.headers).mimetype, 'image/jpeg')
        self.assertEqual(self.client.delete(comment_url, headers=self.other_headers).status_code, 403)
        notice = db.session.scalar(db.select(EmailNotification).where(EmailNotification.recipient == self.author.email,
                                                                     EmailNotification.subject == 'Novi komentar na stazi'))
        self.assertIn('Lep uspon!', notice.body)
        self.assertIn(self.data['name'], notice.body)
        result = self.client.put(comment_url, headers=self.hiker_headers,
                                json={'title':'Izmena','text':'Odličan uspon!','remove_image':True})
        self.assertEqual(result.status_code, 200)
        self.assertFalse(result.json['item']['has_image'])
        self.assertEqual(self.client.get(comment_url + '/image', headers=self.headers).status_code, 404)
        self.assertEqual(self.client.delete(url, headers=self.headers).status_code, 200)
        db.session.expire_all()
        self.assertIsNone(db.session.get(Comment, comment_id))
        self.assertEqual(db.session.scalars(db.select(Rating).where(Rating.trail_id==trail_id)).all(), [])
        self.assertEqual(db.session.scalars(db.select(Favorite).where(Favorite.trail_id==trail_id)).all(), [])

    def test_admin_delete_author_clears_trails(self):
        trail_id = self.create()
        self.assertEqual(self.client.delete(f'/api/admin/users/{self.author_id}', headers=self.admin_headers).status_code, 200)
        self.assertEqual(self.client.get(f'{self.path}/{trail_id}', headers=self.hiker_headers).status_code, 404)
        db.session.expire_all()
        self.assertIsNone(db.session.get(TrailImage,trail_id))

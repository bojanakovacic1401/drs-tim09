import json
import unittest
import uuid
from datetime import date
from app import create_app
from app.extensions import db
from app.models import User, Trail
from app.services.auth_service import issue_token
from app.services.author_cache import invalidate_authors
from app.services.trail_cache import invalidate_trails
from app.services.weather_provider import now_timestamp
from test_trails import example, photo


def raw_forecast():
    now = now_timestamp()
    midnight = now // 86400 * 86400
    return dict(elevation=2100,
        current=dict(time=now // 900 * 900, temperature_2m=12.5, wind_speed_10m=18.0,
            wind_gusts_10m=28.0, precipitation=0.0, visibility=24000, weather_code=2),
        daily=dict(time=[midnight + d * 86400 for d in range(4)], temperature_2m_min=[1.0]*4,
            temperature_2m_max=[12.0]*4, weather_code=[2]*4, precipitation_sum=[1.0]*4,
            wind_speed_10m_max=[20.0]*4),
        hourly=dict(time=[midnight + h * 3600 for h in range(96)], weather_code=[2]*96,
            wind_speed_10m=[18.0]*96, wind_gusts_10m=[28.0]*96, precipitation=[0.0]*96))


class PlatformCase(unittest.TestCase):
    def setUp(self):
        self.prefix = 'test:weather:' + uuid.uuid4().hex
        self.app = create_app({'SOCKETIO_MESSAGE_QUEUE': None, 'WEATHER_REDIS_PREFIX': self.prefix})
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.client = self.app.test_client()
        self.ids = []
        self.author = self.make_user('AUTHOR')
        self.hiker = self.make_user('HIKER')
        self.admin = self.make_user('ADMIN')
        self.author_h, self.hiker_h, self.admin_h = [self.headers(u) for u in [self.author, self.hiker, self.admin]]
        self.data = example()
        response = self.client.post('/api/trails', headers=self.author_h,
            data={'data':json.dumps(self.data), 'image':photo()})
        assert response.status_code == 201, response.data
        self.trail_id = response.json['item']['id']
        self.path = f'/api/trails/{self.trail_id}'

    def make_user(self, role):
        user = User(first_name='Željko',last_name='Čolić',email=uuid.uuid4().hex+'@example.test',
            birth_date=date(2000,1,1), gender='OTHER',country='Srbija',street='Test',street_number='1',role=role)
        user.set_password('test-password')
        db.session.add(user)
        db.session.commit()
        self.ids.append(user.id)
        return user

    @staticmethod
    def headers(user):
        return {'Authorization':'Bearer '+issue_token(user)}

    def tearDown(self):
        db.session.rollback()
        db.session.execute(db.delete(User).where(User.id.in_(self.ids)))
        db.session.commit()
        cache = self.app.extensions['redis_client']
        keys = list(cache.scan_iter(match=self.prefix+':*'))
        if keys:
            cache.delete(*keys)
        invalidate_authors()
        invalidate_trails()
        self.ctx.pop()

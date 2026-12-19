from datetime import timedelta
from unittest.mock import patch
from app.extensions import db
from app.models import Completion, ReportJob, Rating
from app.models.trail import utcnow
from app.repositories.report_repository import statistics
from app.workers.report_worker import process_one
from platform_helpers import PlatformCase


class ReportTests(PlatformCase):
    def create_job(self):
        response=self.client.post('/api/admin/reports',headers=self.admin_h)
        self.assertEqual(response.status_code,202,response.data)
        self.assertIn('Location',response.headers)
        return response.json['item']['id']

    def test_stats_pdf_and_access(self):
        self.assertEqual(self.client.get('/api/admin/statistics').status_code,401)
        self.assertEqual(self.client.get('/api/admin/statistics',headers=self.hiker_h).status_code,403)
        self.assertEqual(self.client.post('/api/admin/reports',headers=self.hiker_h).status_code,403)
        before=statistics()
        from datetime import date
        db.session.add(Completion(user_id=self.hiker.id,trail_id=self.trail_id,completed_on=date(2026,1,10),
            duration_minutes=120,distance_km=12.5,weather='SUNNY'))
        db.session.add(Rating(user_id=self.hiker.id,trail_id=self.trail_id,score=5))
        db.session.commit()
        result=self.client.get('/api/admin/statistics',headers=self.admin_h)
        self.assertEqual(result.status_code,200,result.data)
        self.assertEqual(result.json['item']['counts']['completions'],before['counts']['completions']+1)
        self.assertIn(self.author.id,[a['id'] for a in result.json['item']['top_authors']])
        self.assertEqual(result.json['item']['most_visited_range']['name'],self.data['mountain_range'])
        job_id=self.create_job()
        self.assertEqual(self.create_job(),job_id)
        url=f'/api/admin/reports/{job_id}'
        self.assertEqual(self.client.get(url+'/download',headers=self.admin_h).status_code,409)
        self.assertTrue(process_one(job_id))
        self.assertEqual(self.client.get(url,headers=self.admin_h).json['item']['status'],'DONE')
        pdf=self.client.get(url+'/download',headers=self.admin_h)
        self.assertEqual(pdf.status_code,200,pdf.data[:100])
        self.assertEqual(pdf.mimetype,'application/pdf')
        self.assertTrue(pdf.data.startswith(b'%PDF-'))
        self.assertIn('attachment',pdf.headers['Content-Disposition'])
        self.assertIn('no-store',pdf.headers['Cache-Control'])
        other_admin=self.make_user('ADMIN')
        self.assertEqual(self.client.get(url,headers=self.headers(other_admin)).status_code,404)
        self.assertEqual(self.client.get(url+'/download',headers=self.hiker_h).status_code,403)
        self.assertEqual(self.client.get('/api/admin/reports',headers=self.admin_h).json['items'][0]['id'],job_id)
        self.assertNotEqual(self.create_job(),job_id)

    def test_failure_retry_and_expired_lease(self):
        job_id=self.create_job()
        with patch('app.workers.report_worker.build_pdf',side_effect=RuntimeError('test')):
            self.assertTrue(process_one(job_id))
        db.session.expire_all()
        item=db.session.get(ReportJob,job_id)
        self.assertEqual(item.status,'PENDING')
        self.assertEqual(item.attempts,1)
        self.assertFalse(process_one(job_id))
        item.next_attempt_at=utcnow()-timedelta(seconds=1)
        db.session.commit()
        self.assertTrue(process_one(job_id))
        db.session.expire_all()
        self.assertEqual(db.session.get(ReportJob,job_id).status,'DONE')
        second=self.create_job()
        item=db.session.get(ReportJob,second)
        item.status='PROCESSING';item.attempts=1;item.lease_until=utcnow()-timedelta(seconds=1);item.lease_token='old'
        db.session.commit()
        self.assertTrue(process_one(second))
        db.session.expire_all()
        self.assertEqual(db.session.get(ReportJob,second).status,'DONE')

    def test_crash_on_final_attempt_is_terminal(self):
        job_id=self.create_job()
        item=db.session.get(ReportJob,job_id)
        item.status='PROCESSING';item.attempts=3;item.lease_until=utcnow()-timedelta(seconds=1);item.lease_token='old'
        db.session.commit()
        self.assertFalse(process_one(job_id))
        db.session.expire_all()
        self.assertEqual(db.session.get(ReportJob,job_id).status,'FAILED')

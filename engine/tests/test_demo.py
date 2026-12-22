import unittest
from datetime import date
from app import create_app
from app.extensions import db
from app.models import User, Trail, Completion, DemoDataset, Comment, EmailNotification
from app.services.demo_service import seed_demo, ACCOUNTS, DATASET_KEY
from app.services.author_cache import invalidate_authors
from app.services.trail_cache import invalidate_trails


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.app=create_app({'SOCKETIO_MESSAGE_QUEUE':None})
        self.ctx=self.app.app_context();self.ctx.push()
        self.emails=[name+'@demo.planine.test' for name,_,_,_ in ACCOUNTS]
        # Never delete a pre-existing demonstration installed by a developer.
        if db.session.get(DemoDataset,DATASET_KEY) or db.session.scalar(db.select(User.id).where(User.email.in_(self.emails)).limit(1)):
            self.ctx.pop();self.skipTest('Demo podaci već postoje; testovi ih ne menjaju.')

    def tearDown(self):
        db.session.rollback()
        db.session.execute(db.delete(User).where(User.email.in_(self.emails)))
        db.session.execute(db.delete(DemoDataset).where(DemoDataset.key==DATASET_KEY))
        db.session.commit()
        invalidate_authors();invalidate_trails()
        self.ctx.pop()

    def test_seed_data_and_idempotence(self):
        summary,created=seed_demo('temporary-demo-password')
        self.assertTrue(created)
        self.assertEqual(len(summary['accounts']),9)
        self.assertEqual(len(db.session.scalars(db.select(Trail).where(Trail.id.in_(summary['trail_ids']))).all()),8)
        self.assertEqual(len(db.session.scalars(db.select(Completion).where(Completion.trail_id.in_(summary['trail_ids']))).all()),25)
        user=db.session.scalar(db.select(User).where(User.email=='iva@demo.planine.test'))
        self.assertTrue(user.verify_password('temporary-demo-password'))
        user.last_name='Changed';db.session.commit()
        again,created=seed_demo('a-different-new-password')
        self.assertFalse(created)
        self.assertEqual(again['user_ids'],summary['user_ids'])
        db.session.refresh(user)
        self.assertEqual(user.last_name,'Changed')
        self.assertTrue(user.verify_password('temporary-demo-password'))
        self.assertFalse(user.verify_password('a-different-new-password'))
        self.assertEqual(db.session.scalars(db.select(EmailNotification).where(EmailNotification.recipient.in_(self.emails))).all(),[])

    def test_collision_does_not_change_an_existing_user(self):
        user=User(first_name='Real',last_name='Existing',email='ana@demo.planine.test',birth_date=date(2000,1,1),
            gender='OTHER',country='Srbija',street='Test',street_number='1',role='HIKER')
        user.set_password('existing-password');db.session.add(user);db.session.commit()
        with self.assertRaises(ValueError):seed_demo('temporary-demo-password')
        db.session.refresh(user)
        self.assertEqual(user.role,'HIKER')
        self.assertTrue(user.verify_password('existing-password'))
        self.assertIsNone(db.session.get(DemoDataset,DATASET_KEY))

    def test_cli_validation_and_registration(self):
        result=self.app.test_cli_runner().invoke(args=['seed-demo','--password','short'])
        self.assertNotEqual(result.exit_code,0)
        self.assertIn('Lozinka',result.output)
        self.assertIsNone(db.session.get(DemoDataset,DATASET_KEY))

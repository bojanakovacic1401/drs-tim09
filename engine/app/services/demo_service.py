"""Optional, idempotent fixtures for the oral demonstration. No external mail is sent."""
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import text
from app.extensions import db
from app.models import (User, Trail, TrailImage, Rating, Favorite, Comment, Completion,
                        CompletionImage, Follow, Notification, AuthorRequest, DemoDataset)
from app.models.trail import utcnow
from app.services.author_cache import invalidate_authors
from app.services.trail_cache import invalidate_trails
from app.services.trail_validation import trail_data

DATASET_KEY = 'hiking-demo-v1'
ACCOUNTS = [
    ('admin', 'Admin', 'Demo', 'ADMIN'),
    ('ana', 'Ana', 'Jović', 'AUTHOR'), ('marko', 'Marko', 'Petrović', 'AUTHOR'),
    ('jelena', 'Jelena', 'Ilić', 'AUTHOR'), ('luka', 'Luka', 'Savić', 'AUTHOR'),
    ('milica', 'Milica', 'Đorđević', 'AUTHOR'),
    ('iva', 'Iva', 'Lukić', 'HIKER'), ('nikola', 'Nikola', 'Marić', 'HIKER'),
    ('zahtev', 'Teodora', 'Test', 'HIKER'),
]
ROUTES = [
    ('Fruška gora - šumski krug', 'Fruška gora', 45.15, 19.81, 539, 8.4, 280, 'EASY', 0),
    ('Tara - vidikovac', 'Tara', 43.95, 19.43, 1065, 11.2, 430, 'MEDIUM', 1),
    ('Stara planina - uspon na vrh', 'Stara planina', 43.39, 22.68, 2169, 16.5, 750, 'HARD', 2),
    ('Kopaonik - grebenska staza', 'Kopaonik', 43.27, 20.83, 2017, 12.0, 570, 'MEDIUM', 3),
    ('Zlatibor - kružna ruta', 'Zlatibor', 43.66, 19.64, 1496, 10.3, 480, 'MEDIUM', 4),
    ('Fruška gora - lagana šetnja', 'Fruška gora', 45.18, 19.79, 420, 5.8, 160, 'EASY', 0),
    ('Tara - staza kroz šumu', 'Tara', 43.92, 19.42, 1200, 9.1, 350, 'EASY', 1),
    ('Stara planina - panoramska ruta', 'Stara planina', 43.37, 22.63, 1750, 13.6, 620, 'HARD', 2),
]


def illustration(label, variant):
    # Original geometric illustrations, clearly marked as demonstration data.
    image = Image.new('RGB', (960, 540), (226, 237, 226))
    draw = ImageDraw.Draw(image)
    draw.ellipse((700,55,780,135), fill=(239,194,105))
    draw.polygon([(0,370),(210,130+variant*9),(440,390),(680,165),(960,350),(960,540),(0,540)],fill=(151,181,158))
    draw.polygon([(0,470),(330,210),(670,460),(870,300),(960,380),(960,540),(0,540)],fill=(55,103,80))
    draw.line([(480,540),(490,470),(430,410),(440,370)],fill=(234,215,166),width=16)
    font_path=Path(__file__).resolve().parent.parent/'assets/fonts/DejaVuSans-Bold.ttf'
    font=ImageFont.truetype(str(font_path),26)
    draw.rounded_rectangle((26,26,480,75),radius=9,fill=(250,252,247))
    draw.text((40,36),'DEMO / ILUSTRACIJA',font=font,fill=(35,91,66))
    draw.rectangle((0,478,960,540),fill=(24,53,43))
    draw.text((28,493),label,font=font,fill='white')
    stream=BytesIO();image.save(stream,'JPEG',quality=86)
    return stream.getvalue()


def seed_demo(password):
    if not isinstance(password,str) or not 8<=len(password)<=128:
        raise ValueError('Lozinka mora imati od 8 do 128 znakova.')
    # Only this command uses the advisory lock, so two seed invocations cannot duplicate data.
    db.session.execute(text('SELECT pg_advisory_xact_lock(1946202610)'))
    prior=db.session.get(DemoDataset,DATASET_KEY)
    if prior:
        summary=prior.summary
        db.session.commit()
        return summary,False
    emails=[name+'@demo.planine.test' for name,_,_,_ in ACCOUNTS]
    if db.session.scalar(db.select(User.id).where(User.email.in_(emails)).limit(1)):
        db.session.rollback()
        raise ValueError('Neki demo email je već zauzet. Postojeći nalozi nisu izmenjeni.')
    users=[]
    for name,first,last,role in ACCOUNTS:
        user=User(first_name=first,last_name=last,email=name+'@demo.planine.test',birth_date=date(2000,1,15),
                  gender='OTHER',country='Srbija',street='Demo ulica',street_number='1',role=role)
        user.set_password(password)
        db.session.add(user);users.append(user)
    db.session.flush()
    authors=users[1:6];hikers=users[6:]
    trails=[]
    for i,(name,massif,lat,lon,height,length,gain,difficulty,author) in enumerate(ROUTES):
        fields=trail_data(dict(name='DEMO · '+name,mountain_range=massif,trail_type='Kružna staza',
            length_km=length,elevation_gain_m=gain,highest_point_m=height,latitude=lat,longitude=lon,
            season='Primer za demonstraciju',departure_time='08:00',duration_minutes=150+i*25,
            difficulty=difficulty,group_size=4,equipment='Primer opreme za testiranje forme.',
            route_steps=['Demonstracioni polazak.','Primer deonice uspona.','Povratak i završetak.'],
            marked=True,water_source=i%2==0,mountain_hut=i%3==0,child_friendly=difficulty=='EASY',pets_allowed=i%2==0))
        trail=Trail(author_id=authors[author].id,**fields)
        db.session.add(trail);db.session.flush();trails.append(trail)
        db.session.add(TrailImage(trail_id=trail.id,content=illustration(massif,i)))
        for j,hiker in enumerate(hikers):
            db.session.add(Rating(user_id=hiker.id,trail_id=trail.id,score=max(1,5-(i+j)%3)))
            item=Completion(user_id=hiker.id,trail_id=trail.id,completed_on=date.today()-timedelta(days=2+i+j),
                duration_minutes=trail.duration_minutes+20-j*10,distance_km=length,weather=['SUNNY','CLOUDY','FOG'][j])
            db.session.add(item);db.session.flush()
            if i==0 and j==0:db.session.add(CompletionImage(completion_id=item.id,content=illustration('Zapis sa staze',0)))
        db.session.add(Comment(user_id=hikers[i%3].id,trail_id=trail.id,title='Demo komentar',
            text='Primer komentara za proveru izmena, brisanja i prikaza staze.'))
        db.session.add(Favorite(user_id=hikers[0].id,trail_id=trail.id))
        db.session.add(Follow(user_id=hikers[0].id,trail_id=trail.id))
    db.session.add(Completion(user_id=authors[0].id,trail_id=trails[2].id,
        completed_on=date.today()-timedelta(days=12),duration_minutes=260,distance_km=16.5,weather='SUNNY'))
    db.session.add(AuthorRequest(user_id=hikers[2].id))
    db.session.add(AuthorRequest(user_id=hikers[1].id,status='REJECTED',reason='Demo primer odbijanja.',decided_at=utcnow()))
    db.session.add(Notification(user_id=hikers[0].id,trail_id=trails[0].id,kind='DEMO',
        title='Dobro došli u demonstraciju',body='Ovo je početno demo obaveštenje. Pratite stazu i dodajte novi prelazak sa drugog naloga.'))
    summary=dict(accounts=[dict(email=u.email,role=u.role) for u in users],user_ids=[u.id for u in users],
                 trail_ids=[t.id for t in trails],trails=8,completions=25,ratings=24,comments=8)
    db.session.add(DemoDataset(key=DATASET_KEY,summary=summary))
    db.session.commit()
    invalidate_authors();invalidate_trails()
    return summary,True

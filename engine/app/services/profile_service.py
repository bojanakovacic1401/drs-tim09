from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import ProfileImage
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthError
from app.services.auth_validation import registration_data


def encode_profile_image(file):
    if not file:
        raise ValueError('Izaberite sliku.')
    raw = file.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise ValueError('Slika ne sme biti veća od 5 MB.')
    try:
        with Image.open(BytesIO(raw)) as image:
            if image.format not in ('PNG', 'JPEG', 'WEBP') or image.width * image.height > 20_000_000:
                raise ValueError('Dozvoljene su PNG, JPEG i WebP slike do 20 megapiksela.')
            image = ImageOps.exif_transpose(image).convert('RGB')
            image.thumbnail((512, 512))
            output = BytesIO()
            image.save(output, format='JPEG', quality=88)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError('Fajl nije ispravna slika.') from None


class ProfileService:
    @staticmethod
    def update(user, data):
        if not isinstance(data, dict):
            raise ValueError('Neispravan zahtev.')
        new_password = data.get('password', '')
        if not isinstance(new_password, str):
            raise ValueError('Neispravna lozinka.')
        fields, _ = registration_data(data | {'password': new_password or 'placeholder-password'})
        user = UserRepository.lock(user.id)
        if not user:
            raise AuthError('Korisnik ne postoji.', 401)
        if new_password or fields['email'] != user.email:
            current = data.get('current_password')
            if not isinstance(current, str) or len(current) > 128 or not user.verify_password(current):
                raise AuthError('Trenutna lozinka nije ispravna.', 403)
        for key, value in fields.items():
            setattr(user, key, value)
        if new_password:
            user.set_password(new_password)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            raise AuthError('Email je već registrovan.', 409) from None
        return user, bool(new_password)

    @staticmethod
    def save_image(user, file):
        content = encode_profile_image(file)
        if not UserRepository.lock(user.id):
            raise AuthError('Korisnik ne postoji.', 401)
        image = db.session.get(ProfileImage, user.id)
        if image:
            image.content = content
        else:
            db.session.add(ProfileImage(user_id=user.id, content=content))
        db.session.commit()

    @staticmethod
    def remove_image(user):
        if not UserRepository.lock(user.id):
            raise AuthError('Korisnik ne postoji.', 401)
        image = db.session.get(ProfileImage, user.id)
        if image:
            db.session.delete(image)
        db.session.commit()

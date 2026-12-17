import click
from datetime import date
from flask.cli import with_appcontext
from app.models import User
from app.repositories.user_repository import UserRepository
from app.services.auth_validation import normalize_email
from sqlalchemy.exc import IntegrityError
from app.extensions import db


@click.command('create-admin')
@click.option('--email', prompt=True)
@click.option('--password', prompt=True, hide_input=True, confirmation_prompt=True)
@with_appcontext
def create_admin(email, password):
    """Create a development administrator explicitly; never promote a registered user."""
    try:
        email = normalize_email(email)
    except ValueError as exc:
        raise click.ClickException(str(exc))
    if not 8 <= len(password) <= 128:
        raise click.ClickException('Lozinka mora imati 8 do 128 znakova.')
    if UserRepository.by_email(email):
        raise click.ClickException('Email je zauzet. Izaberite drugi.')
    # These profile fields are placeholders on the initial admin account, editable in the UI.
    user = User(first_name='Admin', last_name='Sistema', email=email, birth_date=date(2000, 1, 1),
                gender='OTHER', country='Srbija', street='Nije uneto', street_number='0', role='ADMIN')
    user.set_password(password)
    try:
        UserRepository.create(user)
    except IntegrityError:
        db.session.rollback()
        raise click.ClickException('Email je zauzet.') from None
    click.echo(f'Administrator {email} je kreiran.')

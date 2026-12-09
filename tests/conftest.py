import re
from urllib.parse import urlparse

import pytest

from app import create_app
from app.extensions import db, mail
from app.models.api_key import APIKey
from app.models.user import User


def _assert_safe_test_db(uri):
    """The suite drops every table when it finishes. Refuse to run it against
    anything but a local database unless explicitly allowed."""
    import os
    host = urlparse(uri).hostname or ''
    if host not in ('localhost', '127.0.0.1', '::1', 'postgres', 'db') and os.environ.get('ALLOW_REMOTE_TEST_DB') != '1':
        pytest.exit(
            f'TEST_DATABASE_URI points at "{host}". The tests drop all tables, so they only run '
            'against a local database. Set ALLOW_REMOTE_TEST_DB=1 to override.',
            returncode=2,
        )


@pytest.fixture(scope="module")
def app():
    app = create_app('app.config.Staging')
    _assert_safe_test_db(app.config['SQLALCHEMY_DATABASE_URI'])
    with app.app_context():
        db.drop_all()
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture(scope="module")
def test_client(app):
    # No "with" block: keeping a request context open across tests clashes
    # with pytest-flask's per-test context and raises "Popped wrong context".
    return app.test_client()


@pytest.fixture
def api_key_header(app):
    with app.app_context():
        key = APIKey()
        db.session.add(key)
        db.session.commit()
        return {'x-api-key': key.key}


def sign_up(client, email, matric_no, password='Testpass1!'):
    """Create a student through the real signup route (multipart form)."""
    return client.post('/api/users', data={
        'firstname': 'Test',
        'lastname': 'User',
        'email': email,
        'password': password,
        'current_level': '100L',
        'matric_no': matric_no,
    })


def otp_from_outbox(outbox):
    """Pull the 6-digit code out of the last email sent."""
    assert outbox, 'no email was sent'
    match = re.search(r'<strong>(\d{6})</strong>', outbox[-1].html)
    assert match, 'no OTP in email body'
    return match.group(1)


def confirm(app, email):
    with app.app_context():
        user = User.query.filter_by(email=email).first()
        user.is_confirmed = True
        db.session.commit()


def make_admin(app, email='admin@example.com', password='Adminpass1!', super_admin=True):
    with app.app_context():
        user = User.query.filter_by(email=email).first()
        if not user:
            user = User(email=email, firstname='Ad', lastname='Min', is_admin=True,
                        is_super_admin=super_admin, is_confirmed=True)
            user.hash_password(password)
            db.session.add(user)
            db.session.commit()
    return email, password


@pytest.fixture
def outbox(app):
    with mail.record_messages() as sent:
        yield sent


@pytest.fixture
def user_token_header(app, test_client):
    email = 'tokenuser@example.com'
    with app.app_context():
        exists = User.query.filter_by(email=email).first()
    if not exists:
        sign_up(test_client, email, 'SCI/00/00/0001')
        confirm(app, email)
    response = test_client.post('/api/users/login', json={'email': email, 'password': 'Testpass1!'})
    assert response.status_code == 200, response.json
    return {'Authorization': f"Bearer {response.json['access_token']}"}

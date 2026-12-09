from app.extensions import db
from app.models.user import User
from app.models.user_activity import UserActivity

from tests.conftest import sign_up, otp_from_outbox, confirm


def test_signup_sends_otp_and_confirm_works(app, test_client, outbox):
    response = sign_up(test_client, 'New.Student@Example.com ', 'SCI/21/22/0001')
    assert response.status_code == 201, response.json
    # Emails are stored trimmed and lower-cased.
    assert response.json['email'] == 'new.student@example.com'

    otp = otp_from_outbox(outbox)

    # Login is refused until the email is confirmed.
    refused = test_client.post('/api/users/login', json={'email': 'new.student@example.com', 'password': 'Testpass1!'})
    assert refused.status_code == 403

    bad = test_client.post('/api/users/confirm', json={'email': 'new.student@example.com', 'otp': '000000' if otp != '000000' else '111111'})
    assert bad.status_code == 400

    good = test_client.post('/api/users/confirm', json={'email': 'new.student@example.com', 'otp': otp})
    assert good.status_code == 200
    assert b'Email confirmed successfully' in good.data

    # The OTP is single use.
    again = test_client.post('/api/users/confirm', json={'email': 'new.student@example.com', 'otp': otp})
    assert again.status_code == 400


def test_duplicate_signup_is_409(test_client):
    sign_up(test_client, 'dupe@example.com', 'SCI/21/22/0002')
    response = sign_up(test_client, 'dupe@example.com', 'SCI/21/22/0003')
    assert response.status_code == 409


def test_login_email_is_case_insensitive(app, test_client):
    sign_up(test_client, 'casey@example.com', 'SCI/21/22/0004')
    confirm(app, 'casey@example.com')
    response = test_client.post('/api/users/login', json={'email': '  CASEY@Example.com', 'password': 'Testpass1!'})
    assert response.status_code == 200
    assert 'access_token' in response.json
    assert response.json['user']['email'] == 'casey@example.com'


def test_login_with_matric(app, test_client):
    sign_up(test_client, 'matric@example.com', 'SCI/21/22/0005')
    confirm(app, 'matric@example.com')
    response = test_client.post('/api/users/login/matric', json={'matric_no': 'sci/21/22/0005 ', 'password': 'Testpass1!'})
    assert response.status_code == 200
    assert 'access_token' in response.json


def test_matric_login_requires_fields_and_confirmation(app, test_client):
    assert test_client.post('/api/users/login/matric', json={}).status_code == 400
    assert test_client.post('/api/users/login/matric').status_code == 400
    sign_up(test_client, 'unconfirmed@example.com', 'SCI/21/22/0006')
    response = test_client.post('/api/users/login/matric', json={'matric_no': 'SCI/21/22/0006', 'password': 'Testpass1!'})
    assert response.status_code == 403


def test_login_wrong_password(test_client):
    response = test_client.post('/api/users/login', json={'email': 'casey@example.com', 'password': 'wrong'})
    assert response.status_code == 401


def test_deactivated_user_cannot_login(app, test_client):
    sign_up(test_client, 'inactive@example.com', 'SCI/21/22/0007')
    confirm(app, 'inactive@example.com')
    with app.app_context():
        user = User.query.filter_by(email='inactive@example.com').first()
        user.is_active = False
        db.session.commit()
    response = test_client.post('/api/users/login', json={'email': 'inactive@example.com', 'password': 'Testpass1!'})
    assert response.status_code == 403


def test_get_me(test_client, user_token_header):
    response = test_client.get('/api/users/me', headers=user_token_header)
    assert response.status_code == 200
    assert response.json['email'] == 'tokenuser@example.com'
    assert 'password_hash' not in response.json


def test_edit_user_keeps_fields_not_sent(app, test_client, user_token_header):
    me = test_client.get('/api/users/me', headers=user_token_header).json
    with app.app_context():
        user = db.session.get(User, me['id'])
        user.profile_picture = 'https://pic.example/old.png'
        db.session.commit()

    response = test_client.put(f"/api/users/update/{me['id']}", data={'bio': 'Hello'}, headers=user_token_header)
    assert response.status_code == 200

    with app.app_context():
        user = db.session.get(User, me['id'])
        assert user.bio == 'Hello'
        assert user.current_level == '100L'
        assert user.profile_picture == 'https://pic.example/old.png'


def test_cannot_edit_someone_else(test_client, user_token_header):
    response = test_client.put('/api/users/update/99999', data={'bio': 'x'}, headers=user_token_header)
    assert response.status_code == 403


def test_list_users(test_client, user_token_header):
    response = test_client.get('/api/users?page=1&per_page=10', headers=user_token_header)
    assert response.status_code == 200
    data = response.json
    assert {'users', 'total', 'pages', 'current_page'} <= set(data)
    assert data['current_page'] == 1


def test_forgot_and_reset_password(app, test_client, outbox):
    sign_up(test_client, 'reset@example.com', 'SCI/21/22/0008')
    confirm(app, 'reset@example.com')
    signup_otp = otp_from_outbox(outbox)

    # The resend cooldown applies across processes now that OTPs live in the DB.
    # Move the last request back so the reset request isn't throttled.
    from app.models.otp import OTPCode
    import datetime
    with app.app_context():
        record = db.session.get(OTPCode, 'reset@example.com')
        record.last_request_time -= datetime.timedelta(minutes=5)
        db.session.commit()

    response = test_client.post('/api/users/forgot-password', json={'email': 'reset@example.com'})
    assert response.status_code == 200, response.json
    reset_otp = otp_from_outbox(outbox)

    # A sign-up code can't be used to reset a password.
    if signup_otp != reset_otp:
        wrong = test_client.post('/api/users/reset-password', json={
            'email': 'reset@example.com', 'otp': signup_otp, 'new_password': 'Newpass1!'})
        assert wrong.status_code == 400

    response = test_client.post('/api/users/reset-password', json={
        'email': 'reset@example.com', 'otp': reset_otp, 'new_password': 'Newpass1!'})
    assert response.status_code == 200
    assert b'Password reset successful' in response.data

    login = test_client.post('/api/users/login', json={'email': 'reset@example.com', 'password': 'Newpass1!'})
    assert login.status_code == 200


def test_resend_otp_is_rate_limited(test_client, outbox):
    sign_up(test_client, 'resend@example.com', 'SCI/21/22/0009')
    response = test_client.post('/api/users/resend-otp', json={'email': 'resend@example.com'})
    assert response.status_code == 429


def test_forgot_password_unknown_email(test_client):
    response = test_client.post('/api/users/forgot-password', json={'email': 'nobody@example.com'})
    assert response.status_code == 404


def test_delete_own_account_with_activity(app, test_client):
    sign_up(test_client, 'deleteme@example.com', 'SCI/21/22/0010')
    confirm(app, 'deleteme@example.com')
    login = test_client.post('/api/users/login', json={'email': 'deleteme@example.com', 'password': 'Testpass1!'})
    token = login.json['access_token']
    user_id = login.json['user']['id']
    headers = {'Authorization': f'Bearer {token}'}

    # Profile edit writes a user_activities row, which used to block deletion.
    test_client.put(f'/api/users/update/{user_id}', data={'bio': 'bye'}, headers=headers)
    with app.app_context():
        assert UserActivity.query.filter_by(user_id=user_id).count() >= 1

    response = test_client.delete(f'/api/users/delete/{user_id}', headers=headers)
    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(User, user_id) is None

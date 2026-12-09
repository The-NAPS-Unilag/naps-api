from app.models.api_key import APIKey
from app.models.user import User
from tests.conftest import sign_up


def _login_admin(client, email, password, api_key):
    return client.post('/api/admins/login', json={'email': email, 'password': password},
                       headers={'X-API-Key': api_key})


def test_create_admin_makes_a_super_admin_who_can_log_in(app, test_client):
    runner = app.test_cli_runner()
    result = runner.invoke(args=[
        'create-admin', '--email', ' Boss@Example.com ', '--firstname', 'Ada',
        '--lastname', 'Boss', '--password', 'Adminpass1!',
    ])
    assert result.exit_code == 0, result.output
    with app.app_context():
        user = User.query.filter_by(email='boss@example.com').one()
        assert user.is_admin and user.is_super_admin and user.is_confirmed

    key = runner.invoke(args=['create-api-key'])
    assert key.exit_code == 0, key.output
    with app.app_context():
        assert APIKey.query.filter_by(key=key.output.strip()).first() is not None

    res = _login_admin(test_client, 'boss@example.com', 'Adminpass1!', key.output.strip())
    assert res.status_code == 200
    assert 'access_token' in res.get_json()


def test_create_admin_refuses_weak_password_and_duplicates(app):
    runner = app.test_cli_runner()
    weak = runner.invoke(args=[
        'create-admin', '--email', 'weak@example.com', '--firstname', 'W',
        '--lastname', 'K', '--password', 'short',
    ])
    assert weak.exit_code != 0

    dup = runner.invoke(args=[
        'create-admin', '--email', 'boss@example.com', '--firstname', 'A',
        '--lastname', 'B', '--password', 'Adminpass1!',
    ])
    assert dup.exit_code != 0
    assert '--promote' in dup.output


def test_promote_turns_a_student_into_an_admin(app, test_client, api_key_header):
    sign_up(test_client, 'student.admin@example.com', '190000999')
    runner = app.test_cli_runner()
    result = runner.invoke(args=[
        'create-admin', '--email', 'student.admin@example.com', '--promote',
        '--no-super', '--password', 'Newadmin1!',
    ])
    assert result.exit_code == 0, result.output
    with app.app_context():
        user = User.query.filter_by(email='student.admin@example.com').one()
        assert user.is_admin and not user.is_super_admin and user.is_confirmed
    res = test_client.post('/api/admins/login', headers=api_key_header,
                           json={'email': 'student.admin@example.com', 'password': 'Newadmin1!'})
    assert res.status_code == 200

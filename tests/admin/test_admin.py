from app.extensions import db
from app.models.user import User

from tests.conftest import sign_up, confirm, make_admin


def admin_headers(test_client, api_key_header):
    email, password = make_admin(test_client.application)
    response = test_client.post('/api/admins/login', json={'email': email, 'password': password},
                                headers=api_key_header)
    assert response.status_code == 200, response.json
    return {**api_key_header, 'Authorization': f"Bearer {response.json['access_token']}"}


def test_admin_login(test_client, api_key_header):
    admin_headers(test_client, api_key_header)


def test_student_cannot_use_admin_login(app, test_client, api_key_header):
    sign_up(test_client, 'student@example.com', 'SCI/21/22/1001')
    confirm(app, 'student@example.com')
    response = test_client.post('/api/admins/login', json={'email': 'student@example.com', 'password': 'Testpass1!'},
                                headers=api_key_header)
    assert response.status_code == 401


def test_admin_lists_users(test_client, api_key_header):
    headers = admin_headers(test_client, api_key_header)
    response = test_client.get('/api/admins/users', headers=headers)
    assert response.status_code == 200
    emails = [u['email'] for u in response.json]
    assert 'student@example.com' in emails


def test_admin_deactivate_blocks_login(app, test_client, api_key_header):
    headers = admin_headers(test_client, api_key_header)
    with app.app_context():
        student_id = User.query.filter_by(email='student@example.com').first().id
    assert test_client.put(f'/api/admins/users/{student_id}/deactivate', headers=headers).status_code == 200
    login = test_client.post('/api/users/login', json={'email': 'student@example.com', 'password': 'Testpass1!'})
    assert login.status_code == 403
    assert test_client.put(f'/api/admins/users/{student_id}/reactivate', headers=headers).status_code == 200
    login = test_client.post('/api/users/login', json={'email': 'student@example.com', 'password': 'Testpass1!'})
    assert login.status_code == 200


def test_admin_delete_user_with_history(app, test_client, api_key_header):
    headers = admin_headers(test_client, api_key_header)
    sign_up(test_client, 'gone@example.com', 'SCI/21/22/1002')
    confirm(app, 'gone@example.com')
    login = test_client.post('/api/users/login', json={'email': 'gone@example.com', 'password': 'Testpass1!'})
    uid = login.json['user']['id']
    user_headers = {'Authorization': f"Bearer {login.json['access_token']}"}
    # Leave some history behind: feedback + activity.
    test_client.post('/api/feedback/', json={'category': 'bug', 'message': 'hi'}, headers=user_headers)
    test_client.put(f'/api/users/update/{uid}', data={'bio': 'x'}, headers=user_headers)

    response = test_client.delete(f'/api/admins/users/{uid}', headers=headers)
    assert response.status_code == 200, response.json
    with app.app_context():
        assert db.session.get(User, uid) is None


def test_mentorship_admin_routes_need_admin_not_500(test_client, api_key_header):
    headers = admin_headers(test_client, api_key_header)
    response = test_client.get('/api/mentorship/applications', headers=headers)
    assert response.status_code == 200


def test_admin_routes_reject_students(app, test_client, api_key_header):
    login = test_client.post('/api/users/login', json={'email': 'student@example.com', 'password': 'Testpass1!'})
    headers = {**api_key_header, 'Authorization': f"Bearer {login.json['access_token']}"}
    assert test_client.get('/api/admins/users', headers=headers).status_code == 403

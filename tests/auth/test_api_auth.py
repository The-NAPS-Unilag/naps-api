from app.models.api_key import APIKey


def test_protected_route_needs_jwt(test_client):
    response = test_client.get('/api/users/me')
    assert response.status_code == 401


def test_admin_login_needs_api_key(test_client):
    response = test_client.post('/api/admins/login', json={'email': 'x@y.z', 'password': 'p'})
    assert response.status_code == 401
    assert b'API key is missing' in response.data


def test_admin_login_rejects_bad_api_key(test_client):
    response = test_client.post('/api/admins/login', json={'email': 'x@y.z', 'password': 'p'},
                                headers={'x-api-key': 'nope'})
    assert response.status_code == 401
    assert b'Invalid API key' in response.data


def test_test_key_endpoint_saves_a_usable_key(app, test_client):
    response = test_client.post('/api/test_generate_api_key')
    assert response.status_code == 201
    key = response.json['api_key']
    with app.app_context():
        assert APIKey.query.filter_by(key=key).first() is not None


def test_test_key_endpoint_is_off_outside_testing(app, test_client):
    app.config['TESTING'] = False
    try:
        response = test_client.post('/api/test_generate_api_key')
        assert response.status_code == 404
    finally:
        app.config['TESTING'] = True


def test_health(test_client):
    response = test_client.get('/health')
    assert response.status_code == 200
    assert response.json['database'] == 'healthy'


def test_cors_allows_localhost_any_port(test_client):
    response = test_client.options('/api/events/', headers={
        'Origin': 'http://127.0.0.1:4173',
        'Access-Control-Request-Method': 'GET',
    })
    assert response.headers.get('Access-Control-Allow-Origin') == 'http://127.0.0.1:4173'


def test_cors_blocks_unknown_origin(test_client):
    response = test_client.options('/api/events/', headers={
        'Origin': 'https://evil.example.com',
        'Access-Control-Request-Method': 'GET',
    })
    assert 'Access-Control-Allow-Origin' not in response.headers

from decouple import config

from app import create_app
from app.socketio import socketio

app = create_app()

if __name__ == '__main__':
    # Port 5000 is taken by AirPlay Receiver on recent macOS, so default to 5001
    # locally. Override with PORT / HOST / FLASK_DEBUG.
    socketio.run(
        app,
        host=config('HOST', default='127.0.0.1'),
        port=config('PORT', default=5001, cast=int),
        debug=config('FLASK_DEBUG', default=True, cast=bool),
        allow_unsafe_werkzeug=True,
    )

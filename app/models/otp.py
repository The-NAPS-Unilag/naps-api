from app.extensions import db


class OTPCode(db.Model):
    """One pending OTP per email address.

    OTPs used to live in a Python dict, which broke as soon as the API ran in
    more than one process (gunicorn workers, serverless) or restarted. Keeping
    them in the database makes confirm/reset work wherever the request lands.
    """

    __tablename__ = 'otp_codes'

    email = db.Column(db.String(120), primary_key=True)
    hashed_otp = db.Column(db.String(256), nullable=False)
    purpose = db.Column(db.String(32), nullable=False, default='verify')
    expires_at = db.Column(db.DateTime, nullable=False)
    request_count = db.Column(db.Integer, nullable=False, default=0)
    first_request_time = db.Column(db.DateTime, nullable=False)
    last_request_time = db.Column(db.DateTime, nullable=False)

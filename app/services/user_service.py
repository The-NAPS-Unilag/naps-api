import string
import datetime
import secrets

from flask import current_app, jsonify
from flask_mail import Message

from app.extensions import db, mail
import re
from app.models.user import User
from app.models.mentorship import Mentorship
from app.models.otp import OTPCode
from app.schemas.user_schema import UserSchema
from werkzeug.security import generate_password_hash, check_password_hash
from email_validator import validate_email, EmailNotValidError
from sqlalchemy import func, or_


# OTP Configuration
OTP_REQUEST_LIMIT = 3
OTP_REQUEST_WINDOW = datetime.timedelta(minutes=15)
OTP_RESEND_COOLDOWN = datetime.timedelta(minutes=1)
OTP_EXPIRY_TIME = datetime.timedelta(minutes=5)


def _utcnow():
    return datetime.datetime.utcnow()


def _store_otp(email, hashed_otp, purpose, now):
    """Save a new OTP for this email, enforcing the rate limits.

    Returns None on success, or a (response, status) tuple when the request
    should be refused.
    """
    record = db.session.get(OTPCode, email)
    if record:
        in_window = now - record.first_request_time < OTP_REQUEST_WINDOW
        if record.request_count >= OTP_REQUEST_LIMIT and in_window:
            return jsonify({'message': 'OTP request limit exceeded'}), 429
        if now - record.last_request_time < OTP_RESEND_COOLDOWN:
            return jsonify({'message': 'Please wait before requesting a new OTP'}), 429
        if not in_window:
            # The window has passed: start counting again.
            record.request_count = 0
            record.first_request_time = now
    else:
        record = OTPCode(email=email, request_count=0, first_request_time=now)
        db.session.add(record)

    record.hashed_otp = hashed_otp
    record.purpose = purpose
    record.expires_at = now + OTP_EXPIRY_TIME
    record.request_count += 1
    record.last_request_time = now
    db.session.commit()
    return None


def _delete_otp(email):
    record = db.session.get(OTPCode, email)
    if record:
        db.session.delete(record)
        db.session.commit()


def generate_otp():
    """
    Generate a 6-digit OTP.

    This function generates a 6-digit OTP using random digits.

    Returns:
        str: A 6-digit OTP.
    """
    return ''.join(secrets.choice(string.digits) for _ in range(6))

def validate_email_format(email: str) -> bool:
    """
    Validate the format of an email address.

    This function uses the email_validator library to validate the format of an email address.

    Args:
        email (str): The email address to validate.

    Returns:
        bool: True if the email format is valid, False otherwise.
    """
    try:
        # Format check only: a DNS deliverability lookup is slow, fails offline
        # and rejects reserved test domains.
        validate_email(email, check_deliverability=False)
        return True
    except EmailNotValidError:
        return False

def send_verification_email(user):
    """
    Send a verification email with an OTP.

    This function validates the email format, generates an OTP, and sends a verification email
    to the user. It also handles OTP request limits and stores the OTP securely.

    Args:
        user (User): The user object to send the verification email to.

    Returns:
        Response: A JSON response indicating the result of the email sending process.
    """
    try:
        # Validate email format
        if not validate_email_format(user.email):
            return jsonify({'message': 'Invalid email format'}), 400

        # Generate OTP
        otp = generate_otp()
        now = _utcnow()

        # Hash OTP before storing
        hashed_otp = generate_password_hash(otp)

        refused = _store_otp(user.email, hashed_otp, 'verify', now)
        if refused:
            return refused

        # Send email
        msg = Message('Email Verification',
                      sender=current_app.config['MAIL_DEFAULT_SENDER'],
                      recipients=[user.email])

        msg.html = f'''
        <h2>Email Verification</h2>
        <p>Your OTP is: <strong>{otp}</strong></p>
        <p>This OTP will expire in {int(OTP_EXPIRY_TIME.total_seconds() // 60)} minutes.</p>
        <small>If you did not request this, please ignore this email.</small>
        '''

        mail.send(msg)
        return jsonify({'message': 'OTP sent successfully'}), 200

    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Email sending failed: {str(e)}")
        return jsonify({'message': 'Email could not be sent'}), 500

def verify_otp(email: str, otp: str, purpose: str = None) -> bool:
    """
    Verify an OTP for a given email address.

    This function verifies if the provided OTP matches the stored OTP for the given email address
    and if the OTP has not expired.

    Args:
        email (str): The email address to verify the OTP for.
        otp (str): The OTP to verify.

    Returns:
        bool: True if the OTP is valid, False otherwise.
    """

    record = db.session.get(OTPCode, email) if email else None
    if not record:
        return False
    # A sign-up code must not reset a password, and the other way round.
    if purpose and record.purpose != purpose:
        return False

    if _utcnow() > record.expires_at:
        _delete_otp(email)
        return False

    try:
        if check_password_hash(record.hashed_otp, str(otp or '')):
            _delete_otp(email)
            return True
    except Exception:
        pass

    return False

def confirm_user_email(email: str, otp: str):
    """
    Confirm a user's email address.

    This function sets the user's email confirmation status to True.

    Args:
        email (str): The email address to confirm.
        otp (str): The OTP to verify.
    """
    if verify_otp(email, otp, 'verify'):
        user = filter_by_email(email)
        if user:
            user.is_confirmed = True
            user.confirmed_on = datetime.datetime.now()
            db.session.commit()
            return jsonify({'message': 'Email confirmed successfully'}), 200

    return jsonify({'message': 'Invalid or expired OTP'}), 400

def cleanup_expired_otps():
    """
    Clean up expired OTP entries
    """
    OTPCode.query.filter(OTPCode.expires_at < _utcnow()).delete()
    db.session.commit()

def get_user_by_id(user_id):
    """Get a single user by their ID."""
    return User.query.get(user_id)


def user_exist(user_id):
    """Check if a user exists by user ID."""
    try:
        get_user_by_id(user_id)
    except BaseException:
        return jsonify({'msg': 'User not found'}), 404


def filter_by_email(email):
    """Find a user by email, ignoring case and stray whitespace."""
    if not email:
        return None
    return User.query.filter(func.lower(User.email) == email.strip().lower()).first()


def filter_by_matric(matric_no):
    """Find a user by matric number, ignoring case and stray whitespace."""
    if not matric_no:
        return None
    return User.query.filter(func.lower(User.matric_no) == matric_no.strip().lower()).first()


def create_user(firstname, lastname, email, current_level, matric_no, password, departmental_fees=None, profile_picture=None):
    """Create a new user."""
    user_schema = UserSchema()

    new_user = User(
        firstname=firstname,
        lastname=lastname,
        email=email.strip().lower(),
        current_level=current_level,
        matric_no=matric_no.strip() if matric_no else matric_no,
        departmental_fees=departmental_fees,
        profile_picture=profile_picture
    )

    new_user.hash_password(password)
    db.session.add(new_user)
    db.session.commit()

    send_verification_email(new_user)
    return user_schema.dump(new_user)


def _validate_password(password):
    """Validate password against security requirements."""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter."
    if not re.search(r'[0-9]', password):
        return False, "Password must contain at least one number."
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False, "Password must contain at least one special character."
    return True, ""


def create_admin_user(email, password, firstname, lastname, is_super_admin=False):
    """Create a new admin or super admin user."""
    is_valid, message = _validate_password(password)
    if not is_valid:
        return None, message

    if User.query.filter_by(email=email).first():
        return None, "An account with this email already exists."

    user = User(
        email=email,
        firstname=firstname,
        lastname=lastname,
        is_admin=True,
        is_super_admin=is_super_admin,
        is_confirmed=True
    )
    user.hash_password(password)
    db.session.add(user)
    db.session.commit()
    return user, "Admin user created successfully."


def get_all_users(search=None):
    """Get all non-admin users, with optional search."""
    query = User.query.filter_by(is_admin=False, is_super_admin=False).filter(
        ~User.email.like('%@deleted.invalid')
    )
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            or_(
                (User.firstname + ' ' + User.lastname).ilike(search_term),
                User.email.ilike(search_term),
                User.matric_no.ilike(search_term)
            )
        )
    return query.all()

def deactivate_user(user_id):
    """Deactivate a user's account."""
    user = User.query.get(user_id)
    if not user or user.is_admin:
        return None, "User not found or is an admin."
    user.is_active = False
    db.session.commit()
    return user, "User deactivated successfully."

def reactivate_user(user_id):
    """Reactivate a user's account."""
    user = User.query.get(user_id)
    if not user or user.is_admin:
        return None, "User not found or is an admin."
    user.is_active = True
    db.session.commit()
    return user, "User reactivated successfully."

def delete_user_account(user):
    """Delete a user without tripping foreign keys.

    Rows that only matter to this user (activity feed, RSVPs, forum
    memberships, pending applications, feedback, OTPs) are removed. If the user
    still owns shared content (forum threads/messages, resources, events,
    mentorships), the account is anonymised and deactivated instead, so other
    people's threads and history stay intact.

    Returns "deleted" or "anonymised".
    """
    from sqlalchemy.exc import IntegrityError
    from app.models.user_activity import UserActivity
    from app.models.event import RSVP
    from app.models.forum import ForumMember
    from app.models.feedback import Feedback
    from app.models.mentorship import MentorshipApplication, MentorApplication

    user_id = user.id
    for model, column in (
        (UserActivity, UserActivity.user_id),
        (RSVP, RSVP.user_id),
        (ForumMember, ForumMember.user_id),
        (Feedback, Feedback.user_id),
        (MentorshipApplication, MentorshipApplication.student_id),
        (MentorApplication, MentorApplication.applicant_id),
    ):
        model.query.filter(column == user_id).delete(synchronize_session=False)
    OTPCode.query.filter_by(email=user.email).delete(synchronize_session=False)

    try:
        with db.session.begin_nested():
            db.session.delete(user)
            db.session.flush()
        db.session.commit()
        return "deleted"
    except IntegrityError:
        # Savepoint rolled back; the clean-up above is still pending.
        user = db.session.get(User, user_id)
        user.email = f"deleted-{user_id}@deleted.invalid"
        user.firstname = "Deleted"
        user.lastname = "User"
        user.matric_no = None
        user.profile_picture = None
        user.departmental_fees = None
        user.bio = None
        user.is_active = False
        user.is_mentor = False
        user.hash_password(secrets.token_urlsafe(32))
        db.session.commit()
        return "anonymised"


def delete_user(user_id):
    """Delete a student account (admin action)."""
    user = get_user_by_id(user_id)
    if not user:
        return None, "User not found."

    if user.is_admin or user.is_super_admin:
        return None, "Admin accounts cannot be deleted through this endpoint."

    delete_user_account(user)
    return user, "User deleted successfully."

def get_mentor_by_mentee_id(mentee_id):
    """
    Get the mentor for a given mentee.

    Args:
        mentee_id (int): The ID of the mentee.

    Returns:
        User: The mentor's User object if found, otherwise None.
    """
    mentorship = Mentorship.query.filter_by(mentee_id=mentee_id, status='active').first()
    if mentorship:
        return mentorship.mentor
    return None

def edit_user(user_id, current_level, profile_picture, bio):
    """
    Edit a user's details.

    This function edits a user's details by updating the current level and profile picture.

    Args:
        user_id (int): The ID of the user to edit.
        current_level (str): The new current level of the user.
        profile_picture (str): The new profile picture URL of the user.
        bio (str): The bio of the user

    Returns:
        User: The updated user object.
    """
    edit_user = get_user_by_id(user_id)
    edit_user.update_details(current_level, profile_picture, bio)

    return edit_user

def initiate_password_reset(email: str):
    """
    Initiate a password reset process.

    This function initiates a password reset process by sending a password reset OTP to the user's email address.

    Args:
        email (str): The email address of the user requesting a password reset.

    Returns:
        Response: A JSON response indicating the result of the password reset process.

    """
    user = filter_by_email(email)
    if not user:
        return jsonify({'message': 'Email not found'}), 404

    try:

        otp = generate_otp()
        now = _utcnow()
        hashed_otp = generate_password_hash(otp)

        refused = _store_otp(email, hashed_otp, 'password_reset', now)
        if refused:
            return refused

                # Send password reset email
        msg = Message('Password Reset Request',
                      sender=current_app.config['MAIL_DEFAULT_SENDER'],
                      recipients=[email])

        msg.html = f'''
        <h2>Password Reset Request</h2>
        <p>You have requested to reset your password.</p>
        <p>Your password reset OTP is: <strong>{otp}</strong></p>
        <p>This OTP will expire in {int(OTP_EXPIRY_TIME.total_seconds() // 60)} minutes.</p>
        <p>If you did not request this reset, please ignore this email and ensure your account is secure.</p>
        '''

        mail.send(msg)

        return jsonify({'message': 'Password reset OTP sent successfully'}), 200
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Error generating OTP: {str(e)}")
        return jsonify({'message': 'Error generating OTP'}), 500

def reset_password(email: str, otp: str, new_password: str):
    """

    Reset a user's password.

    This function resets a user's password using a valid OTP and the new password provided.

    Args:
        email (str): The email address of the user requesting a password reset.
        otp (str): The OTP provided by the user for password reset.
        new_password (str): The new password to set for the user.

    Returns:
        Response: A JSON response indicating the result of the password reset process.

    """

    if not verify_otp(email, otp, 'password_reset'):
        return jsonify({'message': 'Invalid or expired OTP'}), 400


    try:
        user = filter_by_email(email)
        if not user:
            return jsonify({'message': 'User not found'}), 404

        # Update password
        user.hash_password(new_password)
        db.session.commit()

        return jsonify({'message': 'Password reset successful'}), 200

    except Exception as e:
        current_app.logger.error(f"Password reset failed: {str(e)}")
        return jsonify({'message': 'Password reset failed'}), 500

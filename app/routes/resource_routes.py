from app.extensions import db
from werkzeug.exceptions import HTTPException
from flask import Blueprint, request, jsonify, current_app
import os
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename
from http import HTTPStatus
from app.services import resource_service
from sqlalchemy.exc import IntegrityError
from app.decorators.admin_decorator import admin_required
from app.services.user_activity_service import create_activity

resource_bp = Blueprint('resource', __name__, url_prefix='/api/resources')

def _contributors_from_form():
    """Accept contributors as repeated form fields or one comma-separated value.

    The column is a comma-separated string, so a Python list must never reach it.
    """
    names = []
    for value in request.form.getlist('contributors'):
        names.extend(part.strip() for part in value.split(','))
    names = [n for n in names if n]
    return ', '.join(names) or None


def format_resource_response(resource):
    """Helper function to format resource data for response."""
    return {
        'id': resource.id,
        'title': resource.title,
        'author': resource.author,
        'course_title': resource.course_title,
        'level': resource.level,
        'file_url': resource.file_url,
        'file_type': resource.file_type,
        'file_size': resource.file_size,
        'contributors': resource.contributors,
        'uploaded_by': resource.uploaded_by,
        'status': resource.status,
        'is_approved': resource.status == 'approved',
        'created_at': resource.uploaded_on.isoformat()
    }

def _get_file_size(file):
    if file.content_length is not None:
        return file.content_length
    try:
        current_pos = file.stream.tell()
        file.stream.seek(0, os.SEEK_END)
        size = file.stream.tell()
        file.stream.seek(current_pos)
        return size
    except Exception:
        return None

@resource_bp.route('/', methods=['POST'])
@jwt_required()
def upload_resource():
    """Upload a new resource: a file (multipart "file") or a link ("url")."""
    required_fields = ['title', 'author', 'course_title', 'level']
    for field in required_fields:
        if not request.form.get(field):
            return jsonify({'message': f'Missing required field: {field}'}), HTTPStatus.BAD_REQUEST

    file = request.files.get('file')
    link = (request.form.get('url') or '').strip()

    if file and file.filename:
        upload_result = resource_service.upload_file(file)
        if not upload_result.success:
            return jsonify({'message': upload_result.error}), HTTPStatus.BAD_REQUEST
        file_url = upload_result.data
        filename = file.filename or ''
        file_type = filename.rsplit('.', 1)[1].lower() if '.' in filename else None
        file_size = _get_file_size(file)
    elif link:
        # The web form lets students share a link instead of uploading a file.
        if not link.lower().startswith(('http://', 'https://')) or len(link) > 500:
            return jsonify({'message': 'URL must start with http:// or https:// and be under 500 characters'}), HTTPStatus.BAD_REQUEST
        file_url, file_type, file_size = link, 'link', None
    else:
        return jsonify({'message': 'Upload a file or provide a URL'}), HTTPStatus.BAD_REQUEST

    try:

        resource_data = {
            'title': request.form['title'],
            'author': request.form['author'],
            'course_title': request.form['course_title'],
            'level': request.form['level'],
            'file_url': file_url,
            'file_type': file_type,
            'file_size': file_size,
            'contributors': _contributors_from_form(),
            'uploaded_by': get_jwt_identity()
        }
        result = resource_service.create_resource(resource_data)
        if not result.success:
            return jsonify({'message': result.error}), HTTPStatus.BAD_REQUEST

        create_activity(
            user_id=get_jwt_identity(),
            action='resource_uploaded',
            description=f"Uploaded resource: {result.data.title}"
        )

        return jsonify({
            'message': 'Resource uploaded successfully',
            'resource': format_resource_response(result.data)
        }), HTTPStatus.CREATED
    except IntegrityError:
        return jsonify({'message': 'A resource with this title already exists.'}), HTTPStatus.CONFLICT
    except Exception as e:
        return jsonify({'message': f'An unexpected error occurred: {str(e)}'}), HTTPStatus.INTERNAL_SERVER_ERROR

@resource_bp.route('/level/<string:level>', methods=['GET'])
@jwt_required()
def get_resources_by_level(level):
    """Get all approved resources for a specific level."""
    result = resource_service.get_resources_by_level(level)
    if not result.success:
        return jsonify({'message': result.error}), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify([
        format_resource_response(resource) for resource in result.data
    ]), HTTPStatus.OK

@resource_bp.route('/pending', methods=['GET'])
@jwt_required()
@admin_required
def get_pending_resources():
    """Get all resources pending approval (admin only)."""
    result = resource_service.get_pending_resources()
    if not result.success:
        return jsonify({'message': result.error}), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify([
        format_resource_response(resource) for resource in result.data
    ]), HTTPStatus.OK

@resource_bp.route('/<int:resource_id>/approve', methods=['POST'])
@jwt_required()
@admin_required
def approve_resource(resource_id):
    """Approve a resource (admin only)."""
    result = resource_service.approve_resource(resource_id)
    if not result.success:
        return jsonify({'message': result.error}), HTTPStatus.BAD_REQUEST

    return jsonify({
        'message': 'Resource approved successfully',
        'resource': format_resource_response(result.data)
    }), HTTPStatus.OK

@resource_bp.route('/<int:resource_id>', methods=['DELETE'])
@jwt_required()
@admin_required
def delete_resource(resource_id):
    """Delete a resource and its associated file (admin only)."""
    result = resource_service.delete_resource(resource_id)
    if not result.success:
        return jsonify({'message': result.error}), HTTPStatus.BAD_REQUEST

    return jsonify({
        'message': 'Resource deleted successfully'
    }), HTTPStatus.OK

@resource_bp.errorhandler(Exception)
def handle_error(e):
    """Global error handler for the blueprint."""
    # Let real HTTP errors (404, 413 file too large, 415...) keep their status.
    if isinstance(e, HTTPException):
        return jsonify({'message': e.description}), e.code
    db.session.rollback()
    current_app.logger.error(f"Resource API error: {str(e)}")
    return jsonify({
        'message': 'An unexpected error occurred',
        'error': str(e)
    }), HTTPStatus.INTERNAL_SERVER_ERROR

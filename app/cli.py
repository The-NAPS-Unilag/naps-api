"""Command line helpers for running the project.

    flask --app run create-admin            # first (super) admin, or more admins
    flask --app run create-admin --promote  # make an existing account an admin
    flask --app run create-api-key          # key for the admin dashboard

These talk to whatever database DATABASE_URI (or PROD_DATABASE_URI with
APP_ENV=production) points at, so check that before running them.
"""
import click
from flask import Flask

from app.extensions import db


def register_cli(app: Flask) -> None:
    @app.cli.command("create-admin")
    @click.option("--email", prompt=True, help="Admin email address.")
    @click.option("--firstname", default="", help="First name (asked for if missing).")
    @click.option("--lastname", default="", help="Last name (asked for if missing).")
    @click.option("--super/--no-super", "is_super", default=True, show_default=True,
                  help="Super admins can also create other admins.")
    @click.option("--promote", is_flag=True,
                  help="Turn an existing account with this email into an admin.")
    @click.password_option(help="Password (asked for twice if missing).")
    def create_admin(email, firstname, lastname, is_super, promote, password):
        """Create an admin account for the admin dashboard."""
        from app.models.user import User
        from app.services.user_service import create_admin_user, _validate_password

        email = email.strip().lower()
        existing = User.query.filter(db.func.lower(User.email) == email).first()

        if existing:
            if not promote:
                raise click.ClickException(
                    f"{email} already has an account. Add --promote to make it an admin."
                )
            ok, message = _validate_password(password)
            if not ok:
                raise click.ClickException(message)
            existing.is_admin = True
            existing.is_super_admin = existing.is_super_admin or is_super
            existing.is_confirmed = True
            existing.is_active = True
            existing.hash_password(password)
            db.session.commit()
            click.echo(f"{email} is now an admin. Log in to the admin dashboard with it.")
            return

        firstname = firstname or click.prompt("First name")
        lastname = lastname or click.prompt("Last name")
        user, message = create_admin_user(
            email=email,
            password=password,
            firstname=firstname.strip(),
            lastname=lastname.strip(),
            is_super_admin=is_super,
        )
        if not user:
            raise click.ClickException(message)
        kind = "Super admin" if is_super else "Admin"
        click.echo(f"{kind} {email} created. Log in to the admin dashboard with it.")

    @app.cli.command("create-api-key")
    def create_api_key():
        """Create an API key. Put it in the admin dashboard's VITE_API_KEY."""
        from app.models.api_key import APIKey

        key = APIKey()
        db.session.add(key)
        db.session.commit()
        click.echo(key.key)

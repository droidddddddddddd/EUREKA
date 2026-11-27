import os
from flask import current_app
def initialize(app):
    if os.getenv('ACCOUNT_SESSION_SECRET'):
        app.secret_key=os.environ['ACCOUNT_SESSION_SECRET']
        app.config.update(SESSION_COOKIE_SECURE=True,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax')
def oauth_client():
    if os.getenv("HUMAN_ACCOUNTS","false").lower()!="true":return None
    if not all(os.getenv(k) for k in ("GOOGLE_CLIENT_ID","GOOGLE_CLIENT_SECRET","GOOGLE_REDIRECT_URI","ACCOUNT_SESSION_SECRET")):return None
    from authlib.integrations.flask_client import OAuth
    app=current_app._get_current_object()
    if "eureka_google" not in app.extensions:
        if not app.secret_key:return None
        oauth=OAuth(app)
        oauth.register(name="google",client_id=os.environ["GOOGLE_CLIENT_ID"],client_secret=os.environ["GOOGLE_CLIENT_SECRET"],server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",client_kwargs={"scope":"openid email profile"})
        app.extensions["eureka_google"]=oauth
    return app.extensions["eureka_google"].create_client("google")

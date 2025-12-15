# small helper to ensure admin exists and is promoted
from app import app, db, User

with app.app_context():
    u = User.query.filter_by(username='admin').first()
    if u:
        u.is_admin = True
        db.session.commit()
        print("admin promoted/confirmed")
    else:
        ua = User(username='admin', is_admin=True)
        ua.set_password('password')
        db.session.add(ua)
        db.session.commit()
        print("admin created")
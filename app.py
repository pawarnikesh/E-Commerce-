#!/usr/bin/env python3
import os
from datetime import datetime
from io import BytesIO

from flask import (Flask, flash, redirect, render_template, request, send_file,
                   session, url_for)
from flask_login import (LoginManager, UserMixin, current_user, login_required,
                         login_user, logout_user)
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect
from werkzeug.utils import secure_filename
from sqlalchemy import or_

import pandas as pd

# forms.py must be in the same folder
from forms import (AdminProductForm, CheckoutForm, LoginForm, ProductSearchForm,
                   RegisterForm)

basedir = os.path.abspath(os.path.dirname(__file__))

# Ensure Flask uses the templates directory in this project root
app = Flask(__name__, template_folder=os.path.join(basedir, "templates"))
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'store.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join(basedir, 'static', 'uploads')
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif'}
app.config['ITEMS_PER_PAGE'] = 8

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
csrf = CSRFProtect(app)


# -----------------------
# Models
# -----------------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

    def set_password(self, pw):
        from werkzeug.security import generate_password_hash
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        from werkzeug.security import check_password_hash
        return check_password_hash(self.password_hash, pw)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, default=0)
    image_url = db.Column(db.String(300), nullable=True)
    best_seller = db.Column(db.Boolean, default=False)


class CartItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, default=1)
    product = db.relationship('Product')


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)  # allow guest orders
    customer_name = db.Column(db.String(200))
    address = db.Column(db.Text)
    total = db.Column(db.Float)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    product_id = db.Column(db.Integer)
    name = db.Column(db.String(200))
    price = db.Column(db.Float)
    quantity = db.Column(db.Integer)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# -----------------------
# Helpers
# -----------------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def save_image(file_storage):
    if not file_storage or file_storage.filename == '':
        return None
    if allowed_file(file_storage.filename):
        filename = secure_filename(file_storage.filename)
        timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S%f')
        filename = f"{timestamp}_{filename}"
        path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file_storage.save(path)
        return url_for('static', filename=f"uploads/{filename}")
    return None


# -----------------------
# Database initialization (explicit)
# -----------------------
def setup_db():
    with app.app_context():
        db.create_all()
        # Add sample data & admin user only if DB empty
        if Product.query.count() == 0:
            sample = [
                {"name": "Classic Watch", "description": "Elegant classic watch.", "price": 99.99, "stock": 10, "image_url": "https://picsum.photos/seed/watch1/300/200", "best_seller": True},
                {"name": "Sport Watch", "description": "Durable sport watch.", "price": 149.99, "stock": 8, "image_url": "https://picsum.photos/seed/watch2/300/200", "best_seller": True},
                {"name": "Smart Watch", "description": "Smart watch with features.", "price": 199.99, "stock": 5, "image_url": "https://picsum.photos/seed/watch3/300/200", "best_seller": True},
                {"name": "Vintage Watch", "description": "Vintage style watch.", "price": 129.99, "stock": 6, "image_url": "https://picsum.photos/seed/watch4/300/200", "best_seller": True},
                {"name": "Leather Strap", "description": "Premium leather strap.", "price": 29.99, "stock": 20, "image_url": "https://picsum.photos/seed/strap/300/200"},
                {"name": "Metal Strap", "description": "Stainless steel strap.", "price": 39.99, "stock": 15, "image_url": "https://picsum.photos/seed/metal/300/200"},
                {"name": "Travel Case", "description": "Protective watch case.", "price": 19.99, "stock": 25, "image_url": "https://picsum.photos/seed/case/300/200"},
                {"name": "Cleaning Kit", "description": "Watch cleaning kit.", "price": 9.99, "stock": 40, "image_url": "https://picsum.photos/seed/kit/300/200"},
                {"name": "Gift Box", "description": "Gift-ready watch box.", "price": 12.99, "stock": 30, "image_url": "https://picsum.photos/seed/box/300/200"},
            ]
            for p in sample:
                prod = Product(**p)
                db.session.add(prod)
            # create an admin user for convenience
            admin = User(username='admin', is_admin=True)
            admin.set_password('password')
            db.session.add(admin)
            db.session.commit()


# Initialize DB immediately so the app has data
setup_db()


# -----------------------
# Routes
# -----------------------
@app.route('/', methods=['GET', 'POST'])
def index():
    form = ProductSearchForm()
    banner_img = f"https://picsum.photos/1200/300?random={int(datetime.utcnow().timestamp())%1000}"
    best_sellers = Product.query.filter_by(best_seller=True).limit(4).all()
    our_products = Product.query.limit(5).all()
    return render_template('index.html', banner_img=banner_img, best_sellers=best_sellers, our_products=our_products, form=form)


@app.route('/products')
def products():
    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)
    per_page = app.config['ITEMS_PER_PAGE']
    query = Product.query
    if q:
        query = query.filter(
            or_(
                Product.name.ilike(f"%{q}%"),
                Product.description.ilike(f"%{q}%")
            )
        )
    pagination = query.order_by(Product.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    prods = pagination.items
    return render_template('products.html', products=prods, pagination=pagination, q=q)


@app.route('/product/<int:product_id>')
def product_page(product_id):
    prod = Product.query.get_or_404(product_id)
    return render_template('product.html', product=prod)


@app.route('/add_to_cart/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    # CSRF token is validated automatically by CSRFProtect
    try:
        qty = int(request.form.get('quantity', 1))
    except ValueError:
        qty = 1
    product = Product.query.get_or_404(product_id)
    if product.stock < qty:
        flash('Not enough stock available', 'danger')
        return redirect(url_for('product_page', product_id=product_id))

    buy_now = bool(request.form.get('buy_now'))

    if current_user.is_authenticated:
        cart_item = CartItem.query.filter_by(user_id=current_user.id, product_id=product_id).first()
        if cart_item:
            cart_item.quantity += qty
            flash(f'Updated quantity for {product.name} to {cart_item.quantity}', 'success')
        else:
            cart_item = CartItem(user_id=current_user.id, product_id=product_id, quantity=qty)
            db.session.add(cart_item)
            flash(f'Added {product.name} to your cart', 'success')
        db.session.commit()
    else:
        cart = session.get('cart', {})
        old_qty = cart.get(str(product_id), 0)
        cart[str(product_id)] = old_qty + qty
        session['cart'] = cart
        session.modified = True
        if old_qty:
            flash(f'Updated quantity for {product.name} to {cart[str(product_id)]}', 'success')
        else:
            flash(f'Added {product.name} to your cart', 'success')

    if buy_now:
        return redirect(url_for('checkout'))
    return redirect(url_for('cart'))


@app.route('/cart')
def cart():
    if current_user.is_authenticated:
        items = CartItem.query.filter_by(user_id=current_user.id).all()
        items_list = [{
            'id': item.id,
            'product': item.product,
            'quantity': item.quantity,
            'subtotal': item.product.price * item.quantity
        } for item in items]
    else:
        cart = session.get('cart', {})
        items_list = []
        if cart:
            prod_ids = [int(pid) for pid in cart.keys()]
            prods = Product.query.filter(Product.id.in_(prod_ids)).all()
            prod_map = {p.id: p for p in prods}
            for pid_str, qty in cart.items():
                pid = int(pid_str)
                p = prod_map.get(pid)
                if p:
                    items_list.append({
                        'id': pid,
                        'product': p,
                        'quantity': qty,
                        'subtotal': p.price * qty
                    })
    total = sum(i['subtotal'] for i in items_list)
    return render_template('cart.html', items=items_list, total=total)


@app.route('/update_cart', methods=['POST'])
def update_cart():
    # Logged-in users: quantity_<cart_item_id>
    if current_user.is_authenticated:
        for key, value in request.form.items():
            if key.startswith('quantity_'):
                try:
                    cid = int(key.split('_', 1)[1])
                    qty = int(value)
                except Exception:
                    continue
                cart_item = CartItem.query.get(cid)
                if cart_item and cart_item.user_id == current_user.id:
                    if qty <= 0:
                        db.session.delete(cart_item)
                    else:
                        if cart_item.product.stock < qty:
                            flash(f"Not enough stock for {cart_item.product.name}", 'danger')
                        else:
                            cart_item.quantity = qty
        db.session.commit()
    else:
        cart = session.get('cart', {})
        changed = False
        for key, value in request.form.items():
            if key.startswith('quantity_'):
                try:
                    pid = key.split('_', 1)[1]
                    qty = int(value)
                except Exception:
                    continue
                if qty <= 0:
                    if pid in cart:
                        del cart[pid]
                        changed = True
                else:
                    prod = Product.query.get(int(pid))
                    if prod and prod.stock < qty:
                        flash(f"Not enough stock for {prod.name}", 'danger')
                    else:
                        cart[pid] = qty
                        changed = True
        if changed:
            session['cart'] = cart
            session.modified = True
    return redirect(url_for('cart'))


@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if current_user.is_authenticated:
        items = CartItem.query.filter_by(user_id=current_user.id).all()
        items_list = [{'product': item.product, 'quantity': item.quantity} for item in items]
    else:
        cart = session.get('cart', {})
        prod_ids = [int(pid) for pid in cart.keys()]
        prods = Product.query.filter(Product.id.in_(prod_ids)).all() if prod_ids else []
        prod_map = {p.id: p for p in prods}
        items_list = []
        for pid_str, qty in cart.items():
            p = prod_map.get(int(pid_str))
            if p:
                items_list.append({'product': p, 'quantity': qty})

    if not items_list:
        flash('Your cart is empty', 'info')
        return redirect(url_for('products'))

    total = sum(i['product'].price * i['quantity'] for i in items_list)
    form = CheckoutForm()
    if form.validate_on_submit():
        name = form.name.data
        address = form.address.data
        order = Order(user_id=current_user.id if current_user.is_authenticated else None,
                      customer_name=name, address=address, total=total)
        db.session.add(order)
        db.session.flush()
        for it in items_list:
            p = it['product']
            qty = int(it['quantity'])
            if p.stock < qty:
                flash(f"Not enough stock for {p.name}", 'danger')
                db.session.rollback()
                return redirect(url_for('cart'))
            oi = OrderItem(order_id=order.id, product_id=p.id, name=p.name, price=p.price, quantity=qty)
            db.session.add(oi)
            p.stock -= qty
        if current_user.is_authenticated:
            for it in CartItem.query.filter_by(user_id=current_user.id).all():
                db.session.delete(it)
        else:
            session.pop('cart', None)
        db.session.commit()
        flash('Order placed successfully', 'success')
        return redirect(url_for('thank_you', order_id=order.id))
    return render_template('checkout.html', items=items_list, total=total, form=form)


@app.route('/thank_you/<int:order_id>')
def thank_you(order_id):
    order = Order.query.get_or_404(order_id)
    return render_template('thankyou.html', order=order)


# -----------------------
# Auth Routes
# -----------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'danger')
            return redirect(url_for('register'))
        u = User(username=username)
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        flash('Registered. Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)


@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data
        u = User.query.filter_by(username=username).first()
        if u and u.check_password(password):
            login_user(u)
            flash('Logged in', 'success')
            return redirect(url_for('index'))
        flash('Invalid credentials', 'danger')
    return render_template('login.html', form=form)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out', 'info')
    return redirect(url_for('index'))


# -----------------------
# Admin routes
# -----------------------
def admin_required(func):
    from functools import wraps
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('Admin required', 'danger')
            return redirect(url_for('login'))
        return func(*args, **kwargs)
    return wrapper


@app.route('/admin')
@admin_required
def admin_index():
    products = Product.query.all()
    total_orders = Order.query.count()
    total_revenue = db.session.query(db.func.sum(Order.total)).scalar() or 0
    return render_template('admin/index.html', products=products, total_orders=total_orders, total_revenue=total_revenue)


@app.route('/admin/product/new', methods=['GET', 'POST'])
@admin_required
def admin_new_product():
    form = AdminProductForm()
    if form.validate_on_submit():
        img_url = None
        if form.image.data:
            img_url = save_image(form.image.data)
        elif form.image_url.data:
            img_url = form.image_url.data.strip()
        else:
            img_url = f"https://picsum.photos/seed/{form.name.data}/300/200"
        p = Product(name=form.name.data, price=float(form.price.data), stock=int(form.stock.data),
                    description=form.description.data, image_url=img_url, best_seller=bool(form.best_seller.data))
        db.session.add(p)
        db.session.commit()
        flash('Product added', 'success')
        return redirect(url_for('admin_index'))
    return render_template('admin/new_product.html', form=form)


@app.route('/admin/product/<int:pid>/edit', methods=['GET', 'POST'])
@admin_required
def admin_edit_product(pid):
    p = Product.query.get_or_404(pid)
    form = AdminProductForm(obj=p)
    if form.validate_on_submit():
        if form.image.data:
            img = save_image(form.image.data)
            if img:
                p.image_url = img
        elif form.image_url.data:
            p.image_url = form.image_url.data.strip()
        p.name = form.name.data
        p.price = float(form.price.data)
        p.stock = int(form.stock.data)
        p.description = form.description.data
        p.best_seller = bool(form.best_seller.data)
        db.session.commit()
        flash('Product updated', 'success')
        return redirect(url_for('admin_index'))
    # ensure checkbox shows correct state
    form.best_seller.data = p.best_seller
    return render_template('admin/edit_product.html', form=form, product=p)


@app.route('/admin/export')
@admin_required
def admin_export():
    products = Product.query.all()
    data = [{
        'id': p.id, 'name': p.name, 'description': p.description, 'price': p.price, 'stock': p.stock, 'image_url': p.image_url, 'best_seller': p.best_seller
    } for p in products]
    df = pd.DataFrame(data)
    buf = BytesIO()
    df.to_excel(buf, index=False, engine='openpyxl')
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="products.xlsx", mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.route('/admin/export_orders')
@admin_required
def admin_export_orders():
    orders = Order.query.all()
    data = []
    for o in orders:
        items = OrderItem.query.filter_by(order_id=o.id).all()
        item_summary = "; ".join([f"{i.name} x{i.quantity}" for i in items])
        data.append({
            'order_id': o.id,
            'user_id': o.user_id,
            'customer_name': o.customer_name,
            'address': o.address,
            'total': o.total,
            'created_at': o.created_at,
            'items': item_summary
        })
    df = pd.DataFrame(data)
    buf = BytesIO()
    df.to_excel(buf, index=False, engine='openpyxl')
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="orders.xlsx", mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/search')
def search_redirect():
    q = request.args.get('q', '')
    return redirect(url_for('products', q=q))


# -----------------------
# Run
# -----------------------
if __name__ == '__main__':
    # For internal network demo, bind to 0.0.0.0
    app.run(debug=True, host='0.0.0.0', port=int(os.environ.get('PORT', 5001)))

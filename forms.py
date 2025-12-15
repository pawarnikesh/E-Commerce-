from flask_wtf import FlaskForm
from wtforms import (BooleanField, DecimalField, FileField, IntegerField,
                     PasswordField, StringField, SubmitField, TextAreaField)
from wtforms.validators import (InputRequired, Length, NumberRange, Optional,
                                ValidationError)

ALLOWED_EXT = {'png', 'jpg', 'jpeg', 'gif'}


def file_extension_check(form, field):
    if field.data:
        filename = getattr(field.data, 'filename', '')
        if filename:
            ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
            if ext not in ALLOWED_EXT:
                raise ValidationError('Invalid file extension')


class RegisterForm(FlaskForm):
    username = StringField('Username', validators=[InputRequired(), Length(min=3, max=80)])
    password = PasswordField('Password', validators=[InputRequired(), Length(min=4)])
    submit = SubmitField('Register')


class LoginForm(FlaskForm):
    username = StringField('Username', validators=[InputRequired()])
    password = PasswordField('Password', validators=[InputRequired()])
    submit = SubmitField('Login')


class ProductSearchForm(FlaskForm):
    q = StringField('Search', validators=[Optional(), Length(max=120)])
    submit = SubmitField('Search')


class AdminProductForm(FlaskForm):
    name = StringField('Name', validators=[InputRequired(), Length(max=120)])
    price = DecimalField('Price', validators=[InputRequired(), NumberRange(min=0)], places=2)
    stock = IntegerField('Stock', validators=[InputRequired(), NumberRange(min=0)])
    image = FileField('Upload Image', validators=[Optional(), file_extension_check])
    image_url = StringField('Or Image URL', validators=[Optional(), Length(max=300)])
    best_seller = BooleanField('Best Seller')
    description = TextAreaField('Description', validators=[Optional(), Length(max=2000)])
    submit = SubmitField('Save')


class CheckoutForm(FlaskForm):
    name = StringField('Full name', validators=[InputRequired(), Length(min=2, max=200)])
    address = TextAreaField('Address', validators=[InputRequired(), Length(min=5, max=2000)])
    submit = SubmitField('Place Order')

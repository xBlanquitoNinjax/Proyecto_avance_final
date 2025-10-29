from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import current_user
from shared.models import db, User, Device
from shared.forms import RegistrationForm

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        # ✅ CAMBIAR 'index' por 'user.dashboard' para usuarios
        if current_user.role == 'user':
            return redirect(url_for('user.dashboard'))
        else:
            return redirect(url_for('admin.dashboard'))
    
    form = RegistrationForm()
    
    available_devices = Device.query.filter_by(is_used=False).all()
    form.device_code.choices = [(d.device_code, d.device_code) for d in available_devices]
    
    if not available_devices:
        flash('No hay dispositivos disponibles en este momento', 'warning')
    
    if form.validate_on_submit():
        if form.password.data != form.confirm_password.data:
            flash('Las contraseñas no coinciden', 'danger')
            return render_template('auth/register.html', form=form)
        
        if User.query.filter_by(username=form.username.data).first():
            flash('El nombre de usuario ya existe', 'danger')
            return render_template('auth/register.html', form=form)
        
        if User.query.filter_by(email=form.email.data).first():
            flash('El email ya está registrado', 'danger')
            return render_template('auth/register.html', form=form)
        
        device = Device.query.filter_by(device_code=form.device_code.data, is_used=False).first()
        if not device:
            flash('Dispositivo no disponible', 'danger')
            return render_template('auth/register.html', form=form)
        
        user = User(
            username=form.username.data,
            email=form.email.data,
            device_code=form.device_code.data,
            role='user'
        )
        user.set_password(form.password.data)
        
        device.is_used = True
        
        db.session.add(user)
        db.session.commit()
        
        flash('¡Cuenta creada exitosamente! Por favor inicia sesión.', 'success')
        # ✅ CAMBIAR 'user_login' por 'user_login' (ya está correcto)
        return redirect(url_for('user_login'))
    
    return render_template('auth/register.html', form=form)
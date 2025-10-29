from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from shared.models import db, User, Device, SensorData
from shared.forms import CreateAdminForm
from datetime import datetime, timedelta

admin_bp = Blueprint('admin', __name__)

@admin_bp.before_request
def restrict_to_admin():
    if not current_user.is_authenticated or current_user.role != 'admin':
        flash('Acceso denegado. Se requiere rol de administrador.', 'danger')
        # ✅ CAMBIAR 'auth.login' por 'admin_login'
        return redirect(url_for('admin_login'))

# ✅ RUTA DASHBOARD (FALTABA)
@admin_bp.route('/dashboard')
@login_required
def dashboard():
    stats = {
        'total_users': User.query.filter_by(role='user', is_active=True).count(),
        'total_devices': Device.query.count(),
        'used_devices': Device.query.filter_by(is_used=True).count(),
        'available_devices': Device.query.filter_by(is_used=False).count(),
        'total_alerts': SensorData.query.filter_by(is_alert=True).count()
    }
    
    recent_users = User.query.filter_by(role='user').order_by(User.created_at.desc()).limit(5).all()
    
    return render_template('admin/dashboard.html', stats=stats, recent_users=recent_users)

# ✅ RUTA USUARIOS (FALTABA)
@admin_bp.route('/users')
@login_required
def users():
    users_list = User.query.filter_by(role='user').order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=users_list)

# ✅ RUTA ELIMINAR USUARIO (FALTABA)
@admin_bp.route('/user/delete/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    
    if user.role == 'admin':
        flash('No se puede eliminar un administrador', 'danger')
        return redirect(url_for('admin.users'))
    
    if user.device_code:
        device = Device.query.filter_by(device_code=user.device_code).first()
        if device:
            device.is_used = False
    
    SensorData.query.filter_by(user_id=user_id).delete()
    
    db.session.delete(user)
    db.session.commit()
    
    flash('Usuario eliminado correctamente', 'success')
    return redirect(url_for('admin.users'))

# ✅ RUTA DISPOSITIVOS (FALTABA)
@admin_bp.route('/devices')
@login_required
def devices():
    devices_list = Device.query.order_by(Device.created_at).all()
    return render_template('admin/devices.html', devices=devices_list)

# ✅ RUTA CREAR ADMIN (FALTABA)
@admin_bp.route('/create-admin', methods=['GET', 'POST'])
@login_required
def create_admin():
    form = CreateAdminForm()
    
    if form.validate_on_submit():
        if User.query.filter_by(username=form.username.data).first():
            flash('El nombre de usuario ya existe', 'danger')
            return render_template('admin/create_admin.html', form=form)
        
        if User.query.filter_by(email=form.email.data).first():
            flash('El email ya está registrado', 'danger')
            return render_template('admin/create_admin.html', form=form)
        
        admin = User(
            username=form.username.data,
            email=form.email.data,
            role='admin'
        )
        admin.set_password(form.password.data)
        
        db.session.add(admin)
        db.session.commit()
        
        flash('Administrador creado exitosamente', 'success')
        return redirect(url_for('admin.dashboard'))
    
    return render_template('admin/create_admin.html', form=form)

# ✅ RUTA API STATS (FALTABA)
@admin_bp.route('/api/stats')
@login_required
def api_stats():
    stats = {
        'total_users': User.query.filter_by(role='user', is_active=True).count(),
        'used_devices': Device.query.filter_by(is_used=True).count(),
        'available_devices': Device.query.filter_by(is_used=False).count(),
        'active_alerts': SensorData.query.filter_by(is_alert=True).count()
    }
    return jsonify(stats)

# ✅ NUEVA RUTA: Reportes de Usuarios para Admin (YA LA TENÍAS)
@admin_bp.route('/user-reports')
@login_required
def user_reports():
    users = User.query.filter_by(role='user', is_active=True).all()
    
    user_reports = []
    for user in users:
        # Datos de los últimos 7 días
        week_ago = datetime.utcnow() - timedelta(days=7)
        user_data = SensorData.query.filter(
            SensorData.user_id == user.id,
            SensorData.timestamp >= week_ago
        ).all()
        
        total_readings = len(user_data)
        alert_readings = len([d for d in user_data if d.is_alert])
        avg_bpm = sum([d.bpm for d in user_data]) / total_readings if total_readings > 0 else 0
        
        # Evaluación de estado
        if total_readings == 0:
            status = "Sin datos"
            status_class = "secondary"
        elif alert_readings / total_readings < 0.1:
            status = "Excelente"
            status_class = "success"
        elif alert_readings / total_readings < 0.3:
            status = "Estable"
            status_class = "warning"
        else:
            status = "Necesita atención"
            status_class = "danger"
        
        user_reports.append({
            'user': user,
            'total_readings': total_readings,
            'alert_readings': alert_readings,
            'avg_bpm': round(avg_bpm, 1),
            'status': status,
            'status_class': status_class,
            'last_reading': user_data[0].timestamp if user_data else None
        })
    
    return render_template('admin/user_reports.html', user_reports=user_reports)

# ✅ NUEVA RUTA: Reporte Detallado de un Usuario (YA LA TENÍAS)
@admin_bp.route('/user-report/<int:user_id>')
@login_required
def user_detailed_report(user_id):
    user = User.query.get_or_404(user_id)
    
    if user.role == 'admin':
        flash('No se puede ver reporte de administrador', 'danger')
        return redirect(url_for('admin.user_reports'))
    
    # Datos de los últimos 30 días
    month_ago = datetime.utcnow() - timedelta(days=30)
    user_data = SensorData.query.filter(
        SensorData.user_id == user.id,
        SensorData.timestamp >= month_ago
    ).order_by(SensorData.timestamp.desc()).all()
    
    # Estadísticas completas
    total_readings = len(user_data)
    alert_readings = len([d for d in user_data if d.is_alert])
    avg_bpm = sum([d.bpm for d in user_data]) / total_readings if total_readings > 0 else 0
    
    # Datos para gráfica semanal
    weekly_data = []
    for i in range(4):  # Últimas 4 semanas
        week_start = datetime.utcnow() - timedelta(weeks=(4-i))
        week_end = week_start + timedelta(weeks=1)
        
        week_readings = SensorData.query.filter(
            SensorData.user_id == user.id,
            SensorData.timestamp >= week_start,
            SensorData.timestamp < week_end
        ).all()
        
        week_bpms = [d.bpm for d in week_readings]
        week_avg_bpm = sum(week_bpms) / len(week_bpms) if week_bpms else 0
        week_alerts = len([d for d in week_readings if d.is_alert])
        
        weekly_data.append({
            'week': f"Sem {i+1}",
            'avg_bpm': round(week_avg_bpm, 1),
            'alerts': week_alerts,
            'readings': len(week_readings)
        })
    
    return render_template('admin/user_detailed_report.html',
                         user=user,
                         user_data=user_data,
                         total_readings=total_readings,
                         alert_readings=alert_readings,
                         avg_bpm=avg_bpm,
                         weekly_data=weekly_data,
                         month_ago=month_ago)
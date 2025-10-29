from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user, logout_user
from shared.models import db, User, Device, SensorData
from shared.forms import MedicalDataForm, ProfileForm
from device_simulator import generate_sensor_data, check_alert_condition
from datetime import datetime, timedelta

user_bp = Blueprint('user', __name__)

@user_bp.before_request
def restrict_to_user():
    if not current_user.is_authenticated or current_user.role != 'user':
        flash('Acceso denegado', 'danger')
        # ✅ CAMBIAR 'auth.login' por 'user_login'
        return redirect(url_for('user_login'))

# ✅ RUTA DASHBOARD (FALTABA)
@user_bp.route('/dashboard')
@login_required
def dashboard():
    recent_data = SensorData.query.filter_by(user_id=current_user.id)\
        .order_by(SensorData.timestamp.desc()).limit(10).all()
    
    total_readings = SensorData.query.filter_by(user_id=current_user.id).count()
    alert_count = SensorData.query.filter_by(user_id=current_user.id, is_alert=True).count()
    
    return render_template('user/dashboard.html', 
                         recent_data=recent_data,
                         total_readings=total_readings,
                         alert_count=alert_count)

# ✅ RUTA PERFIL (FALTABA)
@user_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    form = ProfileForm(obj=current_user)
    
    if form.validate_on_submit():
        existing_user = User.query.filter(
            User.email == form.email.data, 
            User.id != current_user.id
        ).first()
        
        if existing_user:
            flash('El email ya está en uso por otro usuario', 'danger')
            return render_template('user/profile.html', form=form)
        
        current_user.username = form.username.data
        current_user.email = form.email.data
        
        if form.password.data:
            current_user.set_password(form.password.data)
        
        db.session.commit()
        flash('Perfil actualizado correctamente', 'success')
        return redirect(url_for('user.dashboard'))
    
    return render_template('user/profile.html', form=form)

# ✅ RUTA DATOS MÉDICOS (FALTABA)
@user_bp.route('/medical-data', methods=['GET', 'POST'])
@login_required
def medical_data():
    form = MedicalDataForm(obj=current_user)
    
    heart_conditions = [
        ('', 'Sin condición específica'),
        ('arritmia', 'Arritmia Cardíaca'),
        ('taquicardia', 'Taquicardia'),
        ('bradicardia', 'Bradicardia'),
        ('hipertension', 'Hipertensión'),
        ('cardiopatia', 'Cardiopatía Isquémica')
    ]
    form.heart_condition.choices = heart_conditions
    
    if form.validate_on_submit():
        current_user.weight = form.weight.data
        current_user.height = form.height.data
        current_user.age = form.age.data
        current_user.heart_condition = form.heart_condition.data
        
        current_user.calculate_safe_limits()
        
        db.session.commit()
        flash('Datos médicos guardados correctamente', 'success')
        return redirect(url_for('user.monitoring'))
    
    return render_template('user/medical_data.html', form=form)

# ✅ RUTA MONITOREO (FALTABA)
@user_bp.route('/monitoring')
@login_required
def monitoring():
    if not current_user.age or not current_user.weight:
        flash('Complete sus datos médicos primero para activar el monitoreo', 'warning')
        return redirect(url_for('user.medical_data'))
    
    return render_template('user/monitoring.html')

# ✅ RUTA API SENSOR DATA (FALTABA)
@user_bp.route('/api/sensor-data')
@login_required
def api_sensor_data():
    bpm, is_alert = generate_sensor_data(current_user)
    
    sensor_data = SensorData(
        user_id=current_user.id,
        bpm=bpm,
        is_alert=is_alert
    )
    db.session.add(sensor_data)
    db.session.commit()
    
    time_ago = datetime.utcnow() - timedelta(minutes=10)
    historical_data = SensorData.query.filter(
        SensorData.user_id == current_user.id,
        SensorData.timestamp >= time_ago
    ).order_by(SensorData.timestamp.asc()).all()
    
    chart_data = {
        'labels': [data.timestamp.strftime('%H:%M:%S') for data in historical_data],
        'bpm': [data.bpm for data in historical_data],
        'alerts': [data.bpm if data.is_alert else None for data in historical_data]
    }
    
    return jsonify({
        'current_bpm': bpm,
        'is_alert': is_alert,
        'max_safe': current_user.max_safe_bpm,
        'min_safe': current_user.min_safe_bpm,
        'chart_data': chart_data,
        'message': check_alert_condition(bpm, current_user) if is_alert else None
    })

# ✅ RUTA ELIMINAR CUENTA (FALTABA)
@user_bp.route('/delete-account', methods=['GET', 'POST'])
@login_required
def delete_account():
    if request.method == 'POST':
        confirm_username = request.form.get('confirm_username')
        if confirm_username != current_user.username:
            flash('El nombre de usuario no coincide', 'danger')
            return render_template('user/delete_account.html')
        
        if current_user.device_code:
            device = Device.query.filter_by(device_code=current_user.device_code).first()
            if device:
                device.is_used = False
        
        SensorData.query.filter_by(user_id=current_user.id).delete()
        
        user_id = current_user.id
        db.session.delete(current_user)
        db.session.commit()
        
        logout_user()
        flash('Tu cuenta ha sido eliminada correctamente. El dispositivo está disponible para nuevo uso.', 'info')
        return redirect(url_for('user_login'))
    
    return render_template('user/delete_account.html')

# ✅ NUEVA RUTA: Reporte de Salud del Usuario (YA LA TENÍAS)
@user_bp.route('/health-report')
@login_required
def health_report():
    # Obtener datos de los últimos 7 días
    week_ago = datetime.utcnow() - timedelta(days=7)
    recent_data = SensorData.query.filter(
        SensorData.user_id == current_user.id,
        SensorData.timestamp >= week_ago
    ).order_by(SensorData.timestamp.desc()).all()
    
    # Estadísticas
    total_readings = len(recent_data)
    alert_readings = len([d for d in recent_data if d.is_alert])
    normal_readings = total_readings - alert_readings
    
    # Calcular porcentajes
    alert_percentage = (alert_readings / total_readings * 100) if total_readings > 0 else 0
    normal_percentage = (normal_readings / total_readings * 100) if total_readings > 0 else 0
    
    # Análisis de tendencia
    avg_bpm = sum([d.bpm for d in recent_data]) / total_readings if total_readings > 0 else 0
    
    # Generar mensaje personalizado
    health_message, health_tips = generate_health_analysis(
        recent_data, 
        current_user, 
        alert_percentage, 
        avg_bpm
    )
    
    return render_template('user/health_report.html',
                         recent_data=recent_data,
                         total_readings=total_readings,
                         alert_readings=alert_readings,
                         normal_readings=normal_readings,
                         alert_percentage=alert_percentage,
                         normal_percentage=normal_percentage,
                         avg_bpm=avg_bpm,
                         health_message=health_message,
                         health_tips=health_tips,
                         week_ago=week_ago)

# ✅ Función para generar análisis de salud (YA LA TENÍAS)
def generate_health_analysis(data, user, alert_percentage, avg_bpm):
    """Genera mensajes y consejos personalizados según el estado de salud"""
    
    messages = []
    tips = []
    
    # Análisis general
    if alert_percentage < 10:
        messages.append("🎉 ¡Excelente! Tu ritmo cardíaco se mantiene muy estable.")
        tips.append("Continúa con tus buenos hábitos de salud.")
    elif alert_percentage < 30:
        messages.append("👍 Buen trabajo, tu ritmo cardíaco es mayormente estable.")
        tips.append("Mantén un estilo de vida saludable y monitorea regularmente.")
    else:
        messages.append("⚠️ Se han detectado varias anomalías. Es importante prestar atención.")
        tips.append("Considera consultar con un especialista para una evaluación completa.")
    
    # Análisis por condición cardíaca específica
    if user.heart_condition:
        if user.heart_condition == 'taquicardia':
            if avg_bpm > 100:
                messages.append("🔴 Se detectan valores consistentemente altos. Recomendamos:")
                tips.extend([
                    "Evita el consumo de cafeína y estimulantes",
                    "Practica técnicas de relajación y respiración",
                    "Mantén una hidratación adecuada"
                ])
            else:
                messages.append("💚 Buen control de la taquicardia")
                tips.append("Sigue las recomendaciones de tu cardiólogo")
                
        elif user.heart_condition == 'bradicardia':
            if avg_bpm < 50:
                messages.append("🔵 Se detectan valores consistentemente bajos. Recomendamos:")
                tips.extend([
                    "Realiza actividad física moderada regularmente",
                    "Mantén una alimentación balanceada",
                    "Consulta sobre posibles ajustes medicamentosos"
                ])
            else:
                messages.append("💚 Buen control de la bradicardia")
                tips.append("Continúa con tu seguimiento médico regular")
                
        elif user.heart_condition == 'arritmia':
            # Calcular variabilidad (simplificado)
            bpms = [d.bpm for d in data]
            variability = max(bpms) - min(bpms) if bpms else 0
            
            if variability > 50:
                messages.append("🔄 Alta variabilidad detectada. Recomendamos:")
                tips.extend([
                    "Evita situaciones de estrés intenso",
                    "Mantén un horario regular de sueño",
                    "Registra los episodios para compartir con tu médico"
                ])
            else:
                messages.append("💚 Buena estabilidad del ritmo cardíaco")
                tips.append("Sigue tomando tus medicamentos según indicación")
                
        elif user.heart_condition == 'hipertension':
            messages.append("🩺 Para tu condición de hipertensión:")
            tips.extend([
                "Controla tu consumo de sal",
                "Realiza ejercicio aeróbico regular",
                "Mide tu presión arterial regularmente"
            ])
    
    # Consejos generales basados en el promedio
    if avg_bpm > 90:
        tips.append("💡 Considera incorporar meditación o yoga para reducir el estrés")
    elif avg_bpm < 55:
        tips.append("💡 La actividad física moderada puede ayudar a aumentar tu ritmo cardíaco en reposo")
    
    return messages, tips

# ✅ NUEVA RUTA: Reporte Semanal (API para gráficas) (YA LA TENÍAS)
@user_bp.route('/api/weekly-report')
@login_required
def api_weekly_report():
    # Datos de los últimos 7 días
    week_ago = datetime.utcnow() - timedelta(days=7)
    daily_data = []
    
    for i in range(7):
        day_start = week_ago + timedelta(days=i)
        day_end = day_start + timedelta(days=1)
        
        day_readings = SensorData.query.filter(
            SensorData.user_id == current_user.id,
            SensorData.timestamp >= day_start,
            SensorData.timestamp < day_end
        ).all()
        
        day_bpms = [d.bpm for d in day_readings]
        avg_bpm = sum(day_bpms) / len(day_bpms) if day_bpms else 0
        alerts = len([d for d in day_readings if d.is_alert])
        
        daily_data.append({
            'date': day_start.strftime('%d/%m'),
            'avg_bpm': round(avg_bpm, 1),
            'alerts': alerts,
            'readings': len(day_readings)
        })
    
    return jsonify(daily_data)
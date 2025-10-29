from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'Unaclavesercreta'

def init_database():
    conn = sqlite3.connect('reservas.db')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS usuarios(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            rol TEXT DEFAULT 'cliente',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS servicios(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            descripcion TEXT,
            precio DECIMAL(10,2) NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS reservas(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            id_usuario INTEGER NOT NULL,
            id_servicio INTEGER NOT NULL,
            fecha DATE NOT NULL,
            hora TIME NOT NULL,
            estado TEXT DEFAULT 'confirmada',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (id_usuario) REFERENCES usuarios (id),
            FOREIGN KEY (id_servicio) REFERENCES servicios (id)
        )
    ''')
    
    # Insertar servicios de ejemplo si no existen
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM servicios')
    if cursor.fetchone()[0] == 0:
        servicios_ejemplo = [
            ('Cancha de Fútbol', 'Cancha profesional de fútbol 11', 150.00),
            ('Cancha de Tenis', 'Cancha de tenis con iluminación', 80.00),
            ('Sala de Conferencias', 'Sala para 50 personas', 200.00),
            ('Consultorio Médico', 'Consulta general', 100.00),
            ('Masaje Relajante', 'Sesión de 60 minutos', 120.00)
        ]
        conn.executemany('INSERT INTO servicios (nombre, descripcion, precio) VALUES (?, ?, ?)', servicios_ejemplo)
    
    conn.commit()
    conn.close()

init_database()

@app.route('/')
def index():
    conn = sqlite3.connect('reservas.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Obtener reservas para hoy
    hoy = datetime.now().strftime('%Y-%m-%d')
    cursor.execute('''
        SELECT reservas.*, usuarios.nombre as usuario_nombre, servicios.nombre as servicio_nombre 
        FROM reservas 
        JOIN usuarios ON reservas.id_usuario = usuarios.id 
        JOIN servicios ON reservas.id_servicio = servicios.id 
        WHERE reservas.fecha = ?
        ORDER BY reservas.hora
    ''', (hoy,))
    reservas_hoy = cursor.fetchall()
    
    # Obtener todos los servicios
    cursor.execute('SELECT * FROM servicios')
    servicios = cursor.fetchall()
    
    conn.close()
    
    return render_template('index.html', reservas_hoy=reservas_hoy, servicios=servicios)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nombre = request.form['nombre']
        email = request.form['email']
        
        conn = sqlite3.connect('reservas.db')
        cursor = conn.cursor()
        
        # Verificar si el usuario ya existe
        cursor.execute('SELECT id FROM usuarios WHERE email = ?', (email,))
        existing_user = cursor.fetchone()
        
        if existing_user:
            flash('El email ya está registrado', 'error')
            conn.close()
            return render_template('register.html')
        
        # Crear nuevo usuario
        cursor.execute('INSERT INTO usuarios (nombre, email) VALUES (?, ?)', 
                      (nombre, email))
        conn.commit()
        conn.close()
        
        flash('Registro exitoso. Ahora puedes hacer reservas.', 'success')
        return redirect(url_for('reservas'))
    
    return render_template('register.html')

@app.route('/reservas')
def reservas():
    conn = sqlite3.connect('reservas.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Obtener todos los servicios
    cursor.execute('SELECT * FROM servicios')
    servicios = cursor.fetchall()
    
    conn.close()
    
    return render_template('reservas.html', servicios=servicios)

@app.route('/crear_reserva', methods=['POST'])
def crear_reserva():
    if request.method == 'POST':
        nombre = request.form['nombre']
        email = request.form['email']
        servicio_id = request.form['servicio_id']
        fecha = request.form['fecha']
        hora = request.form['hora']
        
        conn = sqlite3.connect('reservas.db')
        cursor = conn.cursor()
        
        # Verificar si el usuario existe, si no crearlo
        cursor.execute('SELECT id FROM usuarios WHERE email = ?', (email,))
        usuario = cursor.fetchone()
        
        if not usuario:
            # Crear nuevo usuario
            cursor.execute('INSERT INTO usuarios (nombre, email) VALUES (?, ?)', 
                          (nombre, email))
            usuario_id = cursor.lastrowid
        else:
            usuario_id = usuario[0]
        
        # Verificar si ya existe una reserva para esa fecha y hora
        cursor.execute('''
            SELECT id FROM reservas 
            WHERE id_servicio = ? AND fecha = ? AND hora = ?
        ''', (servicio_id, fecha, hora))
        
        reserva_existente = cursor.fetchone()
        
        if reserva_existente:
            flash('Ya existe una reserva para ese horario. Por favor elige otro.', 'error')
            conn.close()
            return redirect(url_for('reservas'))
        
        # Crear la reserva
        cursor.execute('''
            INSERT INTO reservas (id_usuario, id_servicio, fecha, hora) 
            VALUES (?, ?, ?, ?)
        ''', (usuario_id, servicio_id, fecha, hora))
        
        conn.commit()
        
        # Obtener información de la reserva para el mensaje
        cursor.execute('''
            SELECT servicios.nombre, servicios.precio 
            FROM servicios WHERE id = ?
        ''', (servicio_id,))
        servicio_info = cursor.fetchone()
        
        conn.close()
        
        flash(f'Reserva creada exitosamente para {servicio_info[0]} el {fecha} a las {hora}. Precio: ${servicio_info[1]}', 'success')
        return redirect(url_for('mis_reservas', email=email))

@app.route('/mis_reservas')
def mis_reservas():
    email = request.args.get('email')
    
    if not email:
        return render_template('mis_reservas.html', reservas=[])
    
    conn = sqlite3.connect('reservas.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Obtener reservas del usuario
    cursor.execute('''
        SELECT reservas.*, servicios.nombre as servicio_nombre, servicios.precio
        FROM reservas 
        JOIN usuarios ON reservas.id_usuario = usuarios.id 
        JOIN servicios ON reservas.id_servicio = servicios.id 
        WHERE usuarios.email = ?
        ORDER BY reservas.fecha DESC, reservas.hora DESC
    ''', (email,))
    reservas = cursor.fetchall()
    
    conn.close()
    
    return render_template('mis_reservas.html', reservas=reservas, email=email)

@app.route("/reserva/cancelar/<int:id>")
def cancelar_reserva(id):
    conn = sqlite3.connect('reservas.db')
    cursor = conn.cursor()
    
    cursor.execute('DELETE FROM reservas WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    
    flash('Reserva cancelada exitosamente', 'success')
    return redirect(request.referrer or url_for('index'))

@app.route('/admin/reservas')
def admin_reservas():
    conn = sqlite3.connect('reservas.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Obtener todas las reservas
    cursor.execute('''
        SELECT reservas.*, usuarios.nombre as usuario_nombre, usuarios.email, 
               servicios.nombre as servicio_nombre, servicios.precio
        FROM reservas 
        JOIN usuarios ON reservas.id_usuario = usuarios.id 
        JOIN servicios ON reservas.id_servicio = servicios.id 
        ORDER BY reservas.fecha DESC, reservas.hora DESC
    ''')
    todas_reservas = cursor.fetchall()
    
    conn.close()
    
    return render_template('admin_reservas.html', reservas=todas_reservas)

if __name__ == '__main__':
    app.run(debug=True)
import os
import sqlite3
from flask import Flask, render_template, request, jsonify, session, redirect, url_for

app = Flask(__name__)
app.secret_key = 'astra-hub-secret-key'

DB_PATH = os.path.join(os.path.dirname(__file__), 'astrahub.db')
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'mp4', 'webm', 'heic'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender TEXT NOT NULL,
            message TEXT,
            media_url TEXT,
            media_type TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            media_url TEXT NOT NULL,
            media_type TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

init_db()

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if password == 'Bablican':
            session['user'] = username
            session['quiz_step'] = 1
            return redirect(url_for('analyzing', answer=username, next_step='quiz'))
        else:
            error = 'Invalid password.'
    return render_template('login.html', error=error)

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/loading')
def loading():
    return render_template('loading.html')

@app.route('/analyzing')
def analyzing():
    user_answer = request.args.get('answer', '')
    step = request.args.get('step', '1')
    if step == '2':
        next_url = url_for('quiz', step=2)
    elif step == '3':
        next_url = url_for('quiz', step=3)
    elif step == 'hub':
        next_url = url_for('hub')
    else:
        next_url = url_for('quiz', step=1)
    return render_template('analyzing.html', user_answer=user_answer, next_url=next_url)

@app.route('/quiz', methods=['GET', 'POST'])
def quiz():
    if 'user' not in session:
        return redirect(url_for('login'))
    
    step = int(request.args.get('step', session.get('quiz_step', 1)))
    error = None

    if request.method == 'POST':
        answer = request.form.get('answer', '')
        if step == 1:
            session['quiz_step'] = 2
            return redirect(url_for('analyzing', answer=answer, step='2'))
        elif step == 2:
            session['quiz_step'] = 3
            return redirect(url_for('analyzing', answer=answer, step='3'))
        elif step == 3:
            session.pop('quiz_step', None)
            return redirect(url_for('analyzing', answer=answer, step='hub'))

    return render_template('quiz.html', step=step, error=error)

@app.route('/hub')
def hub():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('hub.html', username=session.get('user', 'Family Member'))

@app.route('/chat')
def chat():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('chat.html', username=session.get('user', 'Family Member'))

@app.route('/memories')
def memories():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('memories.html', username=session.get('user', 'Family Member'))

@app.route('/api/messages', methods=['GET', 'POST'])
def handle_messages():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    if request.method == 'GET':
        cursor.execute("SELECT id, sender, message, media_url, media_type, timestamp FROM messages ORDER BY id ASC")
        rows = cursor.fetchall()
        conn.close()
        messages = [{'id': r[0], 'sender': r[1], 'message': r[2], 'media_url': r[3], 'media_type': r[4], 'timestamp': r[5]} for r in rows]
        return jsonify(messages)
    
    sender = request.form.get('sender', session.get('user', 'Anonymous'))
    message = request.form.get('message', '')
    media_url = None
    media_type = None

    if 'media' in request.files:
        file = request.files['media']
        if file and allowed_file(file.filename):
            filename = file.filename
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            media_url = f'/static/uploads/{filename}'
            ext = filename.rsplit('.', 1)[1].lower()
            media_type = 'video' if ext in {'mp4', 'webm'} else 'image'

    cursor.execute("INSERT INTO messages (sender, message, media_url, media_type) VALUES (?, ?, ?, ?)", (sender, message, media_url, media_type))
    conn.commit()
    msg_id = cursor.lastrowid
    conn.close()
    return jsonify({'id': msg_id, 'status': 'success'})

@app.route('/api/memories', methods=['GET', 'POST'])
def handle_memories():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    if request.method == 'GET':
        cursor.execute("SELECT id, title, description, media_url, media_type, timestamp FROM memories ORDER BY id DESC")
        rows = cursor.fetchall()
        conn.close()
        memories = [{'id': r[0], 'title': r[1], 'description': r[2], 'media_url': r[3], 'media_type': r[4], 'timestamp': r[5]} for r in rows]
        return jsonify(memories)
    
    title = request.form.get('title', 'Untitled')
    description = request.form.get('description', '')
    media_url = None
    media_type = 'image'

    if 'media' in request.files:
        file = request.files['media']
        if file and allowed_file(file.filename):
            filename = file.filename
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            media_url = f'/static/uploads/{filename}'
            ext = filename.rsplit('.', 1)[1].lower()
            if ext in {'mp4', 'webm'}:
                media_type = 'video'

    if not media_url:
        return jsonify({'error': 'No valid media uploaded'}), 400

    cursor.execute("INSERT INTO memories (title, description, media_url, media_type) VALUES (?, ?, ?, ?)", (title, description, media_url, media_type))
    conn.commit()
    mem_id = cursor.lastrowid
    conn.close()
    return jsonify({'id': mem_id, 'status': 'success'})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
